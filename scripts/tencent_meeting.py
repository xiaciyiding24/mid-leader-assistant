# -*- coding: utf-8 -*-
"""腾讯会议集成模块 (v1.5)

把腾讯会议融入中层领导/部门总的日常工作，三大场景：
  1. 中层领导布置工作：自动预定腾讯会议 -> 会议结束生成会议纪要(Word/PPT)
     -> 按部门领导要求分发给指定人员或全员。
  2. 员工汇报工作：员工经腾讯会议向部门总汇报 -> 汇报结束生成汇报 Word/PPT
     （按部门总要求）。
  3. 部门总基于公司腾讯会议：据公司会议要求生成部门汇报 PPT、工作汇报 Word；
     生成工作日历；按日历记录定期提醒。

双模式设计（沿用 skill 基因）：
  - 配置腾讯会议开放平台应用凭证时调用真实 REST API（预定/查询/云录制/AI纪要）。
  - 未配置时降级为"记录模式"：创建会议记录 + 占位入会链接，可粘贴转写文本生成纪要。

依赖：requests（仅真实 API 模式需要，记录模式可不装）、python-docx、python-pptx。
缺失时返回 {"error": "需要安装 X"}，不抛异常。
"""
import json
import re
import hmac
import hashlib
import time
from datetime import datetime, timedelta
from pathlib import Path

from .models import get_db, get_db_ctx, dict_from_row, dicts_from_rows

CONFIG_PATH = Path(__file__).resolve().parent.parent / "data" / "tencent_config.json"
DEFAULT_BASE_URL = "https://api.meeting.qq.com"


def _set_cell_bg_safe(cell, hex_color: str):
    """设置 Word 表格单元格背景色（v3.0 本地兜底，不依赖 report_generator 导入）。"""
    try:
        from docx.oxml.ns import qn
        from docx.oxml import OxmlElement
        tcPr = cell._tc.get_or_add_tcPr()
        for sh in tcPr.findall(qn('w:shd')):
            tcPr.remove(sh)
        shd = OxmlElement('w:shd')
        shd.set(qn('w:val'), 'clear')
        shd.set(qn('w:color'), 'auto')
        shd.set(qn('w:fill'), hex_color)
        tcPr.append(shd)
    except Exception:
        pass

# 会议类型
MEETING_TYPES = {"work_assignment", "employee_report", "company", "department"}
MEETING_TYPE_CN = {
    "work_assignment": "工作布置会议",
    "employee_report": "员工汇报会议",
    "company": "公司会议",
    "department": "部门汇报",
}


# ============================================================
# 腾讯会议 REST API 客户端
# ============================================================
class TencentMeetingClient:
    """腾讯会议 REST API 客户端（真实 API + 记录模式降级）"""

    def __init__(self, config=None):
        self._config = config or self._load_config()

    # ---------- 配置 ----------
    def _load_config(self):
        # 优先环境变量，其次配置文件
        env = {}
        for k in ("app_id", "secret_id", "secret_key", "sdk_id", "admin_userid", "base_url"):
            v = __import__("os").environ.get(f"TENCENT_MEETING_{k.upper()}")
            if v:
                env[k] = v
        if env:
            env.setdefault("base_url", DEFAULT_BASE_URL)
            return env
        if CONFIG_PATH.exists():
            try:
                with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError):
                return {}
        return {}

    def get_config(self):
        cfg = dict(self._config)
        # 脱敏：不回显 secret_key
        if "secret_key" in cfg and cfg["secret_key"]:
            cfg["secret_key"] = "***"
        return cfg

    def is_configured(self):
        cfg = self._config
        return bool(cfg.get("secret_id") and cfg.get("secret_key") and cfg.get("admin_userid"))

    @classmethod
    def configure(cls, config_dict):
        """写入配置文件。config_dict 至少含 secret_id/secret_key/admin_userid。"""
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        cfg = {
            "app_id": config_dict.get("app_id", ""),
            "secret_id": config_dict.get("secret_id", ""),
            "secret_key": config_dict.get("secret_key", ""),
            "sdk_id": config_dict.get("sdk_id", ""),
            "admin_userid": config_dict.get("admin_userid", ""),
            "base_url": config_dict.get("base_url", DEFAULT_BASE_URL),
        }
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        return {"configured": True, "config_path": str(CONFIG_PATH), "api_mode": bool(cfg["secret_id"] and cfg["secret_key"] and cfg["admin_userid"])}

    # ---------- 签名与请求 ----------
    def _sign(self, secret_id, secret_key, ts, body_str):
        raw = f"{secret_id}{ts}{body_str}"
        return hmac.new(secret_key.encode("utf-8"), raw.encode("utf-8"), hashlib.sha256).hexdigest()

    def _request(self, method, path, body=None, params=None):
        try:
            import requests
        except ImportError:
            return {"error": "需要安装 requests: pip install requests"}

        cfg = self._config
        secret_id = cfg.get("secret_id", "")
        secret_key = cfg.get("secret_key", "")
        userid = cfg.get("admin_userid", "")
        base = cfg.get("base_url", DEFAULT_BASE_URL)
        body_str = json.dumps(body, ensure_ascii=False) if body else ""
        ts = str(int(time.time()))
        headers = {
            "X-TC-Key": secret_id,
            "X-TC-Signature": self._sign(secret_id, secret_key, ts, body_str),
            "X-TC-Ts": ts,
            "X-TC-Registered": "1",
            "AppId": cfg.get("app_id", ""),
            "SdkId": cfg.get("sdk_id", ""),
            "Content-Type": "application/json",
        }
        # 统一把 userid/instanceid 放进 body 或 query
        url = base.rstrip("/") + path
        try:
            resp = requests.request(method, url, data=body_str.encode("utf-8") if body_str else None,
                                    params=params, headers=headers, timeout=15)
            try:
                data = resp.json()
            except ValueError:
                data = {"raw": resp.text}
            if resp.status_code >= 400:
                return {"error": f"腾讯会议API返回 {resp.status_code}", "detail": data}
            return data
        except requests.RequestException as e:
            return {"error": f"腾讯会议API请求失败: {e}"}

    # ---------- 会议操作 ----------
    def book_meeting(self, subject, start_time, end_time, userid=None):
        """预定会议。start_time/end_time: 'YYYY-MM-DD HH:MM'。返回统一结构。"""
        if not self.is_configured():
            return self._manual_book(subject, start_time, end_time)
        try:
            start_ts = int(datetime.strptime(start_time, "%Y-%m-%d %H:%M").timestamp())
            end_ts = int(datetime.strptime(end_time, "%Y-%m-%d %H:%M").timestamp())
        except ValueError:
            return {"error": f"时间格式应为 YYYY-MM-DD HH:MM，收到 start={start_time}"}
        body = {
            "userid": userid or self._config.get("admin_userid", ""),
            "instanceid": 1,
            "subject": subject,
            "start_time": str(start_ts),
            "end_time": str(end_ts),
            "meeting_type": 0,  # 0=预约会议
        }
        data = self._request("POST", "/v1/meetings", body=body)
        if "error" in data:
            return data
        info = {}
        lst = data.get("meeting_info_list") or []
        if lst:
            info = lst[0]
        return {
            "meeting_id_remote": info.get("meeting_id") or data.get("meeting_id") or "",
            "meeting_code": info.get("meeting_code") or data.get("meeting_code") or "",
            "join_url": info.get("join_url") or data.get("join_url") or "",
            "config_mode": "api",
        }

    def _manual_book(self, subject, start_time, end_time):
        """记录模式：生成占位会议号与入会链接占位。"""
        ts = datetime.now().strftime("%Y%m%d")
        code = f"MANUAL-{ts}-{abs(hash(subject)) % 10000:04d}"
        return {
            "meeting_id_remote": "",
            "meeting_code": code,
            "join_url": "https://meeting.tencent.com/（请在腾讯会议客户端手动创建并回填会议号）",
            "config_mode": "manual",
        }

    def get_meeting(self, meeting_id_remote, userid=None):
        if not self.is_configured():
            return {"error": "记录模式不支持远程查询会议，请在客户端查看"}
        params = {"userid": userid or self._config.get("admin_userid", ""), "instanceid": 1}
        return self._request("GET", f"/v1/meetings/{meeting_id_remote}", params=params)

    def cancel_meeting(self, meeting_id_remote, userid=None):
        if not self.is_configured():
            return {"error": "记录模式不支持远程取消会议，请在客户端操作"}
        params = {"userid": userid or self._config.get("admin_userid", ""), "instanceid": 1}
        return self._request("DELETE", f"/v1/meetings/{meeting_id_remote}", params=params)

    def list_meetings(self, userid=None):
        if not self.is_configured():
            return {"error": "记录模式不支持远程会议列表，请用本地 list_meetings"}
        params = {"userid": userid or self._config.get("admin_userid", ""), "instanceid": 1}
        return self._request("GET", "/v1/meetings", params=params)

    def get_participants(self, meeting_id_remote, userid=None):
        if not self.is_configured():
            return {"error": "记录模式不支持远程查询参会成员"}
        params = {"userid": userid or self._config.get("admin_userid", ""), "instanceid": 1}
        return self._request("GET", f"/v1/meetings/{meeting_id_remote}/participants", params=params)

    def list_recordings(self, userid=None):
        if not self.is_configured():
            return {"error": "记录模式不支持远程云录制列表"}
        params = {"userid": userid or self._config.get("admin_userid", "")}
        return self._request("GET", "/v1/records", params=params)

    def get_transcript(self, meeting_id_remote, userid=None):
        """获取会议 AI 转写/纪要文本。"""
        if not self.is_configured():
            return {"error": "记录模式不支持远程获取转写，请用 import_transcript 导入"}
        params = {"userid": userid or self._config.get("admin_userid", ""), "instanceid": 1}
        data = self._request("GET", f"/v1/meetings/{meeting_id_remote}/transcripts", params=params)
        if "error" in data:
            return data
        # 转写结构差异较大，尽量提取纯文本
        return _extract_transcript_text(data)

    def get_summary(self, meeting_id_remote, userid=None):
        if not self.is_configured():
            return {"error": "记录模式不支持远程获取智能纪要"}
        params = {"userid": userid or self._config.get("admin_userid", ""), "instanceid": 1}
        return self._request("GET", f"/v1/meetings/{meeting_id_remote}/summary", params=params)


