# 腾讯会议集成 (v1.5)

把**腾讯会议**作为核心工具融入中层领导/部门总的日常工作。三大场景：

1. **中层领导布置工作**：自动预定腾讯会议 → 会议结束据音视频/转写生成会议纪要(Word/PPT) → 按部门领导要求分发给指定人员或全员。
2. **员工汇报工作**：员工经腾讯会议向部门总汇报 → 汇报结束生成汇报 Word/PPT（按部门总要求）。
3. **部门总基于公司腾讯会议**：据公司会议要求生成部门汇报 PPT、工作汇报 Word；生成工作日历；按日历记录定期提醒。

---

## 一、双模式：真实 API + 无凭证降级

沿用本 skill 的双模式基因，腾讯会议集成同样支持两种模式：

| 条件 | 模式 | 行为 |
|------|------|------|
| 已配置腾讯会议开放平台应用凭证 | API 模式 | 真实调用 REST API：自动预定会议、查询参会人、拉取云录制与 AI 转写/纪要 |
| 未配置凭证 | 记录模式 | 创建会议记录 + 占位会议号/入会链接；可手动粘贴转写文本生成纪要 |

记录模式让功能在受限环境（无凭证/无网络）下也可端到端跑通，是默认模式。

### 1.1 获取应用凭证

