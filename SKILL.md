---
name: mid-leader-assistant
version: "3.5.0"
display_name: 中层领导工作助理
display_name_en: Mid Leader Assistant
description_zh: "中层领导日常工作助理：日志/日历/任务/员工/1对1/OKR/汇报 PPT/邮件/内容撰写/绩效/搜索/腾讯会议，v3.0 新增人员管理（人才盘点九宫格/离职预警/PIP）、跨部门协作、对上汇报与团队深度分析。v3.3 新增会前简报生成器、会议取消/删除工具、员工搜索扩展、5个内容模板与114个MCP工具。v3.4 新增发布前一致性校验；v3.5 将 DDL 文档改为代码生成、补强五类测试盲区并澄清零依赖模式边界。"
description_en: "Daily work assistant for mid-level managers: journals, calendar, tasks, staff, 1-on-1s, OKR, reporting decks, email, writing, performance reviews, search and Tencent Meeting — plus people management (talent nine-box, attrition alerts, PIPs), cross-team collaboration, upward reporting and deep team analytics. v3.3 adds meeting brief generator, cancel/delete meeting tools, extended employee search, 5 content templates and 114 MCP tools. v3.4 adds a pre-release consistency gate; v3.5 generates schema docs from DDL, closes five test gaps and clarifies zero-dependency mode boundaries."
description: >
  中层领导日常工作助理。日志·日历·任务·员工·1对1·OKR·汇报PPT·邮件·内容撰写·绩效·搜索·腾讯会议。
  v3.0 新增：人员管理（团建/培训/技能矩阵/人才盘点九宫格/离职预警/PIP）、跨部门协作（协作项目/请求工单/沟通话术库/利益相关方）、
  对上汇报（述职报告/请示签报/年终总结/战略规划模板）、团队深度分析（负荷均衡/情绪趋势/协作网络/人效）、
  matplotlib图表引擎+postcheck校验。
  v3.1 修复：图表 PNG 默认输出到 tempdir（避免二进制文件上传被拒）。
  v3.1.1 修复：SQLite 数据库 `leader_assistant.db` 默认输出到 tempdir（避免二进制文件上传被拒）。
  v3.2 修复：备份列表/协作网络/情绪趋势/离职预警 4 处隐性 bug；work_logs 支持员工归属；Excel 导出默认 tempdir。
  v3.3 新增：会前简报生成器（参会人画像+历史会议+关联任务+准备清单）；
  会议取消/删除工具（同步关闭关联日历事件）；员工搜索扩展（工作内容/分组）；
  5 个内容模板（项目复盘/招聘申请/会议取消/OKR双周更新/客户投诉）；
  LogManager 支持 employee_id 过滤；scripts/utils.py 共享工具（路径解析/文件名安全）；
  tencent_meetings 表新增 cancel_reason 列。
  双模式：纯文本零依赖 + Python全功能（SQLite、Web仪表盘、114个MCP工具）。
  腾讯会议全流程：会前简报→预定/取消会议→转写/云录制→会议纪要(MD/Word/PPT)→行动项自动建任务→分发→日历循环提醒。
  字体双设置：PPT/Word/Excel/PDF 中文字体防方块乱码、Word 真表格、Excel 列宽+斑马纹+冻结、PDF CID字体。
  触发："写周报""记录工作""添加日程""布置任务""生成汇报PPT""1对1谈话""设定OKR""团队汇总""绩效排名"
  "预定腾讯会议""取消会议""会前准备""会议简报""会议纪要""转写""云录制""分发纪要""会后跟进"
  "团建""培训""技能矩阵""人才盘点""离职风险""PIP""跨部门协作""述职报告""请示报告""年终总结"
  "工作负荷""情绪趋势""协作网络""人效分析""生成图表""报告校验""项目复盘""招聘申请""OKR进度""客户投诉"。