def _extract_transcript_text(data):
    """从转写接口响应里尽量提取纯文本，兼容多种结构。"""
    if not data:
        return {"text": ""}
    # 常见：{"transcripts": [{"text": "..."}]} 或 {"data": {...}}
    candidates = []
    if isinstance(data, dict):
        for k in ("transcripts", "data", "list", "items", "content"):
            v = data.get(k)
            if isinstance(v, list):
                candidates = v
                break
            if isinstance(v, dict):
                candidates = [v]
                break
        if not candidates and data.get("text"):
            return {"text": str(data["text"])}
    elif isinstance(data, list):
        candidates = data
    lines = []
    for item in candidates:
        if isinstance(item, dict):
            txt = item.get("text") or item.get("content") or item.get("transcript") or ""
            speaker = item.get("speaker") or item.get("username") or item.get("name") or ""
            ts = item.get("start_time") or item.get("timestamp") or ""
            if txt:
                prefix = f"[{ts}] " if ts else ""
                prefix += f"{speaker}：" if speaker else ""
                lines.append(prefix + str(txt))
        elif isinstance(item, str):
            lines.append(item)
    return {"text": "\n".join(lines)}


# ============================================================
# 纪要结构化辅助
# ============================================================
_ACTION_VERBS = re.compile(
    r"(负责|完成|跟进|提交|确认|安排|部署|落实|推进|牵头|协调|输出|整理|评审|发布|修复|优化|对接|梳理)"
)
# 日期：完整 / 简写 / X月X日 / X号 / 本周/下周/月底
_DATE_FULL = re.compile(r"(\d{4})[年/-](\d{1,2})[月/-](\d{1,2})[日号]?")
_DATE_SHORT = re.compile(r"(?<!\d)(\d{1,2})[月/-](\d{1,2})[日号]?")
_RELATIVE_DATE = re.compile(r"(今天|明天|后天|本周|下周|本月底|下月底|月底|周末)")


def _extract_deadlines(text):
    """从文本中提取日期，返回 YYYY-MM-DD 列表（去重保序）。"""
    year_now = datetime.now().year
    found = []
    for m in _DATE_FULL.finditer(text):
        try:
            found.append(f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}")
        except ValueError:
            continue
    for m in _DATE_SHORT.finditer(text):
        # 排除已被完整日期匹配的部分
        if _DATE_FULL.search(m.group(0)):
            continue
        try:
            found.append(f"{year_now}-{int(m.group(1)):02d}-{int(m.group(2)):02d}")
        except ValueError:
            continue
    for m in _RELATIVE_DATE.finditer(text):
        found.append(m.group(1))
    # 去重保序
    seen = set()
    out = []
    for d in found:
        if d not in seen:
            seen.add(d)
            out.append(d)
    return out


def _parse_speaker_line(line):
    """解析 '张三：xxx' / '张三:xxx' 形式，返回 (speaker, text)。"""
    m = re.match(r"^\s*([^\s:：][^:：]{0,20})[：:]\s*(.+)$", line)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return "", line.strip()


def _extract_action_items(transcript):
    """从转写文本抽取行动项 -> [{item, owner, deadline}]。"""
    items = []
    seen = set()
    for line in transcript.splitlines():
        line = line.strip()
        if not line or len(line) < 4:
            continue
        speaker, text = _parse_speaker_line(line)
        if not _ACTION_VERBS.search(text):
            continue
        deadlines = _extract_deadlines(text)
        owner = speaker or ""
        # 简单提取负责人：含"由X"/"X负责"
        m = re.search(r"(?:由|请|让)?([\u4e00-\u9fa5]{2,4})(?:负责|牵头|跟进|来)", text)
        if m:
            owner = m.group(1)
        key = (text[:30], owner)
        if key in seen:
            continue
        seen.add(key)
        items.append({
            "item": text[:120],
            "owner": owner or "待指定",
            "deadline": deadlines[0] if deadlines else "",
        })
    return items