1. 登录 [腾讯会议开放平台](https://meeting.tencent.com/) 创建企业自建应用。
2. 获取 `Secret ID`、`Secret Key`、`App ID`、`SDK ID`。
3. 设定管理员 userid（腾讯会议用户体系中的调用者标识）。
4. 开通"会议管理""云录制""AI 纪要/转写"等所需权限。

### 1.2 配置方式

**方式一：配置文件**（推荐）

```bash
python cli.py meeting init-config   # 生成 data/tencent_config.json 模板
```

编辑 `data/tencent_config.json`：

```json
{
  "app_id": "你的AppID",
  "secret_id": "你的SecretID",
  "secret_key": "你的SecretKey",
  "sdk_id": "你的SDKID",
  "admin_userid": "admin001",
  "base_url": "https://api.meeting.qq.com"
}
```

**方式二：环境变量**

```bash
export TENCENT_MEETING_SECRET_ID=...
export TENCENT_MEETING_SECRET_KEY=...
export TENCENT_MEETING_ADMIN_USERID=admin001
# 可选：TENCENT_MEETING_APP_ID / TENCENT_MEETING_SDK_ID / TENCENT_MEETING_BASE_URL
```

**方式三：MCP / Web**

- MCP：调用 `configure_tencent_meeting` 工具。
- Web：访问 `/meetings` 页面 → "腾讯会议凭证配置" 卡片填写保存。

```bash
python cli.py meeting config   # 查看当前配置状态与模式
```

### 1.3 鉴权

每个请求由 `TencentMeetingClient` 自动签名：`X-TC-Key`(SecretID) / `X-TC-Signature`(HMAC-SHA256) / `X-TC-Ts`(时间戳) / `X-TC-Registered`。用户无需关心签名细节。

---

## 二、数据模型

### tencent_meetings 表

| 字段 | 说明 |
|------|------|
| id | 主键 |
| topic | 会议主题 |
| meeting_type | work_assignment / employee_report / company / department |
| start_time / end_time | YYYY-MM-DD HH:MM |
| duration_minutes | 时长 |
| meeting_code / meeting_id_remote / join_url | 腾讯会议号 / 远程ID / 入会链接 |
| host_name / host_id | 主持人 |
| status | scheduled / in_progress / ended / cancelled |
| attendees | 参会人 JSON（含员工 id/name） |
| recording_url | 云录制地址 |
| transcript | 转写文本 |
| minutes_md | 结构化纪要 Markdown |
| minutes_doc_path / minutes_ppt_path / minutes_md_path | 生成的 Word / PPT / Markdown 路径 |
| source_meeting_id | 部门汇报派生自的公司会议 ID |
| config_mode | api / manual / derived |

### meeting_distributions 表

| 字段 | 说明 |
|------|------|
| meeting_id | 外键 → tencent_meetings.id |
| recipient_type | all / specific / group |
| recipient_ids | 收件人 ID 列表 JSON |
| document_path / doc_format | 文档路径 / md·word·ppt |
| notification_draft | 通知草稿文本 |
| status | drafted / sent |

### calendar_events 增强（v1.5 新列）

| 字段 | 说明 |
|------|------|
| meeting_id | 关联的腾讯会议 ID |
| repeat_rule | 循环规则：daily / weekly / monthly / NULL |
| reminder_time | 定时提醒 HH:MM |

---

## 三、三大工作流

### 工作流 1：中层领导布置工作

```
book_work_assignment_meeting(topic, start_time, attendee_ids, ...)
        │  （会议进行）
        ▼
import_meeting_transcript(meeting_id, transcript)   # 记录模式手动粘贴
   或 fetch_meeting_transcript(meeting_id)            # API 模式自动拉取
        ▼
generate_meeting_minutes(meeting_id, fmt="md"|"word"|"ppt", auto_create_tasks=True)
   -> 结构化纪要 + 生成 Markdown/Word/PPT（默认 md 纯文本便于上传）+ 抽取行动项建任务 + 抽取时间节点建日历
        ▼
distribute_meeting_minutes(meeting_id, recipient_type="all"|"specific"|"group",
                           recipient_ids=[], doc_format="md"|"word"|"ppt")
   → 落库分发记录 + 草拟通知（不实际发送，由 Agent/用户送达）
```

### 工作流 2：员工汇报工作

```
book_employee_report_meeting(employee_id, start_time, host_name="部门总")
        │  （员工汇报进行）
        ▼
import_meeting_transcript / fetch_meeting_transcript
        ▼
generate_employee_report_doc(meeting_id, fmt="md"|"word"|"ppt")   # 默认 md，按部门总要求
   → 生成汇报文档 + 落 work_reports
```

### 工作流 3：部门总基于公司会议

```
（公司会议已结束并生成纪要）
        ▼
generate_department_report(company_meeting_id, fmt="md"|"word"|"ppt", title)  # 默认 md，统一入口
generate_department_report_ppt / generate_department_report_word(...)          # 向后兼容包装，等价 fmt=ppt/word
        ▼
generate_work_calendar_from_meeting(meeting_id)              # 抽取行动项/节点 → 工作日历
        ▼
get_meeting_reminders(days=3)                                 # 按日历记录定期提醒
schedule_reminder(meeting_id, event_date, repeat_rule=...)    # 手动安排循环提醒
```

---

## 四、MCP 工具（24 个）

| 工具 | 说明 |
|------|------|
| `configure_tencent_meeting` | 配置应用凭证（写入 data/tencent_config.json） |
| `get_tencent_meeting_config` | 查看配置状态（api/manual 模式） |
| `book_tencent_meeting` | 通用预定会议 |
| `book_work_assignment_meeting` | 一键预定工作布置会议 |
| `book_employee_report_meeting` | 预定员工汇报会议 |
| `list_tencent_meetings` | 列出会议记录（按类型/状态） |
| `get_meeting_detail` | 会议详情（含纪要、分发记录） |
| `update_meeting_status` | 更新状态（scheduled/in_progress/ended/cancelled） |
| `import_meeting_transcript` | 导入转写文本 |
| `fetch_meeting_transcript` | 从 API 拉取转写并入库 |
| `generate_meeting_minutes` | 生成会议纪要(Markdown/Word/PPT，默认md)，可选自动建任务/日历 |
| `distribute_meeting_minutes` | 分发纪要给全员/指定/分组（默认md） |
| `generate_employee_report_doc` | 员工汇报 -> Markdown/Word/PPT（默认md） |
| `generate_department_report` | 基于公司会议生成部门汇报(Markdown/Word/PPT，默认md) |
| `generate_department_report_ppt` | 向后兼容，等价 fmt=ppt |
| `generate_department_report_word` | 向后兼容，等价 fmt=word |
| `generate_work_calendar_from_meeting` | 从会议生成工作日历事件 |
| `get_meeting_reminders` | 获取近期会议相关提醒 |
| `read_meeting_minutes` | 直接读取会议纪要 Markdown 文本（无需下载） |
| `get_meeting_full_content` | 获取转写+纪要全文（纯文本） |
| `read_document_text` | 读取已生成 Word/PPT 的 Markdown 源文本 |
| `prepare_meeting_brief` | 会前简报：参会人画像+历史会议+关联任务+准备清单（v3.3） |
| `cancel_tencent_meeting` | 取消会议，同步本地状态并关闭关联日历（v3.3） |
| `delete_meeting` | 删除会议本地记录（不调远程 API，v3.3） |

调用示例：

```json
{"name": "book_work_assignment_meeting", "arguments": {
  "topic": "Q3工作布置", "start_time": "2026-08-01 10:00",
  "attendee_ids": [1, 2, 3], "host_name": "张经理"}}

{"name": "generate_meeting_minutes", "arguments": {
  "meeting_id": 1, "fmt": "md", "auto_create_tasks": true}}

{"name": "distribute_meeting_minutes", "arguments": {
  "meeting_id": 1, "recipient_type": "all", "doc_format": "md"}}
```

---

## 五、Mode A（零依赖）支持

在 Mode A 下，腾讯会议以 `leader-data/meetings/meetings.json` 存储，结构与 Mode B 表字段一致。AI Agent 读取/追加 JSON 即可完成预定、纪要、分发的记录；真实 API 调用需 Mode B 环境。

---

## 六、CLI

```bash
python cli.py meeting config        # 查看配置状态
python cli.py meeting init-config   # 生成配置模板
python cli.py meeting list          # 列出本地会议记录
```

## 七、Web UI

访问 `/meetings`：预定会议、查看会议详情、导入/拉取转写、生成 Word/PPT 纪要、分发、生成工作日历、查看近期提醒、配置凭证、下载文档（`/api/meetings/<id>/download`）。

## 八、常见问题

- **纪要质量**：转写→纪要为规则化结构抽取（讨论要点/决议/行动项/时间节点）。如需更精炼的语义总结，可由 AI Agent 在生成后进一步润色 `minutes_md`。
- **分发未实际发送**：本 skill 不引入 SMTP。分发会生成文档 + 记录收件人 + 草拟通知，由 Agent/用户通过既有渠道送达。
- **API 报错**：检查凭证、权限、`admin_userid` 是否属于企业通讯录、网络可达 `api.meeting.qq.com`。`get_tencent_meeting_config` 可查看模式与配置。
- **依赖缺失**：`requests`（API 模式）、`python-docx`（Word）、`python-pptx`（PPT）缺失时返回 `{"error": "需要安装 X"}`，不崩。