slug: mid-leader-assistant
displayName: 中层领导工作助理 Mid-Leader Assistant
author: 社区开发者
license: MIT
metadata:
  hermes:
    tags: [中层管理, 工作助理, 任务追踪, PPT生成, 汇报材料, OKR管理, 团队管理, 双模式, 腾讯会议, 人员管理, 跨部门协作, 人才盘点, 述职报告, 离职预警]
    category: 效率工具
  xiaping_trigger: [管理, 领导, 工作, 汇报, 任务, 日志, PPT, OKR, 团队, 腾讯会议, 会议纪要, 会前准备, 取消会议, 会议提醒, 转写, 团建, 培训, 人才, 盘点, 述职, 请示, 协作, 话术, 离职, PIP, 负荷, 人效, 项目复盘, 招聘, 客户投诉]
  xiaping_category: [效率工具, 企业管理]
  xiaping_tags: [任务管理, 汇报生成, 1对1谈话, OKR目标, 内容撰写, 双模式, 腾讯会议集成, 会议纪要, 会前简报, 会议提醒, 人员培养, 技能矩阵, 人才九宫格, 跨部门协作, 沟通话术, 述职报告, 请示签报, 团队分析]
---

# 中层领导工作助理 (Mid-Leader Assistant) v3.5.0

为中层管理者提供一站式日常工作支持，共 **20 大功能模块**。双模式设计：
**Mode A（零依赖纯文本）覆盖约 11 类基础能力**（日志/日历/任务/员工/1对1/OKR/汇报/邮件/内容撰写/数据分析/会议记录），
**其余 9 类**（团建与培训、人才盘点、离职预警与 PIP、协作项目与请求、沟通话术、利益相关方、团队深度分析、图表引擎、报告校验）需 Mode B（Python + MCP/CLI）；详见 `references/mode-a-zero-dep.md`。

---

## 一、模式检测

| 条件 | 模式 | 数据层 | 执行方式 |
|------|------|--------|---------|
| 无 Python 环境 | Mode A | `leader-data/` JSON+MD | 文件读写，见 `references/mode-a-zero-dep.md` |
| 有 Python 3.9+ | Mode B | SQLite `data/leader_assistant.db` | CLI / MCP / Web UI，见 `references/mode-b-python.md` |

---

## 二、意图路由（精简版）

完整路由表见 `references/mcp-tools-catalog.md`。下表为常用功能快查：

| 用户关键词 | 功能 | Mode B MCP 工具 |
|-----------|------|-----------------|
| 日志、记录 | 工作日志 | `add_log` / `get_logs` |
| 日程、日历、提醒 | 日历管理 | `add_calendar_event` / `get_reminders` |
| 任务、待办、看板、分配给 | 任务管理 | `create_task` / `list_tasks` / `update_task_status` / `batch_create_tasks` |
| 员工、画像、部门 | 员工管理 | `add_employee` / `search_employee` / `get_employee_profile` |
| 1对1、谈话、面谈 | 1对1 谈话 | `add_one_on_one` / `list_one_on_one` |
| OKR、目标、关键结果 | OKR 管理 | `create_okr` / `add_key_result` / `get_okr_summary` |
| 周报/月报/季度汇报 | 报告生成 | `generate_report("weekly"|"monthly"|"quarterly")` |
| PPT、演示、slides | PPT 生成 | `generate_ppt` / `generate_team_overview_ppt` |
| 邮件、解析、提取时间节点 | 邮件处理 | `parse_email` / `calendar_from_email` |
| 仪表盘、健康度、告警、排名 | 数据分析 | `get_dashboard_overview` / `get_team_health` / `get_alerts` / `get_team_ranking` |
| 腾讯会议、预定会议 | 会议预定 | `book_tencent_meeting` / `book_work_assignment_meeting` / `book_employee_report_meeting` |
| 会前简报、议程准备 | 会前简报 | `prepare_meeting_brief` |
| 取消会议、会议改期 | 会议取消 | `cancel_tencent_meeting` / `update_meeting_status` |
| 转写、云录制、AI转写 | 转写获取 | `import_meeting_transcript` / `fetch_meeting_transcript` |
| 会议纪要、行动项 | 会议纪要 | `generate_meeting_minutes` / `read_meeting_minutes` |
| 分发纪要、全员通知 | 纪要分发 | `distribute_meeting_minutes` |
| 会议提醒、循环提醒 | 会议日历提醒 | `generate_work_calendar_from_meeting` / `get_meeting_reminders` |
| **v3.0 人员管理** | | |
| 团建、士气调研 | 团队建设 | `create_team_activity` / `list_team_activities` / `add_mood_survey` / `get_mood_trend` |
| 敬业度、eNPS | 敬业度调研 | `add_engagement_survey` / `get_team_building_summary` |
| 培训、技能矩阵、技能差距 | 人员培养 | `create_training` / `set_skill` / `get_skill_gaps` |
| 人才盘点、九宫格、高潜 | 人才盘点 | `create_talent_review` / `get_nine_box` / `get_high_potential_pool` |
| 离职风险、员工不稳定 | 离职预警 | `assess_turnover_risk` / `assess_team_turnover` |
| PIP、绩效改进 | 绩效改进 | `create_pip` / `add_pip_checkin` / `complete_pip` |
| **v3.0 跨部门协作** | | |
| 跨部门、协作项目、工单 | 跨部门协作 | `create_collab_project` / `create_collab_request` / `respond_collab_request` |
| 沟通话术、如何沟通 | 沟通话术库 | `list_communication_scripts` / `render_communication_script` / `search_communication_scripts` |
| 利益相关方、干系人 | 利益相关方 | `add_stakeholder` / `get_stakeholder_map` |
| **v3.0 对上汇报** | | |
| 述职、晋升述职 | 述职报告 | `list_content_templates("述职报告")` / `render_content_template` |
| 请示、签报、预算申请 | 请示签报 | `list_content_templates("请示签报")` / `render_content_template` |
| 年终总结、年度规划 | 年终规划 | `list_content_templates("年终总结")` / `render_content_template` |
| **v3.0 团队分析 + 图表** | | |
| 工作负荷、超载、空闲 | 负荷分析 | `analyze_workload_balance` |
| 情绪趋势、情绪下降 | 情绪分析 | `analyze_mood_trend` |
| 协作网络、信息孤岛 | 协作分析 | `analyze_collaboration_network` |
| 人效、效率排名 | 人效分析 | `analyze_efficiency` |
| 生成图表、柱状图、饼图、雷达图 | 图表生成 | `generate_chart`（输出 PNG） |
| 报告校验、字体检查 | 报告校验 | `postcheck_report` |

