# 中层领导工作助理 (Mid-Leader Assistant)

<a id="top"></a>

![封面：中层领导 工作助理 — Mid-Leader Assistant](assets/cover.png)

> **中文** · 中层领导助理：日志、任务、OKR、绩效、1 对 1、汇报 PPT 与邮件，人才九宫格、离职预警、PIP 与述职报告
>
> **English** · Mid-level manager assistant: journals, tasks, OKRs, performance, 1:1s, decks and email, plus talent nine-box, attrition alerts, PIPs and review reports

**Start here / 从这里开始** · [⚡ Quickstart / 30 秒上手](#quickstart) · [English](#english) · [Download ZIP / 下载](https://github.com/xiaciyiding24/mid-leader-assistant/releases/latest/download/mid-leader-assistant.zip) · [All 29 Skills / 全部合集](https://github.com/xiaciyiding24/xiaciyiding24)

**中文** · [English](#english)

---

<!-- quickstart:start -->
## ⚡ 30 秒上手 · 30-second quickstart

**1. 让 Agent 自己装（推荐）**：把本仓库链接发给支持 `SKILL.md` 的 Agent（Claude Code / Codex / WorkBuddy 等），直接说：

> 帮我安装这个 Skill：https://github.com/xiaciyiding24/mid-leader-assistant。阅读 SKILL.md 后，用 mid-leader-assistant 帮我整理今日团队日志并生成周报。

**Let your Agent install it (English)**: send this repo URL to a `SKILL.md`-compatible Agent and say:

> Install this skill: https://github.com/xiaciyiding24/mid-leader-assistant. Read SKILL.md and help me with my first task.

**2. 下载 ZIP / Download ZIP**

[![Download ZIP](https://img.shields.io/badge/Download_ZIP-2ea44f?style=for-the-badge&logo=github&logoColor=white)](https://github.com/xiaciyiding24/mid-leader-assistant/releases/latest/download/mid-leader-assistant.zip) [![All 29 Skills](https://img.shields.io/badge/All_29_Skills-0969da?style=for-the-badge&logo=github&logoColor=white)](https://github.com/xiaciyiding24/xiaciyiding24)

⭐ [喜欢就点个 Star / Star this repo](https://github.com/xiaciyiding24/mid-leader-assistant/stargazers) — 你的 Star 会帮助更多人发现这个 Skill。/ Your star helps more people discover it.

解压后，把仓库根目录（`SKILL.md` 所在处）放进 Agent 的 Skills 目录；也可以从命令行安装：

```bash
# 一条命令安装（推荐，自动识别 SKILL.md）/ one-command install via skills CLI
npx skills@latest add xiaciyiding24/mid-leader-assistant
# 或者 / or clone the repo
git clone https://github.com/xiaciyiding24/mid-leader-assistant.git
```

**English**: unzip the download and put the repository root (where `SKILL.md` lives) into your Agent’s skills directory, or run the git clone command above.

**环境 / Requires**：Python · see requirements.txt for full mode; SKILL.md-only mode also works · [完整说明 / Docs ↓](#english) · [回到顶部 / Top ↑](#top)
<!-- quickstart:end -->

---
> 为中层管理者提供一站式日常工作支持：日志·日历·任务·员工·1对1·OKR·汇报PPT·邮件·内容撰写·绩效·搜索·腾讯会议·会前简报

## 核心功能（20 项）

| 功能 | 说明 |
|------|------|
| 工作日志 | 记录每日工作，按月归档，支持搜索和统计 |
| 工作日历 | 创建日程提醒，从邮件提取时间节点 |
| 汇报材料 | 自动生成周报/月报/季度汇报 |
| PPT 制作 | 生成 .pptx 演示文稿（4种风格模板） |
| 员工管理 | 添加/编辑/搜索/批量导入，员工画像 |
| 任务管理 | 创建/分配/追踪，看板视图，批量操作、逾期检测 |
| 1对1谈话 | 记录内容 + 心情 + 评分 + 行动项 |
| 团队汇总 | 周/月/季度绩效统计、排名 |
| 邮件处理 | 解析邮件提取行动项和时间节点 |
| OKR管理 | 创建OKR、追踪关键结果、进度自动计算 |
| 内容撰写 | 14 大类 33 个模板：邮件/周报/月报/会议纪要/通知/绩效/项目复盘/招聘申请/OKR双周更新/客户投诉等 |
| 数据分析 | 仪表盘、健康度告警、全局搜索、进化引擎 |
| 腾讯会议集成 | 会前简报→预定/取消会议→转写生成纪要(Word/PPT)→分发→员工汇报→部门汇报→工作日历与定期提醒 |
| 人员管理（v3.0） | 团建/培训/技能矩阵/人才盘点九宫格/离职预警/PIP |
| 跨部门协作（v3.0） | 协作项目 RACI、请求工单、沟通话术库、利益相关方四象限 |
| 对上汇报（v3.0） | 述职报告/请示签报/年终总结/战略规划模板 |
| 团队深度分析（v3.0） | 负荷均衡/情绪趋势/协作网络/人效排名 |
| 图表引擎（v3.0） | 6 类图表（柱/线/环/雷达/热力/组合），PNG 输出到 tempdir |
| 报告校验（v3.0） | postcheck 检查中文字体、跨页表头、占位符残留 |
| 自我进化（v1.3） | 偏好学习、行为模式分析、PPT 模板偏好 |

## 两种使用方式

### 方式一：零依赖模式（Mode A）

只需加载 `SKILL.md` 即可使用，无需安装任何软件。

- 适用：任意 AI Agent（Claude/GPT 等）、受限企业电脑、快速上手
- 数据：本地 JSON + Markdown 文件存储
- 能力：全部 20 项功能（纯文本输出）

### 方式二：Python 完整模式（Mode B）

提供数据库持久化、Web 可视化仪表盘和 114 个 MCP 工具。

```bash
pip install -r requirements.txt
python cli.py init    # 初始化数据库
python cli.py seed    # 导入示例数据（可选）
python cli.py web     # 启动 Web UI → http://127.0.0.1:5003
python cli.py mcp     # 启动 MCP Server (JSON-RPC 2.0 over stdio)
python cli.py test    # 运行测试套件（205个用例）
python cli.py consistency  # 发布前一致性校验（版本/工具/测试/表/页面）
```

- 数据：SQLite 数据库（WAL模式、外键约束、47个索引、24张表）
- Web UI：16 个页面路由（11 个独立模板 + 5 个内联页面）
- MCP 工具：114 个工具覆盖全部功能（v3.3 新增 7 个：会前简报/会议取消/会议删除/日志搜索/日志列表/日历更新/任务详情）
- 导出：支持 Excel(.xlsx) / Word(.docx) / PPT(.pptx)，默认输出到 tempdir（v3.2）

## 快速上手

| 说法 | 触发功能 |
|------|----------|
| "帮我记录今天的工作" | 工作日志 |
| "添加一个下周三的会议" | 日历事件 |
| "写一份本周的周报" | 周报生成 |
| "布置任务给张三：完成Q3方案，周五前" | 任务创建 |
| "帮我生成Q3汇报PPT" | PPT生成 |
| "添加新员工李四，技术部前端工程师" | 员工管理 |
| "和李四做个1对1谈话" | 1对1记录 |
| "设定Q3 OKR目标" | OKR管理 |
| "解析这封邮件" | 邮件处理 |
| "预定腾讯会议布置Q3工作" | 腾讯会议预定 |
| "生成会前简报" | 会前简报（v3.3） |
| "取消明天14点的会议" | 会议取消（v3.3） |
| "生成会议纪要并全员分发" | 会议纪要+分发 |
| "员工汇报生成Word" | 员工汇报文档 |
| "根据公司会议生成部门汇报PPT" | 部门汇报 |
| "从会议生成工作日历并提醒" | 工作日历+提醒 |
| "项目复盘" | 项目复盘报告（v3.3） |
| "提交招聘申请" | 招聘需求申请（v3.3） |
| "客户投诉回复" | 客户投诉回复（v3.3） |
| "导出团队任务到Excel" | 数据导出 |
| "备份数据库" | 数据备份 |

## 项目结构

```
mid-leader-assistant/
  SKILL.md              # 技能主文件（AI Agent 入口）
  README.md             # 本文件
  _meta.json            # 元数据（版本/变更日志）
  cli.py                # 命令行工具
  mcp_server.py         # MCP 服务器（114个工具）
  web_app.py            # Flask Web 仪表盘
  scripts/              # 核心业务模块（32个，含 utils.py + consistency.py + gen_schema_docs.py）
  references/           # 参考文档（6个）
  templates/            # Web UI HTML 模板（11个）
  static/               # 前端静态资源（css_style.css）
  tests/                # 测试套件（205个用例）
```

## 版本历史

| 版本 | 日期 | 主要更新 |
|------|------|---------|
| **v3.5.0** | 2026-11-29 | 🧭 **字段级对账与盲区补齐**：`data-schemas.md` 改由 `scripts/gen_schema_docs.py` 从 DDL 生成（24 表全覆盖、修 8 处字段漂移）；一致性闸 12→16 项（changelog 去重、`_meta.features` 当前态数字、DDL 文档同步、工具目录分节计数）；补 8 项测试（六类图表/postcheck/seed 相对日期/DB 环境覆盖/init_db 幂等），测试 197→205；修 `add_mood_survey` 隐藏参数、工具目录分节计数、`_meta.json` 重复 1.4.0 与 40 索引旧值；澄清 Mode A 仅覆盖约 11 类基础能力 |
| v3.4.0 | 2026-11-29 | 🧭 **一致性治理与缺口补全**：新增 `scripts/consistency.py` 与 `python cli.py consistency`，对账版本链/114 工具/测试数/24 表 47 索引/16 页面/文档引用；修正工具数 107→114、测试 158→197、索引 40→47、页面 11→16；修正 `draft_reply`/`schedule_meeting_reminder` 悬空工具名；补齐 matplotlib/numpy/reportlab/pytest 依赖；utils 真正统一 DB/图表/导出路径；修复 CLI 空参输出 None 与 seed 过期日期；PPT 枚举补 tech；工具目录与 data-schemas 补齐 v3.0/v3.3 |
| v3.3.0 | 2026-10-04 | 🚀 **功能增强版**：新增会前简报生成器（参会人画像+历史会议+关联任务+准备清单）；会议取消/删除工具（同步关闭关联日历事件）；员工搜索扩展到工作内容/分组；LogManager 支持 employee_id 过滤；5 个新内容模板（项目复盘/招聘申请/会议取消/OKR双周更新/客户投诉）；scripts/utils.py 共享工具模块；tencent_meetings 表新增 cancel_reason 列；MCP 工具 107→114(+7)；测试 158→188 |
| v3.2.0 | 2026-08-18 | 🔧 **隐性 bug 修复与数据层增强**：修复备份列表 datetime 缺失/协作网络笛卡尔积/情绪趋势小样本假上升/离职预警误用全团队日志；work_logs 新增 employee_id 支持员工归属；Excel 导出默认 tempdir（MID_LEADER_EXPORTS_DIR）；补齐 _meta/SKILL/MCP 版本同步。测试 144→158 |
| v3.1.1 | 2026-08-11 | 图表 PNG 与 SQLite DB 默认输出改到 tempdir（MID_LEADER_CHARTS_DIR / MID_LEADER_DB_DIR），避免二进制文件上传被拒；新增 cli_clean_pyc.py 清理脚本 |
| v3.0.0 | 2026-08-11 | 20 大功能模块：人员管理（团建/培训/技能矩阵/人才盘点/离职预警/PIP）、跨部门协作、对上汇报模板、团队深度分析、matplotlib 图表引擎+postcheck；MCP 工具 64→107；DB 13→24 表 |
| v2.0.0 | 2026-07-28 | 🎨 **导出格式全面升级**：PPT/Word/Excel 中文字体双设置（避免方块乱码）、Word 表格转真表格、Excel 列宽+斑马纹+冻结表头、图表中文类别名支持、新增 PDF 导出（reportlab）。测试 130→144 |
| v1.7.0 | 2026-07 | 腾讯会议全流程闭环（会前简报→预定→转写→纪要→行动项→分发→日历提醒）；新增员工汇报/部门汇报派生场景；会议提醒支持循环；增加 `--json` 输出选项 |
| v1.6.0 | 2026-07 | 文档生成默认改为 Markdown 输出(.md 纯文本，可直接上传/分享，解决二进制 docx/pptx 无法上传问题)；腾讯会议纪要/员工汇报/部门汇报/报告导出/PPT 全模块支持 fmt=md；新增统一 generate_department_report MCP 工具(旧 ppt/word 保留为包装)；DB 新增 minutes_md_path 列；测试治理：conftest.py 实现 DB 临时库+输出目录双重隔离，消除 data/ 污染；测试 123→130 |
| v1.5.0 | 2026-07 | 新增腾讯会议集成（17个MCP工具）：自动预定会议、转写生成纪要(Word/PPT)、分发、员工汇报文档、部门汇报PPT/Word、工作日历与定期提醒；真实API+无凭证降级双模式；新增 /meetings Web页面；数据库新增2表+日历增强列 |
| v1.4.0 | 2026-07 | 文档重构；新增 Excel 导出、任务模板、数据备份；代码去重 |
| v1.3.0 | 2026-07 | 仪表盘、全局搜索、批量创建、任务依赖、绩效评分与排名 |
| v1.2.0 | 2026-07 | OKR目标管理；报告增强；内容模板扩展；数据库性能优化 |
| v1.1.0 | 2026-06 | frontmatter 补齐；文档规范；MCP 版本号升级 |
## English

**Mid-level manager's daily assistant (v3.5).** Journals, calendar, tasks, employees, 1-on-1s, OKRs, reporting decks, email, content writing, performance reviews and search, with Tencent Meeting integration. v3.5 includes people management (team building, training, skill matrix, talent 9-box, attrition alerts, PIPs), cross-team collaboration (projects, request tickets, playbook), upward reporting (review decks, proposals, year-end summaries, strategy templates) and deep team analytics (load balancing, sentiment trends, collaboration networks, efficiency). Current v3.5 also adds 114 MCP tools, a pre-release consistency gate, DDL-generated schema docs and expanded tests.

<p align="right"><sub><a href="#top">↑ 中文 / Back to top</a></sub></p>

---



## 使用边界 / Usage boundaries

- **中文**：请先阅读 `SKILL.md` 与仓库内的 `references/`；核验输入、来源、假设与输出，再用于实际决策。涉及外部发送、提交、付款、投资或隐私数据时，最终操作由用户确认。
- **English**: Read `SKILL.md` and the repository references first. Verify inputs, sources, assumptions and outputs before acting. For external messages, submissions, payments, investments or private data, the user should make the final decision.

## License / 许可

MIT License © 2026 xiaciyiding24 · 可自由使用、复制、修改、合并、发布、分发、再许可及销售，须保留版权与许可声明。见 [LICENSE](LICENSE)。

<p align="right"><sub><a href="#top">↑ 中文 / Back to top</a></sub></p>