def _structure_minutes(transcript, meta):
    """把转写文本结构化为会议纪要 Markdown。"""
    topic = meta.get("topic", "会议纪要")
    mtype = MEETING_TYPE_CN.get(meta.get("meeting_type", ""), "会议")
    start_time = meta.get("start_time", "")
    host = meta.get("host_name", "")
    attendees = meta.get("attendees", [])
    agenda = meta.get("agenda", "")

    lines = [ln for ln in transcript.splitlines() if ln.strip()]
    # 讨论要点：按发言人聚合，去重
    discussion = []
    seen_text = set()
    for ln in lines:
        speaker, text = _parse_speaker_line(ln)
        if text and text not in seen_text:
            seen_text.add(text)
            discussion.append(f"- {('**' + speaker + '**：') if speaker else ''}{text}")
    if not discussion:
        discussion = ["- （未识别到讨论内容，请补充）"]

    action_items = _extract_action_items(transcript)
    deadlines = _extract_deadlines(transcript)

    md = f"""# {topic} - 会议纪要

**会议类型**: {mtype}
**会议时间**: {start_time}
**主持人**: {host or '（未指定）'}
**参会人员**: {', '.join(attendees) if attendees else '（未指定）'}
**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M')}
**纪要来源**: 腾讯会议转写自动结构化

---

## 一、会议背景

{agenda or '（未提供议程，请补充会议背景）'}

## 二、讨论要点

{chr(10).join(discussion[:40])}

## 三、决议事项

"""
    # 决议：含"决定/决议/同意/确定/通过"的要点
    decisions = [d for d in discussion if re.search(r"决定|决议|同意|确定|通过|敲定|定下", d)]
    md += ("\n".join(decisions) if decisions else "- （请补充会议决议）") + "\n"

    md += "\n## 四、行动项\n\n"
    if action_items:
        md += "| 序号 | 行动项 | 负责人 | 截止日期 |\n"
        md += "|------|--------|--------|----------|\n"
        for i, a in enumerate(action_items, 1):
            md += f"| {i} | {a['item']} | {a['owner']} | {a['deadline'] or '待定'} |\n"
    else:
        md += "- （未自动识别到行动项，请补充）\n"

    md += "\n## 五、关键时间节点\n\n"
    if deadlines:
        for d in deadlines:
            md += f"- {d}\n"
    else:
        md += "- （未识别到明确时间节点）\n"

    md += "\n## 六、下次会议\n\n- （待定）\n\n---\n*由中层领导工作助理 v1.6 腾讯会议集成自动生成*\n"
    return md