---

## 三、腾讯会议全流程闭环

凡涉及"开会"的请求，默认走腾讯会议模块，按阶段串工具链：

**会前**：`prepare_meeting_brief` → `book_tencent_meeting`
**会中**：`update_meeting_status("in_progress"|"ended"|"cancelled")`
**会后**：`fetch_meeting_transcript` → `generate_meeting_minutes` → `distribute_meeting_minutes` → `generate_work_calendar_from_meeting` + `get_meeting_reminders`

凭证配置与全部 24 个会议工具参数见 `references/tencent-meeting.md`。

---

## 四、执行步骤

### Mode A 执行流程
1. 在 Agent 工作目录下创建 `leader-data/` 目录及其子目录（结构见 `references/mode-a-zero-dep.md`）
2. 识别用户意图（查上表），定位对应的 JSON/MD 文件
3. 读取文件 → 按数据模型修改 → 写回。必填字段约束见 `references/mode-a-zero-dep.md`
4. 按 `references/templates-all.md` 中的模板格式输出结果

### Mode B 执行流程
1. 首次使用执行 `python cli.py init` 初始化数据库
2. 识别用户意图（查上表），调用对应 MCP 工具。完整参数见 `references/mcp-tools-catalog.md`
3. 可选：`python cli.py web` 启动 Web UI，`python cli.py seed` 导入示例数据
4. 可选：`python cli.py backup` 备份数据，`python cli.py export` 导出 Excel
5. 发布前：`python cli.py consistency` 校验版本链/工具数/测试数/表索引/页面数与文档引用

---

## 五、输出规范

1. **数据优先**：先展示核心数据（表格/清单），再给出文字解读
2. **可操作**：每个输出包含明确的下一步操作建议
3. **格式一致**：日期统一 `YYYY-MM-DD`，金额保留2位小数，百分比保留1位
4. **错误透明**：数据缺失时标注 `[缺失]`，不静默跳过

### 错误处理

| 场景 | 处理方式 |
|------|---------|
| 必需数据缺失 | 主动询问用户（如：报告需要指定类型） |
| 文件不存在 | 提示创建或跳过 |
| Mode B 依赖缺失 | 降级到 Mode A 零依赖模式 |
| 搜索无结果 | 提示"未找到匹配结果" |

