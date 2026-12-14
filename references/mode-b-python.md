# Mode B — Python 完整模式

Python 完整模式提供数据库持久化、Web 仪表盘和 MCP 工具集成。

## 环境要求

- Python 3.9+
- pip 包管理器

## 安装

```bash
cd mid-leader-assistant
pip install -r requirements.txt
python cli.py init
```

依赖包：`flask`, `python-docx`, `python-pptx`, `openpyxl`（PPT/Word/Excel 功能可选）。

## 命令行工具

```bash
python cli.py <command>
```

| 命令 | 功能 |
|------|------|
| `init` | 初始化数据库（创建 24 张表 + 47 个索引） |
| `reset` | 清空所有数据（保留表结构） |
| `seed` | 导入示例数据（4名员工+4个任务） |
| `web` | 启动 Web 可视化仪表盘（默认端口5003） |
| `mcp` | 启动 MCP Server（JSON-RPC 2.0 stdio 协议） |
| `backup` | 备份数据库到 `data/backups/` 目录 |
| `restore <路径>` | 从备份恢复数据库 |
| `export <类型>` | 导出数据为 Excel（employees/tasks/logs/all） |
| `meeting config` | 查看腾讯会议配置状态（v1.5） |
| `meeting init-config` | 生成腾讯会议配置模板（v1.5） |
| `meeting list` | 列出本地会议记录（v1.5） |
| `test` | 运行测试套件（205个测试用例） |
| `consistency` | 发布前一致性校验（版本/工具/测试/表/页面/引用） |

## Web UI 仪表盘

访问 `http://127.0.0.1:5003`，提供 16 个页面路由（11 个独立模板 + 5 个内联页面）：

| 页面 | 路由 | 功能 |
|------|------|------|
| 仪表盘 | `/` | 团队总览、任务统计、日志趋势、提醒 |
| 员工管理 | `/employees` | 员工列表、添加/编辑、文件导入、CSV导出 |
| 员工详情 | `/employee/<id>` | 完整画像、工作量、1对1记录、任务列表 |
| 任务看板 | `/tasks` | 看板视图（待处理/进行中/已完成/逾期） |
| 日历 | `/calendar` | 月视图日历、事件管理 |
| 日志 | `/logs` | 日志搜索、趋势图、分类统计 |
| 报告 | `/reports` | 周报/月报/季度汇报生成、导出 |
| 1对1 | `/one-on-one` | 谈话记录、心情追踪 |
| 内容撰写 | `/content-writer` | 模板浏览器、字段填充、实时预览 |
| 腾讯会议 | `/meetings` | 预定会议、转写/纪要(Markdown/Word/PPT)、分发、工作日历、提醒、凭证配置、文档下载 |
| 会议详情 | `/meetings/<id>/view` | 单场会议纪要、分发记录与文档下载 |
| 团队建设 | `/team-building` | 团建活动、士气/eNPS 调研与趋势 |
| 人才盘点 | `/talent` | 九宫格分布、高潜池、继任计划 |
| 跨部门协作 | `/collaboration` | 协作项目、请求工单、利益相关方 |
| 沟通话术 | `/communication` | 场景话术库检索与渲染 |
| 团队分析 | `/analytics` | 负荷均衡、情绪趋势、协作网络、人效 |

## MCP Server

启动后通过 stdio 协议提供 114 个工具。完整工具列表见 `references/mcp-tools-catalog.md`。

```bash
python cli.py mcp
```

工具分类：
- **基础 CRUD**（11个）：员工/任务/日志/日历的增删改查
- **查询分析**（8个）：搜索、汇总、统计、趋势
- **汇报生成**（4个）：周报/月报/季度/PPT
- **OKR 管理**（5个）：创建/关键结果/进度/汇总
- **1对1**（2个）：记录/列出
- **邮件**（3个）：解析/草拟/日历提取
- **进化引擎**（2个）：模板偏好/统计
- **Dashboard (v1.3)**（3个）：总览/健康度/告警
- **搜索 (v1.3)**（1个）：全局加权搜索
- **任务扩展 (v1.3)**（2个）：批量创建/依赖管理
- **绩效 (v1.3)**（2个）：评分/排名
- **周报摘要 (v1.3)**（1个）：一周活动摘要
- **数据管理 (v1.4)**：导出/备份/恢复/任务模板
- **腾讯会议 (v1.5)**（24个）：会前简报/预定/取消/删除/转写/纪要/分发/员工汇报/部门汇报/工作日历/提醒
- **人员管理 (v3.0)**（18个）：团建/士气/eNPS/培训/技能矩阵/人才九宫格/离职预警/PIP
- **跨部门协作 (v3.0)**（9个）：协作项目/请求工单/沟通话术/利益相关方
- **团队分析 (v3.0)**（4个）：负荷均衡/情绪趋势/协作网络/人效
- **图表与校验 (v3.0)**（2个）：generate_chart / postcheck_report
- **v3.3 增强**（7个）：prepare_meeting_brief / cancel_tencent_meeting / delete_meeting / search_logs / list_logs / update_calendar_event / get_task

## 数据库

SQLite 数据库默认位于 `%TEMP%/mid-leader-assistant/db/leader_assistant.db`（可用 `MID_LEADER_DB_DIR` 覆盖），包含 24 张表：

`employees`, `tasks`, `task_dependencies`, `work_logs`, `calendar_events`, `emails`, `work_reports`, `evolution_log`, `one_on_one`, `okrs`, `key_results`, `tencent_meetings`, `meeting_distributions`, `team_activities`, `team_mood_surveys`, `training_plans`, `skill_matrix`, `talent_reviews`, `succession_plans`, `pip_records`, `collab_projects`, `collab_requests`, `communication_scripts`, `stakeholders`

启用了 WAL 模式、外键约束，47 个性能索引。数据模型详见 `references/data-schemas.md`，腾讯会议集成详见 `references/tencent-meeting.md`。

## API 端点

Web 应用提供约 50 个 REST API 端点，覆盖所有功能的 CRUD 操作。API 返回 JSON 格式，支持 CSV 导出、Word/PPT 文件生成。