# ============================================================
# 会议管理器（工作流编排 + DB 持久化）
# ============================================================
class MeetingManager:
    """腾讯会议工作流管理器"""

    def __init__(self, client=None, output_dir=None):
        self.client = client or TencentMeetingClient()
        self.output_dir = Path(output_dir) if output_dir else (
            Path(__file__).resolve().parent.parent / "data" / "meetings")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    # ---------- 配置 ----------
    def configure(self, config_dict):
        result = TencentMeetingClient.configure(config_dict)
        self.client = TencentMeetingClient()
        return result

    def get_config_status(self):
        cfg = self.client.get_config()
        return {
            "configured": self.client.is_configured(),
            "mode": "api" if self.client.is_configured() else "manual",
            "config": cfg,
            "config_path": str(CONFIG_PATH),
        }

    # ---------- 参会人解析 ----------
    def _resolve_attendees(self, attendee_ids):
        """把员工ID列表解析为 [{id, name}]。"""
        if not attendee_ids:
            return []
        ids = [int(i) for i in attendee_ids if i]
        if not ids:
            return []
        with get_db_ctx() as conn:
            placeholders = ",".join("?" * len(ids))
            rows = conn.execute(
                f"SELECT id, name FROM employees WHERE id IN ({placeholders}) AND status='active'",
                ids
            ).fetchall()
        return [{"id": r["id"], "name": r["name"]} for r in rows]

    def _all_employees(self):
        with get_db_ctx() as conn:
            rows = conn.execute(
                "SELECT id, name, email, department FROM employees WHERE status='active' ORDER BY id"
            ).fetchall()
        return dicts_from_rows(rows)

    # ---------- 预定会议 ----------
    def book_meeting(self, topic, meeting_type="work_assignment", start_time=None,
                     duration=60, attendee_ids=None, agenda="", host_name="",
                     host_id=None):
        """通用预定会议。"""
        if meeting_type not in MEETING_TYPES:
            return {"error": f"未知会议类型: {meeting_type}", "allowed": list(MEETING_TYPES)}
        if not start_time:
            start_time = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d 10:00")
        # 解析起始时间并算结束时间
        try:
            start_dt = datetime.strptime(start_time, "%Y-%m-%d %H:%M")
        except ValueError:
            try:
                start_dt = datetime.strptime(start_time, "%Y-%m-%d")
                start_time = start_dt.strftime("%Y-%m-%d 10:00")
            except ValueError:
                return {"error": f"时间格式应为 'YYYY-MM-DD HH:MM'，收到 {start_time}"}
        end_dt = start_dt + timedelta(minutes=int(duration))
        end_time = end_dt.strftime("%Y-%m-%d %H:%M")

        attendees = self._resolve_attendees(attendee_ids)
        # 调用客户端预定
        booked = self.client.book_meeting(topic, start_time, end_time)
        if "error" in booked:
            return booked
        config_mode = booked.get("config_mode", "manual")

        with get_db_ctx() as conn:
            c = conn.execute(
                """INSERT INTO tencent_meetings
                   (topic, meeting_type, start_time, end_time, duration_minutes,
                    meeting_code, meeting_id_remote, join_url, host_name, host_id,
                    status, attendees, config_mode)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'scheduled', ?, ?)""",
                (topic, meeting_type, start_time, end_time, int(duration),
                 booked.get("meeting_code", ""), booked.get("meeting_id_remote", ""),
                 booked.get("join_url", ""), host_name, host_id,
                 json.dumps(attendees, ensure_ascii=False), config_mode)
            )
            meeting_id = c.lastrowid

        # 同步建一条日历事件并回填 meeting_id
        cal_id = self._add_calendar_for_meeting(meeting_id, topic, start_time, end_time, meeting_type, agenda)

        return {
            "meeting_id": meeting_id,
            "topic": topic,
            "meeting_type": meeting_type,
            "start_time": start_time,
            "end_time": end_time,
            "meeting_code": booked.get("meeting_code", ""),
            "join_url": booked.get("join_url", ""),
            "attendees": attendees,
            "config_mode": config_mode,
            "calendar_event_id": cal_id,
            "status": "scheduled",
        }

    def _add_calendar_for_meeting(self, meeting_id, topic, start_time, end_time, meeting_type, agenda):
        """为会议建日历事件并回填 meeting_id。"""
        try:
            event_date = start_time.split(" ")[0]
            event_time = start_time.split(" ")[1] if " " in start_time else None
        except Exception:
            event_date = datetime.now().strftime("%Y-%m-%d")
            event_time = None
        with get_db_ctx() as conn:
            c = conn.execute(
                """INSERT INTO calendar_events
                   (title, description, event_date, event_time, event_type,
                    reminder_days, is_done, source, meeting_id)
                   VALUES (?, ?, ?, ?, '腾讯会议', 1, 0, 'tencent', ?)""",
                (f"{MEETING_TYPE_CN.get(meeting_type, '会议')}: {topic}",
                 agenda or f"腾讯会议 {meeting_type}", event_date, event_time, meeting_id)
            )
            return c.lastrowid

    def book_work_assignment_meeting(self, topic, start_time, duration=60,
                                     attendee_ids=None, agenda="", host_name=""):
        """中层领导布置工作会议：预定 + 参会员工。"""
        return self.book_meeting(topic, "work_assignment", start_time, duration,
                                 attendee_ids, agenda, host_name)

    def book_employee_report_meeting(self, employee_id, start_time=None, duration=30,
                                     host_name="部门总"):
        """员工向部门总汇报会议。"""
        attendees = self._resolve_attendees([employee_id])
        if not attendees:
            return {"error": f"未找到员工 id={employee_id}"}
        emp = attendees[0]
        topic = f"{emp['name']} 工作汇报"
        return self.book_meeting(topic, "employee_report", start_time, duration,
                                 attendee_ids=[employee_id], agenda=f"{emp['name']} 向 {host_name} 汇报工作",
                                 host_name=host_name)

    # ---------- 查询 ----------
    def list_meetings(self, meeting_type=None, status=None, limit=50):
        query = "SELECT * FROM tencent_meetings WHERE 1=1"
        params = []
        if meeting_type:
            query += " AND meeting_type=?"
            params.append(meeting_type)
        if status:
            query += " AND status=?"
            params.append(status)
        query += " ORDER BY start_time DESC LIMIT ?"
        params.append(limit)
        with get_db_ctx() as conn:
            rows = conn.execute(query, params).fetchall()
        result = []
        for r in dicts_from_rows(rows):
            try:
                r["attendees"] = json.loads(r.get("attendees") or "[]")
            except json.JSONDecodeError:
                r["attendees"] = []
            result.append(r)
        return result

    def get_meeting(self, meeting_id):
        with get_db_ctx() as conn:
            row = conn.execute(
                "SELECT * FROM tencent_meetings WHERE id=?", (meeting_id,)
            ).fetchone()
        if not row:
            return {"error": f"未找到会议 id={meeting_id}"}
        d = dict_from_row(row)
        try:
            d["attendees"] = json.loads(d.get("attendees") or "[]")
        except json.JSONDecodeError:
            d["attendees"] = []
        return d

    def update_meeting_status(self, meeting_id, status):
        allowed = {"scheduled", "in_progress", "ended", "cancelled"}
        if status not in allowed:
            return {"error": f"无效状态: {status}", "allowed": list(allowed)}
        with get_db_ctx() as conn:
            conn.execute(
                "UPDATE tencent_meetings SET status=?, updated_at=? WHERE id=?",
                (status, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), meeting_id)
            )
        return {"meeting_id": meeting_id, "status": status}

    # ---------- 转写 ----------
    def import_transcript(self, meeting_id, transcript):
        m = self.get_meeting(meeting_id)
        if "error" in m:
            return m
        with get_db_ctx() as conn:
            conn.execute(
                "UPDATE tencent_meetings SET transcript=?, updated_at=? WHERE id=?",
                (transcript, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), meeting_id)
            )
        return {"meeting_id": meeting_id, "transcript_length": len(transcript)}

    def fetch_transcript(self, meeting_id):
        """从腾讯会议 API 拉取转写并入库（仅 api 模式）。"""
        m = self.get_meeting(meeting_id)
        if "error" in m:
            return m
        if m.get("config_mode") != "api" or not m.get("meeting_id_remote"):
            return {"error": "记录模式或无远程会议ID，请用 import_transcript 导入转写文本"}
        data = self.client.get_transcript(m["meeting_id_remote"])
        if "error" in data:
            return data
        text = data.get("text", "")
        if not text:
            return {"error": "API 返回空转写，可能会议尚未启用 AI 纪要"}
        with get_db_ctx() as conn:
            conn.execute(
                "UPDATE tencent_meetings SET transcript=?, updated_at=? WHERE id=?",
                (text, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), meeting_id)
            )
        return {"meeting_id": meeting_id, "transcript_length": len(text)}

    def _get_transcript(self, meeting_id):
        """取转写：库里有就用，否则 api 模式尝试拉取。"""
        m = self.get_meeting(meeting_id)
        if "error" in m:
            return m, None
        transcript = m.get("transcript") or ""
        if not transcript and m.get("config_mode") == "api" and m.get("meeting_id_remote"):
            fetched = self.client.get_transcript(m["meeting_id_remote"])
            if "error" not in fetched and fetched.get("text"):
                transcript = fetched["text"]
                with get_db_ctx() as conn:
                    conn.execute(
                        "UPDATE tencent_meetings SET transcript=?, updated_at=? WHERE id=?",
                        (transcript, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), meeting_id)
                    )
        return m, transcript

    # ---------- 会议纪要生成 ----------
    def generate_meeting_minutes(self, meeting_id, fmt="md", auto_create_tasks=True,
                                 template="business"):
        """生成会议纪要(Markdown/Word/PPT)，并可选自动建任务/日历。

        fmt 默认 md（纯文本，便于上传分享）；可选 word/ppt 生成二进制文档。
        """
        m, transcript = self._get_transcript(meeting_id)
        if isinstance(m, dict) and "error" in m:
            return m
        if not transcript or not transcript.strip():
            return {"error": "无转写文本：请先 import_transcript 或配置腾讯会议凭证后用 fetch_transcript 拉取"}

        attendees = m.get("attendees") or []
        attendee_names = [a.get("name", "") if isinstance(a, dict) else str(a) for a in attendees]
        meta = {
            "topic": m.get("topic", "会议纪要"),
            "meeting_type": m.get("meeting_type", ""),
            "start_time": m.get("start_time", ""),
            "host_name": m.get("host_name", ""),
            "attendees": attendee_names,
            "agenda": "",
        }
        minutes_md = _structure_minutes(transcript, meta)

        # 生成文档（md 为纯文本，word/ppt 为二进制）
        if fmt == "ppt":
            doc_result = self._minutes_to_ppt(minutes_md, m.get("topic", "会议纪要"), template)
        elif fmt == "word":
            doc_result = self._minutes_to_word(minutes_md, m.get("topic", "会议纪要"))
        else:
            doc_result = self._save_md(minutes_md, m.get("topic", "会议纪要"))
        if "error" in doc_result:
            return doc_result
        doc_path = doc_result.get("file")

        # 落库纪要与文档路径
        col = {"ppt": "minutes_ppt_path", "word": "minutes_doc_path"}.get(fmt, "minutes_md_path")
        with get_db_ctx() as conn:
            conn.execute(
                f"UPDATE tencent_meetings SET minutes_md=?, {col}=?, updated_at=? WHERE id=?",
                (minutes_md, doc_path, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), meeting_id)
            )

        # 自动建任务与日历
        tasks_created = 0
        events_created = 0
        if auto_create_tasks:
            tasks_created, events_created = self._create_actions_from_minutes(meeting_id, transcript, attendees, m)

        return {
            "meeting_id": meeting_id,
            "minutes_md": minutes_md,
            "file": doc_path,
            "format": fmt,
            "tasks_created": tasks_created,
            "events_created": events_created,
        }

    def _create_actions_from_minutes(self, meeting_id, transcript, attendees, meeting):
        """从转写抽取行动项建任务、抽取时间节点建日历，返回 (任务数, 日历数)。"""
        from .task_manager import TaskManager
        tm = TaskManager()
        actions = _extract_action_items(transcript)
        tasks_created = 0
        # 默认分配者=主持人
        assigner = meeting.get("host_name") or "会议纪要"
        # attendee id 映射 name->id
        name_to_id = {a.get("name"): a.get("id") for a in attendees if isinstance(a, dict)}
        for a in actions:
            owner_name = a["owner"] if a["owner"] != "待指定" else ""
            assignee_id = name_to_id.get(owner_name)
            deadline = a["deadline"] if re.match(r"^\d{4}-\d{2}-\d{2}$", a["deadline"] or "") else None
            try:
                tm.create_task(
                    title=a["item"][:80],
                    description=f"来自会议「{meeting.get('topic', '')}」行动项",
                    assignee_id=assignee_id,
                    priority="normal",
                    deadline=deadline,
                    assigner=assigner,
                )
                tasks_created += 1
            except Exception:
                continue
        # 时间节点建日历
        deadlines = _extract_deadlines(transcript)
        events_created = 0
        for d in deadlines:
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", d):
                continue
            with get_db_ctx() as conn:
                conn.execute(
                    """INSERT INTO calendar_events
                       (title, description, event_date, event_type, reminder_days,
                        is_done, source, meeting_id)
                       VALUES (?, ?, ?, '截止日', 1, 0, 'meeting', ?)""",
                    (f"会议节点: {meeting.get('topic', '')}", f"来自会议 id={meeting_id}", d, meeting_id)
                )
                events_created += 1
        return tasks_created, events_created

    # ---------- 分发 ----------
    def distribute_minutes(self, meeting_id, recipient_type="all", recipient_ids=None,
                           group_name=None, doc_format="md"):
        """分发会议纪要：记录分发对象 + 草拟通知。不实际发送。"""
        m = self.get_meeting(meeting_id)
        if "error" in m:
            return m
        # 取对应格式文档
        if doc_format == "ppt":
            doc_path = m.get("minutes_ppt_path")
        elif doc_format == "word":
            doc_path = m.get("minutes_doc_path")
        else:
            doc_path = m.get("minutes_md_path")
        if not doc_path:
            return {"error": f"会议尚未生成 {doc_format} 纪要，请先 generate_meeting_minutes"}

        # 解析收件人
        if recipient_type == "all":
            recipients = self._all_employees()
        elif recipient_type == "specific":
            recipients = self._resolve_attendees(recipient_ids or [])
        elif recipient_type == "group":
            with get_db_ctx() as conn:
                rows = conn.execute(
                    "SELECT id, name, email, department FROM employees WHERE status='active' AND group_name=?",
                    (group_name or "",)
                ).fetchall()
            recipients = dicts_from_rows(rows)
        else:
            return {"error": f"未知 recipient_type: {recipient_type}"}

        if not recipients:
            return {"error": "未解析到任何收件人，请检查员工数据或 recipient_ids"}

        recipient_ids_stored = [r["id"] for r in recipients]
        # 草拟通知
        notification = self._draft_notification(m, recipients, doc_format, doc_path)

        with get_db_ctx() as conn:
            c = conn.execute(
                """INSERT INTO meeting_distributions
                   (meeting_id, recipient_type, recipient_ids, document_path,
                    doc_format, notification_draft, status)
                   VALUES (?, ?, ?, ?, ?, ?, 'drafted')""",
                (meeting_id, recipient_type,
                 json.dumps(recipient_ids_stored, ensure_ascii=False),
                 doc_path, doc_format, notification)
            )
            dist_id = c.lastrowid

        return {
            "distribution_id": dist_id,
            "meeting_id": meeting_id,
            "recipient_type": recipient_type,
            "recipients": [{"id": r["id"], "name": r.get("name", "")} for r in recipients],
            "recipient_count": len(recipients),
            "document_path": doc_path,
            "doc_format": doc_format,
            "notification_draft": notification,
            "status": "drafted",
            "note": "已生成文档与通知草稿，请由 Agent/用户送达（未实际发送邮件）",
        }

    def _draft_notification(self, meeting, recipients, doc_format, doc_path):
        names = "、".join(r.get("name", "") for r in recipients) or "各位同事"
        topic = meeting.get("topic", "会议")
        mtype = MEETING_TYPE_CN.get(meeting.get("meeting_type", ""), "会议")
        start_time = meeting.get("start_time", "")
        return (
            f"【{mtype}纪要】{topic}\n\n"
            f"{names} 您好，\n\n"
            f"{start_time} 召开的「{topic}」会议纪要已生成（{doc_format.upper()} 格式），\n"
            f"附件路径：{doc_path}\n\n"
            f"请查收并跟进其中与您相关的行动项。如有疑问请联系主持人 {meeting.get('host_name', '') or '（未指定）'}。\n\n"
            f"特此通知。\n\n"
            f"中层领导工作助理 v1.6 自动生成"
        )

    def list_distributions(self, meeting_id):
        with get_db_ctx() as conn:
            rows = conn.execute(
                "SELECT * FROM meeting_distributions WHERE meeting_id=? ORDER BY id DESC",
                (meeting_id,)
            ).fetchall()
        return dicts_from_rows(rows)

    # ---------- 员工汇报文档 ----------
    def generate_employee_report_doc(self, meeting_id, fmt="md", template="business"):
        """员工汇报会议 -> 生成汇报 Markdown/Word/PPT，并落 work_reports。"""
        m, transcript = self._get_transcript(meeting_id)
        if isinstance(m, dict) and "error" in m:
            return m
        if not transcript or not transcript.strip():
            return {"error": "无汇报转写文本：请先 import_transcript 或 fetch_transcript"}
        attendees = m.get("attendees") or []
        employee_id = None
        employee_name = m.get("topic", "").replace(" 工作汇报", "")
        if attendees and isinstance(attendees[0], dict):
            employee_id = attendees[0].get("id")
            employee_name = attendees[0].get("name", employee_name)

        report_md = self._build_employee_report_md(employee_name, m, transcript)
        if fmt == "ppt":
            doc_result = self._minutes_to_ppt(report_md, f"{employee_name}工作汇报", template)
        elif fmt == "word":
            doc_result = self._minutes_to_word(report_md, f"{employee_name}工作汇报")
        else:
            doc_result = self._save_md(report_md, f"{employee_name}工作汇报")
        if "error" in doc_result:
            return doc_result
        doc_path = doc_result["file"]

        # 落 work_reports
        if employee_id:
            with get_db_ctx() as conn:
                conn.execute(
                    """INSERT INTO work_reports
                       (employee_id, report_type, report_period, content, tasks_completed, tasks_in_progress)
                       VALUES (?, 'meeting', ?, ?, 0, 0)""",
                    (employee_id, m.get("start_time", ""), report_md)
                )

        # 回填到会议记录的文档路径
        col = {"ppt": "minutes_ppt_path", "word": "minutes_doc_path"}.get(fmt, "minutes_md_path")
        with get_db_ctx() as conn:
            conn.execute(
                f"UPDATE tencent_meetings SET minutes_md=?, {col}=?, updated_at=? WHERE id=?",
                (report_md, doc_path, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), meeting_id)
            )

        return {
            "meeting_id": meeting_id,
            "employee_id": employee_id,
            "employee_name": employee_name,
            "file": doc_path,
            "format": fmt,
            "report_md": report_md,
        }

    def _build_employee_report_md(self, employee_name, meeting, transcript):
        actions = _extract_action_items(transcript)
        completed = [a for a in actions if "完成" in a["item"] or "已" in a["item"]]
        in_progress = [a for a in actions if "进行" in a["item"] or "推进" in a["item"]]
        discussion = []
        for ln in transcript.splitlines():
            ln = ln.strip()
            if ln and len(ln) > 4:
                discussion.append(f"- {ln}")
        return f"""# {employee_name} 工作汇报

**汇报人**: {employee_name}
**汇报对象**: {meeting.get('host_name', '部门总')}
**汇报时间**: {meeting.get('start_time', '')}
**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M')}

---

## 一、本期已完成工作

{chr(10).join(f'- {a["item"]}' for a in completed) if completed else '- （请补充已完成工作）'}

## 二、进行中工作

{chr(10).join(f'- {a["item"]}（负责人：{a["owner"]}）' for a in in_progress) if in_progress else '- （请补充进行中工作）'}

## 三、汇报要点

{chr(10).join(discussion[:30]) if discussion else '- （请补充汇报要点）'}

## 四、遇到的问题与需要的支持

- （请补充）

## 五、下一步计划

- （请补充）

---
*由中层领导工作助理 v1.6 腾讯会议集成自动生成*
"""

    # ---------- 部门汇报（基于公司会议）----------
    def _department_sections_from_company(self, company_meeting, title):
        """从公司会议纪要抽取部门汇报章节。"""
        minutes = company_meeting.get("minutes_md") or company_meeting.get("transcript") or ""
        actions = _extract_action_items(minutes)
        deadlines = _extract_deadlines(minutes)
        # 章节：公司要求概要 / 部门承接事项 / 关键时间节点 / 资源与风险 / 下阶段计划
        overview = []
        for ln in minutes.splitlines():
            ln = ln.strip()
            if ln.startswith("- ") and len(ln) > 6:
                overview.append(ln)
            if len(overview) >= 8:
                break
        if not overview:
            overview = ["- 围绕公司会议要求，承接并分解到部门执行"]
        carryover = [f'{a["item"]}（负责人：{a["owner"]}，截止：{a["deadline"] or "待定"}）' for a in actions[:10]]
        return [
            {"title": "公司会议要求概要", "content": overview},
            {"title": "部门承接事项", "content": carryover if carryover else ["- 待分解公司要求为部门任务"]},
            {"title": "关键时间节点", "content": [f"- {d}" for d in deadlines] if deadlines else ["- 待明确"]},
            {"title": "资源与风险", "content": ["- （请补充部门所需资源与风险）"]},
            {"title": "下阶段工作计划", "content": ["- （请补充部门下阶段计划）"]},
        ]

    def generate_department_report(self, company_meeting_id, fmt="md", title=None, template="business"):
        """基于公司腾讯会议生成部门汇报（Markdown/Word/PPT）。

        fmt 默认 md（纯文本，便于上传分享）；word/ppt 生成二进制文档。
        """
        cm = self.get_meeting(company_meeting_id)
        if "error" in cm:
            return cm
        default_suffix = "部门工作汇报" if fmt == "word" else "部门汇报"
        title = title or f"{cm.get('topic', '公司会议')} - {default_suffix}"
        sections = self._department_sections_from_company(cm, title)
        report_md = self._sections_to_md(sections)
        report_md = (f"# {title}\n\n**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
                     f"\n**来源**: 公司会议「{cm.get('topic', '')}」\n\n---\n\n" + report_md)

        # 生成文档（md 为纯文本，word/ppt 为二进制）
        if fmt == "ppt":
            doc_result = self._sections_to_ppt(sections, title, template)
        elif fmt == "word":
            doc_result = self._minutes_to_word(report_md, title)
        else:
            doc_result = self._save_md(report_md, title)
        if "error" in doc_result:
            return doc_result

        col = {"ppt": "minutes_ppt_path", "word": "minutes_doc_path"}.get(fmt, "minutes_md_path")
        with get_db_ctx() as conn:
            c = conn.execute(
                f"""INSERT INTO tencent_meetings
                   (topic, meeting_type, start_time, minutes_md, {col},
                    source_meeting_id, config_mode, status)
                   VALUES (?, 'department', ?, ?, ?, ?, 'derived', 'ended')""",
                (title, datetime.now().strftime("%Y-%m-%d %H:%M"),
                 report_md, doc_result["file"], company_meeting_id)
            )
            dept_id = c.lastrowid
        return {
            "department_meeting_id": dept_id,
            "source_company_meeting_id": company_meeting_id,
            "title": title,
            "file": doc_result["file"],
            "slides": doc_result.get("slides"),
            "format": fmt,
        }

    def generate_department_report_ppt(self, company_meeting_id, title=None, template="business"):
        """基于公司腾讯会议生成部门汇报 PPT（向后兼容包装，等价 fmt='ppt'）。"""
        return self.generate_department_report(company_meeting_id, fmt="ppt", title=title, template=template)

    def generate_department_report_word(self, company_meeting_id, title=None):
        """基于公司腾讯会议生成部门工作汇报 Word（向后兼容包装，等价 fmt='word'）。"""
        return self.generate_department_report(company_meeting_id, fmt="word", title=title)

    def _sections_to_md(self, sections):
        parts = []
        for s in sections:
            parts.append(f"## {s['title']}\n")
            for c in s.get("content", []):
                parts.append(c if c.startswith("-") or c.startswith("|") else f"- {c}")
            parts.append("")
        return "\n".join(parts)

    # ---------- 工作日历（基于会议）----------
    def generate_work_calendar_from_meeting(self, meeting_id):
        """从会议纪要/转写抽取行动项与时间节点，批量生成工作日历事件。"""
        m, transcript = self._get_transcript(meeting_id)
        if isinstance(m, dict) and "error" in m:
            return m
        source_text = m.get("minutes_md") or transcript or ""
        if not source_text.strip():
            return {"error": "无纪要或转写文本，无法抽取日历"}

        actions = _extract_action_items(source_text)
        deadlines = _extract_deadlines(source_text)
        created = []
        # 行动项带截止日 -> 日历
        for a in actions:
            if re.match(r"^\d{4}-\d{2}-\d{2}$", a["deadline"] or ""):
                with get_db_ctx() as conn:
                    c = conn.execute(
                        """INSERT INTO calendar_events
                           (title, description, event_date, event_type, reminder_days,
                            is_done, source, meeting_id, repeat_rule)
                           VALUES (?, ?, ?, '截止日', 2, 0, 'meeting', ?, NULL)""",
                        (f"行动项: {a['item'][:40]}",
                         f"负责人: {a['owner']}（来自会议「{m.get('topic', '')}」）",
                         a["deadline"], meeting_id)
                    )
                    created.append({"calendar_id": c.lastrowid, "date": a["deadline"], "title": a["item"][:40]})
        # 其他时间节点
        for d in deadlines:
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", d):
                continue
            if any(c["date"] == d for c in created):
                continue
            with get_db_ctx() as conn:
                c = conn.execute(
                    """INSERT INTO calendar_events
                       (title, description, event_date, event_type, reminder_days,
                        is_done, source, meeting_id, repeat_rule)
                       VALUES (?, ?, ?, '会议节点', 1, 0, 'meeting', ?, NULL)""",
                    (f"会议节点: {m.get('topic', '')}", f"来自会议 id={meeting_id}", d, meeting_id)
                )
                created.append({"calendar_id": c.lastrowid, "date": d, "title": f"会议节点 {d}"})
        return {
            "meeting_id": meeting_id,
            "calendar_events_created": len(created),
            "events": created,
        }

    def schedule_reminder(self, meeting_id, event_date, title=None, repeat_rule=None,
                          reminder_days=1, reminder_time=None):
        """为会议手动安排一条（可循环）提醒日历事件。"""
        m = self.get_meeting(meeting_id)
        if "error" in m:
            return m
        title = title or f"提醒: {m.get('topic', '')}"
        with get_db_ctx() as conn:
            c = conn.execute(
                """INSERT INTO calendar_events
                   (title, description, event_date, event_type, reminder_days,
                    is_done, source, meeting_id, repeat_rule, reminder_time)
                   VALUES (?, ?, ?, '提醒', ?, 0, 'tencent', ?, ?, ?)""",
                (title, f"关联会议 id={meeting_id}", event_date, reminder_days,
                 meeting_id, repeat_rule, reminder_time)
            )
            return {"calendar_id": c.lastrowid, "meeting_id": meeting_id,
                    "event_date": event_date, "repeat_rule": repeat_rule}

    def get_meeting_reminders(self, days=3):
        """获取近期会议相关提醒（含循环规则展开）。"""
        today = datetime.now().strftime("%Y-%m-%d")
        future = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")
        with get_db_ctx() as conn:
            rows = conn.execute(
                """SELECT ce.*, tm.topic as meeting_topic, tm.meeting_type
                   FROM calendar_events ce
                   LEFT JOIN tencent_meetings tm ON ce.meeting_id = tm.id
                   WHERE ce.meeting_id IS NOT NULL
                     AND ce.is_done = 0
                     AND ce.event_date BETWEEN ? AND ?
                   ORDER BY ce.event_date, ce.reminder_time""",
                (today, future)
            ).fetchall()
        reminders = []
        for r in dicts_from_rows(rows):
            reminders.append({
                "calendar_id": r["id"],
                "meeting_id": r["meeting_id"],
                "meeting_topic": r.get("meeting_topic"),
                "meeting_type": r.get("meeting_type"),
                "title": r["title"],
                "event_date": r["event_date"],
                "event_time": r.get("event_time"),
                "reminder_time": r.get("reminder_time"),
                "repeat_rule": r.get("repeat_rule"),
                "description": r.get("description"),
            })
        return {
            "period": f"{today} ~ {future}",
            "count": len(reminders),
            "reminders": reminders,
        }

    # ---------- v3.3 新增：会议取消/删除/会前简报 ----------
    def cancel_meeting(self, meeting_id, reason=""):
        """取消会议（v3.3 新增）。

        1. api 模式：调腾讯会议 API 取消远程会议
        2. 任何模式：将本地状态置为 cancelled，记录原因
        3. 同步关闭关联日历事件（避免会议已取消却仍提醒）
        """
        m = self.get_meeting(meeting_id)
        if "error" in m:
            return m
        # 已结束/已取消的会议不能再取消
        if m.get("status") in ("ended", "cancelled"):
            return {"error": f"会议当前状态为 {m['status']}，无需取消",
                    "current_status": m["status"]}
        api_result = {"skipped": "记录模式，无需远程取消"}
        # api 模式尝试远程取消
        if m.get("config_mode") == "api" and m.get("meeting_id_remote"):
            try:
                api_result = self.client.cancel_meeting(m["meeting_id_remote"])
            except Exception as e:
                api_result = {"error": f"远程取消失败: {e}", "degraded_to_local_only": True}
        # 同步本地状态
        with get_db_ctx() as conn:
            conn.execute(
                """UPDATE tencent_meetings
                   SET status='cancelled', cancel_reason=?, updated_at=?
                   WHERE id=?""",
                (reason, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), meeting_id)
            )
            # 关闭关联日历事件
            conn.execute(
                "UPDATE calendar_events SET is_done=1 WHERE meeting_id=? AND is_done=0",
                (meeting_id,)
            )
        return {
            "meeting_id": meeting_id,
            "topic": m.get("topic", ""),
            "status": "cancelled",
            "reason": reason,
            "api_result": api_result,
        }

    def delete_meeting(self, meeting_id):
        """删除会议记录（v3.3 新增）。

        仅删除本地数据库记录，不调远程 API。
        适用场景：重复预定/测试用的占位会议。
        """
        m = self.get_meeting(meeting_id)
        if "error" in m:
            return m
        with get_db_ctx() as conn:
            # 先解绑日历事件上的 meeting_id 引用（避免外键污染）
            conn.execute(
                "UPDATE calendar_events SET meeting_id=NULL WHERE meeting_id=?",
                (meeting_id,)
            )
            conn.execute("DELETE FROM tencent_meetings WHERE id=?", (meeting_id,))
        return {"deleted": meeting_id, "topic": m.get("topic", "")}

    def prepare_meeting_brief(self, meeting_id):
        """会前简报生成器（v3.3 新增）。

        组合：会议基本信息 + 参会人画像 + 上次相关会议 + 关联任务，
        帮助主持人快速掌握上下文。
        """
        m = self.get_meeting(meeting_id)
        if "error" in m:
            return m

        attendees = m.get("attendees", []) or []
        attendee_names = [a.get("name", "") for a in attendees if isinstance(a, dict)]
        attendee_ids = [a.get("id") for a in attendees if isinstance(a, dict) and a.get("id")]

        # 参会人画像摘要
        attendee_profiles = []
        if attendee_ids:
            try:
                from .employee_manager import EmployeeManager
                em = EmployeeManager()
                for aid in attendee_ids:
                    emp = em.get_employee(aid)
                    if emp:
                        # 近30天工作量
                        workload = em.get_performance_score(aid, days=30)
                        attendee_profiles.append({
                            "id": aid,
                            "name": emp.get("name", ""),
                            "department": emp.get("department", ""),
                            "position": emp.get("position", ""),
                            "performance_score": workload.get("overall_score", 0),
                            "grade": workload.get("grade", ""),
                        })
            except Exception as e:
                attendee_profiles = [{"error": f"加载员工画像失败: {e}"}]

        # 历史相关会议（同一参会人的最近 3 次会议）
        related_meetings = []
        if attendee_ids:
            with get_db_ctx() as conn:
                placeholders = ",".join("?" * len(attendee_ids))
                rows = conn.execute(
                    f"""SELECT id, topic, meeting_type, start_time, status
                        FROM tencent_meetings
                        WHERE id != ? AND id IN (
                            SELECT id FROM tencent_meetings
                            WHERE attendees LIKE ?
                        )
                        ORDER BY start_time DESC LIMIT 3""",
                    (meeting_id, f'%"{attendee_ids[0]}"%')
                ).fetchall()
            related_meetings = dicts_from_rows(rows)

        # 关联任务（按会议时间前后 7 天 + 参会人范围）
        related_tasks = []
        try:
            from .task_manager import TaskManager
            tm = TaskManager()
            for aid in attendee_ids:
                tasks = tm.list_tasks(assignee_id=aid, limit=10)
                # 只保留未完成的
                tasks = [t for t in tasks if t.get("status") not in ("completed", "cancelled")]
                related_tasks.extend(tasks[:3])
            related_tasks = related_tasks[:10]
        except Exception:
            pass

        # 生成简报 Markdown
        mtype_cn = MEETING_TYPE_CN.get(m.get("meeting_type", ""), "会议")
        brief_md = f"""# 会前简报：{m.get('topic','')}

**会议类型**: {mtype_cn}
**会议时间**: {m.get('start_time','')} ~ {m.get('end_time','')}
**会议号**: {m.get('meeting_code','')}
**主持人**: {m.get('host_name') or '（未指定）'}
**参会人数**: {len(attendee_ids)}

---

## 一、参会人速览

"""
        if attendee_profiles and isinstance(attendee_profiles[0], dict) and "error" not in attendee_profiles[0]:
            brief_md += "| 姓名 | 部门 | 岗位 | 近30天绩效分 |\n"
            brief_md += "|------|------|------|-------------|\n"
            for p in attendee_profiles:
                brief_md += f"| {p['name']} | {p['department']} | {p['position']} | {p['performance_score']:.1f} ({p['grade']}) |\n"
        else:
            brief_md += "（无参会人画像数据）\n"

        brief_md += "\n## 二、近期相关会议\n\n"
        if related_meetings:
            for r in related_meetings:
                brief_md += f"- {r.get('start_time','')} — **{r.get('topic','')}** ({r.get('meeting_type','')}, {r.get('status','')})\n"
        else:
            brief_md += "- （暂无历史会议）\n"

        brief_md += "\n## 三、未完成任务（参会人负责）\n\n"
        if related_tasks:
            for t in related_tasks[:10]:
                brief_md += f"- [{t.get('priority','')}] {t.get('title','')} (截止 {t.get('deadline') or '未设'})\n"
        else:
            brief_md += "- （暂无未完成任务）\n"

        brief_md += "\n## 四、会议议程\n\n"
        agenda_text = m.get("agenda") or ""
        if agenda_text:
            brief_md += f"{agenda_text}\n"
        else:
            brief_md += "- （未提供议程，建议提前与主持人确认）\n"

        brief_md += f"\n## 五、准备清单\n\n"
        brief_md += "- [ ] 议程与材料提前 24h 分发\n"
        brief_md += "- [ ] 入会链接是否正常（点击测试）\n"
        brief_md += "- [ ] 录音/纪要权限已开启\n"
        brief_md += "- [ ] 关键决策点预设（避免会后再追）\n\n"
        brief_md += "---\n*由中层领导工作助理 v3.3 会议简报生成器自动生成*\n"

        return {
            "meeting_id": meeting_id,
            "topic": m.get("topic", ""),
            "attendee_count": len(attendee_ids),
            "related_meeting_count": len(related_meetings),
            "related_task_count": len(related_tasks),
            "brief_md": brief_md,
            "brief_length": len(brief_md),
        }

    # ---------- 文档生成（Markdown/Word/PPT）----------
    def _safe_filename(self, title, ext):
        cleaned = "".join(c if (c.isalnum() or "\u4e00" <= c <= "\u9fff") else "_" for c in title[:30])
        return f"{cleaned}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{ext}"

    def _save_md(self, md, title):
        """Markdown 内容 -> .md 文件（纯文本，零依赖，便于上传分享）。"""
        path = self.output_dir / self._safe_filename(title, "md")
        path.write_text(md, encoding="utf-8")
        return {"file": str(path)}

    def _minutes_to_word(self, md, title):
        """Markdown 纪要 -> Word(.docx)（v3.0 升级至字体双设置标准）。

        修复点（与 report_generator.export_to_word 对齐）：
        - 字体双设置：w:rFonts 四属性(ascii/hAnsi/eastAsia/cs)，避免中文方块乱码
        - 标题分级字号与颜色：H1 18pt 深蓝、H2 14pt、H3 12pt
        - 表格用真表格 add_table + 表头深蓝底白字 + 斑马纹
        - 段落间距控制
        """
        try:
            from docx import Document
            from docx.shared import Pt, RGBColor
            from docx.oxml.ns import qn
            from docx.oxml import OxmlElement
        except ImportError:
            return {"error": "需要安装 python-docx: pip install python-docx"}

        # 复用 report_generator 的辅助函数（字体双设置标准）
        try:
            from .report_generator import _add_para_spacing, _add_inline_bold, _set_cell_bg
        except ImportError:
            _add_para_spacing = _add_inline_bold = _set_cell_bg = None

        doc = Document()

        # ===== 全局默认样式：Calibri + 宋体东亚字体 =====
        style = doc.styles['Normal']
        style.font.name = 'Calibri'
        style.font.size = Pt(11)
        try:
            rpr = style.element.get_or_add_rPr()
            for ea in rpr.findall(qn('w:rFonts')):
                rpr.remove(ea)
            rfonts = OxmlElement('w:rFonts')
            rfonts.set(qn('w:ascii'), 'Calibri')
            rfonts.set(qn('w:hAnsi'), 'Calibri')
            rfonts.set(qn('w:eastAsia'), '宋体')
            rfonts.set(qn('w:cs'), 'Calibri')
            rpr.append(rfonts)
        except Exception:
            pass

        # ===== 标题样式分级 =====
        for h_idx, h_size, h_color in [(1, 18, (0, 51, 102)), (2, 14, (0, 51, 102)), (3, 12, (51, 51, 51))]:
            try:
                hs = doc.styles[f'Heading {h_idx}']
                hs.font.name = 'Calibri'
                hs.font.size = Pt(h_size)
                hs.font.bold = True
                hs.font.color.rgb = RGBColor(*h_color)
                rpr = hs.element.get_or_add_rPr()
                for ea in rpr.findall(qn('w:rFonts')):
                    rpr.remove(ea)
                rfonts = OxmlElement('w:rFonts')
                rfonts.set(qn('w:ascii'), 'Calibri')
                rfonts.set(qn('w:hAnsi'), 'Calibri')
                rfonts.set(qn('w:eastAsia'), '微软雅黑')
                rfonts.set(qn('w:cs'), 'Calibri')
                rpr.append(rfonts)
            except KeyError:
                pass

        # ===== 解析 markdown =====
        lines = md.split("\n")
        i = 0
        while i < len(lines):
            line = lines[i].rstrip()

            # 表格块（真表格）
            if line.startswith("|") and not line.startswith("|--") and "---" not in line:
                tbl_rows = []
                while i < len(lines) and lines[i].lstrip().startswith("|"):
                    raw = lines[i].strip()
                    if not raw:
                        i += 1
                        break
                    cells = [c.strip() for c in raw.strip("|").split("|")]
                    tbl_rows.append(cells)
                    i += 1
                clean = [r for r in tbl_rows if not all(set(c) <= set("-: ") for c in r)]
                if clean:
                    self._add_minutes_table(doc, clean)
                continue

            if line.startswith("### "):
                p = doc.add_heading(line[4:], level=3)
                if _add_para_spacing:
                    _add_para_spacing(p, before=4, after=4)
            elif line.startswith("## "):
                p = doc.add_heading(line[3:], level=2)
                if _add_para_spacing:
                    _add_para_spacing(p, before=8, after=4)
            elif line.startswith("# "):
                p = doc.add_heading(line[2:], level=1)
                if _add_para_spacing:
                    _add_para_spacing(p, before=12, after=8)
            elif line.startswith("- "):
                p = doc.add_paragraph(line[2:], style='List Bullet')
                if _add_para_spacing:
                    _add_para_spacing(p, before=0, after=2)
            elif line == "---":
                p = doc.add_paragraph("─" * 30)
            elif line:
                p = doc.add_paragraph()
                if _add_inline_bold:
                    _add_inline_bold(p, line)
                else:
                    p.add_run(line)
            i += 1

        path = self.output_dir / self._safe_filename(title, "docx")
        doc.save(str(path))
        return {"file": str(path)}

    def _add_minutes_table(self, doc, rows):
        """会议纪要 Word 真表格（v3.0 字体双设置 + 斑马纹，与 report_generator._add_word_table 对齐）。"""
        from docx.shared import Pt, RGBColor
        from docx.oxml.ns import qn
        from docx.oxml import OxmlElement
        if not rows:
            return
        n_cols = max(len(r) for r in rows)
        rows = [r + [""] * (n_cols - len(r)) for r in rows]
        n_rows = len(rows)
        table = doc.add_table(rows=n_rows, cols=n_cols)
        try:
            table.style = 'Light Grid Accent 1'
        except Exception:
            pass
        table.alignment = 1
        for ri, row in enumerate(rows):
            for ci, cell_text in enumerate(row):
                cell = table.cell(ri, ci)
                cell.text = ""
                p = cell.paragraphs[0]
                run = p.add_run(cell_text)
                run.font.size = Pt(10)
                run.font.name = 'Calibri'
                rpr = run._element.get_or_add_rPr()
                for ea in rpr.findall(qn('w:rFonts')):
                    rpr.remove(ea)
                rfonts = OxmlElement('w:rFonts')
                rfonts.set(qn('w:ascii'), 'Calibri')
                rfonts.set(qn('w:hAnsi'), 'Calibri')
                rfonts.set(qn('w:eastAsia'), '宋体')
                rpr.append(rfonts)
                if ri == 0:
                    run.bold = True
                    run.font.color.rgb = RGBColor(255, 255, 255)
                    _set_cell_bg_safe(cell, "003366")
                else:
                    if ri % 2 == 0:
                        _set_cell_bg_safe(cell, "F0F4FA")
                    run.font.color.rgb = RGBColor(40, 40, 40)

    def _minutes_to_ppt(self, md, title, template="business"):
        """Markdown 纪要 -> PPT(.pptx)，复用 PPTGenerator。"""
        try:
            from .ppt_generator import PPTGenerator
        except ImportError:
            return {"error": "PPT 生成器加载失败"}
        gen = PPTGenerator()
        gen.output_dir = self.output_dir  # 输出到 meetings 目录
        result = gen.generate_from_report(md, title=title, template=template)
        return result

    def _sections_to_ppt(self, sections, title, template="business"):
        try:
            from .ppt_generator import PPTGenerator
        except ImportError:
            return {"error": "PPT 生成器加载失败"}
        gen = PPTGenerator()
        gen.output_dir = self.output_dir
        return gen.generate_ppt(title, sections, template=template)