---

## 六、报告生成质量铁律（v3.0）

生成 Word/PPT/PDF 报告时**必须**遵守：

### 字体铁律

| 格式 | 要求 | 违反后果 |
|------|------|---------|
| Word(.docx) | 每个 run 必须 4 属性设置 `w:rFonts`(ascii/hAnsi/eastAsia/cs) | 中文显示为方块□ |
| Word 大字号(≥16pt) | 必须显式设行距 `spacing.line` | 字顶被裁切 |
| PPT(.pptx) | `_set_run_font` 双设置(Latin+EastAsia+hint=eastAsia) | 中文方块乱码 |
| PPT 图表 | 必须 `_apply_chart_fonts` 递归注入 a:ea 字体 | 图表标签中文方块 |
| PDF | reportlab 注册 `STSong-Light` CID 字体，失败时标注 `pdf_font_fallback` | 中文变方块 |
| **只允许的字体** | 宋体/黑体/微软雅黑/Times New Roman/Calibri/Arial | 非系统字体缺失 |

### 图表铁律（matplotlib chart_engine）
- 饼图默认转环形图（hole 65%），切片<3% 合并到「其他」，<5% 用引导线
- 柱状图标签平均 CJK 宽度>5 时自动转横向
- 折线图只标注首/末/最大/最小 4 个点
- 低饱和填充（#EFF6FF 等），高饱和色仅用于边框
- PNG 最小字号 10pt（rcParams font.size=11）

### postcheck 必检项
生成报告后运行 `postcheck_report(file_path)`，必须达到 PASS 或 WARN 级别才能分发：
- ✅ 每个 run 有 eastAsia 字体
- ✅ 长表格 repeatRows=1（跨页重复表头）
- ✅ 无 `[TODO:xxx]` / `{key}` 残留占位符
- ✅ 图表字体注入无失败
- ❌ 任何 FAIL 级问题必须修复后重发

---

## 七、参考文件索引

| 文件 | 内容 | 何时查阅 |
|------|------|---------|
| `references/mode-a-zero-dep.md` | Mode A 目录结构、JSON 格式、全部操作指令 | 使用零依赖模式时 |
| `references/mode-b-python.md` | Mode B 安装、CLI、MCP、Web UI 路由 | 使用 Python 模式时 |
| `references/templates-all.md` | 报告/PPT/邮件/纪要等输出模板 | 生成汇报或撰写内容时 |
| `references/data-schemas.md` | 所有数据模型的字段定义（含 v3.0 新表） | 需要了解字段约束时 |
| `references/mcp-tools-catalog.md` | 114 个 MCP 工具的参数和调用示例 | 调用 MCP 工具时 |
| `references/tencent-meeting.md` | 腾讯会议集成：凭证配置、三大工作流、24 个工具 | 使用腾讯会议功能时 |
| `tests/` | 205 个自动化测试用例 | 验证功能正确性时 |

---

## 进阶：跨 Skill 联动（v1.7.0）

| 联动场景 | 配合 Skill | 工作流 |
|---------|-----------|--------|
| 部门会议纪要→销售跟进 | `tencent-meeting-followup` | 本 Skill 生成纪要 → Followup Skill 提取需求 → 排跟进 |
| 1对1 谈话→候选人分析 | `tencent-meeting-OCR` | 本 Skill 记录 transcript → OCR Skill 的 DISC 推断 |
| 任务逾期→定时提醒 | `tencent-meeting-followup` | 检测逾期 → Followup Skill 的 check_reminders |
| 绩效排名→HR 面试 | `tencent-meeting-hr-interview` | 绩效排名 → HR Interview Skill 安排面谈 |

---

## 🧹 上传前清理（v3.1 新增）

skill 内**不应**包含二进制文件。运行后如产生 `.pyc` 缓存、临时图表、pytest_cache，**上传时会触发"禁止上传二进制文件"错误**。

```bash
# 清理所有 Python 缓存 + pytest_cache（推荐每次打包前运行）
python cli_clean_pyc.py

# 推荐：设置环境变量避免 .pyc 生成
export PYTHONDONTWRITEBYTECODE=1   # Linux/Mac
set PYTHONDONTWRITEBYTECODE=1      # Windows CMD
```

### v3.1 关键修复

- ✅ `chart_engine.py` 默认输出改到 `%TEMP%/mid-leader-assistant/charts/`
- ✅ 支持环境变量 `MID_LEADER_CHARTS_DIR` 自定义路径
- ✅ `cli.py` / `web_app.py` / `mcp_server.py` / `chart_engine.py` 顶部 `sys.dont_write_bytecode`
- ✅ 新增 `cli_clean_pyc.py`（一键清理 __pycache__ + .pyc + .pytest_cache）
- ✅ 物理删除 9 个 PNG + .pytest_cache + 所有 __pycache__

---

## 更新日志

### v3.5.0 (2026-11-29) — 字段级对账与盲区补齐
- `references/data-schemas.md` 改由 `scripts/gen_schema_docs.py` 从 `models.py` DDL 生成：补齐 `task_dependencies` 与 8 处字段漂移，24 表逐表非空。
- 一致性闸 12 → 16 项：新增变更日志版本唯一、`_meta.features` 当前态数字、数据模型文档与 DDL 一致、工具目录分节计数。
- 补齐 8 项测试盲区：六类图表、`postcheck_report`、seed 相对日期、`MID_LEADER_DB_DIR` 覆盖、`init_db` 幂等、DDL 文档同步、changelog 去重、目录分节计数；测试 197 → 205。
- 修正 `add_mood_survey` 隐藏参数 `survey_type`、会议工具注释数、工具目录 4 处分节计数、`_meta.json` 重复的 1.4.0 与 40 索引旧值。
- 澄清 Mode A 零依赖模式边界：仅覆盖约 11 类基础能力，其余 9 类需 Mode B。

### v3.4.0 (2026-11-29) — 一致性治理与缺口补全
- 新增 `scripts/consistency.py` 与 `python cli.py consistency`：对账版本链（SKILL/_meta/MCP/包/CLI/Web/README）、
  MCP 工具注册与处理器、工具目录覆盖、测试数量、数据库表/索引、Web 页面、文档引用与交付卫生
- 修正过期声明：工具数 107→114、测试数 158→197、索引 40→47、Web 页面 11→16、会议工具 17→24
- 修正悬空工具名：`draft_reply`→`calendar_from_email`、`schedule_meeting_reminder`→`get_meeting_reminders`
- 依赖补齐 matplotlib/numpy/reportlab/pytest；models/chart_engine/export_manager 统一走 `scripts/utils.py`
- 修复 `python cli.py` 空参输出 None（docstring 位置）；seed 示例任务改用相对日期；PPT 模板枚举补 `tech`
- MCP 工具目录补齐 v3.0/v3.3 新增工具；data-schemas 补 11 张 v3.0 表；static 样式表真实引用

### v3.3.0 (2026-10-04) — 功能增强
会前简报生成器、会议取消/删除、员工搜索扩展、5 个内容模板、`scripts/utils.py`、tencent_meetings 新增 cancel_reason；MCP 107→114，测试 158→188。

### v3.2.0 (2026-08-18) — 隐性 bug 修复与数据层增强
- 修复 `models.list_backups` 缺失 datetime 导入（调用必崩）；协作网络分析笛卡尔积导致边计数虚高 N 倍；
  情绪趋势记录≤3条时假"上升"；离职预警日志活跃度误用全团队日志
- `work_logs` 新增 `employee_id` 列（兼容旧库），`add_log` 支持员工归属
- Excel 导出默认输出到 tempdir（`MID_LEADER_EXPORTS_DIR` 可自定义），与 DB/图表二进制隔离策略一致
- 测试 144 → 158

### v3.1.1 (2026-08-11) — 数据库修复
`scripts/models.py` 默认数据库路径改到 `%TEMP%/mid-leader-assistant/db/`，支持 `MID_LEADER_DB_DIR` 环境变量

### v3.1 (2026-08-11) — 上传清理修复
PNG 默认输出到 tempdir + 入口脚本 sys.dont_write_bytecode + 新增清理脚本

### v3.0 — 20 大功能模块
人员管理 / 跨部门协作 / 对上汇报 / 团队分析 / matplotlib 图表引擎
