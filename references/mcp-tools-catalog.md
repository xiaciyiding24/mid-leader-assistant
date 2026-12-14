# MCP 工具完整参考

Mode B (Python 完整模式) 通过 MCP Server 提供 114 个工具。协议：JSON-RPC 2.0 over stdio。

## 基础 CRUD（11个）

### add_employee
添加员工
```json
{"name": "张三", "email": "zhangsan@company.com", "phone": "13800001111", "department": "技术部", "position": "高级工程师", "work_content": "后端开发", "group_name": "技术组"}
```

### list_employees
列出所有员工，可选按分组筛选
```json
{"group_name": "技术组"}
```

### search_employee
按关键词搜索员工（匹配姓名/部门/岗位）
```json
{"keyword": "张三"}
```

### import_employees_text
从文本导入员工信息
```json
{"text": "姓名:张三\n部门:技术部\n岗位:高级工程师"}
```

### create_task
创建任务
```json
{"title": "完成Q3方案", "description": "撰写技术方案", "assignee_id": 1, "priority": "high", "deadline": "2026-07-15"}
```

### list_tasks
列出任务，可选按状态/负责人筛选
```json
{"status": "in_progress", "assignee_id": 1}
```

### update_task_status
更新任务状态
```json
{"task_id": 1, "status": "completed"}
```

### update_task
更新任务（标题/描述/截止日/优先级/状态/负责人）
```json
{"task_id": 1, "priority": "urgent", "deadline": "2026-07-10"}
```

### delete_task
删除任务
```json
{"task_id": 1}
```

### add_log
记录工作日志
```json
{"content": "完成Q3技术方案初稿", "log_date": "2026-07-09", "category": "项目"}
```

### get_logs
获取工作日志，按日期范围和数量筛选
```json
{"start_date": "2026-07-01", "end_date": "2026-07-09", "limit": 50}
```

---

## 日历与提醒（3个）

### add_calendar_event
添加日历事件
```json
{"title": "Q3规划评审会", "event_date": "2026-07-10", "event_type": "会议", "description": "评审技术方案", "reminder_days": 1}
```

### get_reminders
获取近期提醒（默认3天内未完成事件）
```json
{"days": 3}
```

### calendar_from_email
从邮件正文提取时间节点并自动创建日历事件
```json
{"subject": "Q3规划会议通知", "content": "定于7月15日下午2点召开Q3规划会议..."}
```

---

## 汇报生成（4个）

### generate_report
生成汇报材料（周报/月报/季度汇报）
```json
{"report_type": "weekly"}
```
- weekly: 周报（本周数据 + 趋势对比 + 亮点成员 + 下周计划）
- monthly: 月报（月度统计 + 峰值日 + TOP3 + 分类分布 + 风险项）
- quarterly: 季度汇报（季度之星 + 周趋势 + 分类分布 + 关键成果）

### generate_ppt
生成 PPT 演示文稿
```json
{"title": "Q3技术方案汇报", "report_type": "weekly", "template": "business"}
```
支持模板：business, modern, minimal, tech

### generate_team_overview_ppt
一键生成团队工作概览 PPT
```json
{"title": "技术部7月工作概览", "template": "modern", "author": "张经理"}
```

### launch_web_ui
启动 Web 可视化仪表盘
```json
{"port": 5003}
```

---

## OKR 管理（5个）

### create_okr
创建 OKR 目标
```json
{"title": "提升系统稳定性", "description": "将可用性提升至99.9%", "owner_id": 1, "quarter": "Q3", "year": 2026}
```

### add_key_result
为 OKR 添加关键结果
```json
{"okr_id": 1, "title": "P99延迟降至200ms以下", "target_value": 200, "current_value": 250, "unit": "ms"}
```

### list_okrs
列出 OKR，按季度/年份/负责人筛选
```json
{"quarter": "Q3", "year": 2026, "owner_id": 1}
```

### update_okr_progress
手动更新 OKR 进度（通常自动计算）
```json
{"okr_id": 1, "progress": 65}
```

### get_okr_summary
获取季度 OKR 汇总
```json
{"quarter": "Q3", "year": 2026}
```

---

## 1对1 谈话（2个）

### add_one_on_one
记录 1对1 谈话
```json
{"employee_id": 1, "content": "讨论了Q3目标和职业发展", "meeting_date": "2026-07-09", "mood": "good", "rating": 4, "action_items": ["整理技术分享PPT", "安排架构师认证培训"]}
```

### list_one_on_one
列出 1对1 谈话记录
```json
{"employee_id": 1, "limit": 20}
```

---

## 邮件处理（2个）

### parse_email
解析邮件内容，提取行动项和时间节点
```json
{"subject": "Q3规划", "sender": "boss@company.com", "content": "请在7月15日前完成Q3技术方案..."}
```
返回：deadlines（截止日期列表）、action_items（行动项列表）、urgency（紧急程度）、keywords（关键词）

- `calendar_from_email`：从邮件正文提取时间节点并创建日历事件，参数与示例见上方「日历」节。

---

## 团队与汇总（2个）

### get_team_summary
获取团队工作汇总
```json
{"days": 7}
```
返回每位成员的任务统计（总数/完成/逾期/完成率）

### get_employee_profile
获取员工完整画像
```json
{"employee_id": 1, "days": 30}
```
返回：基本信息 + 任务统计 + 1对1记录 + 日志趋势 + 工作量

---

## 进化引擎（4个）

### set_evolution_template
设置用户偏好的 PPT 模板
```json
{"template": "business"}
```

### get_log_trends
日志趋势统计（按日期/分类聚合，可选天数窗口）

### list_content_templates
列出可用的内容撰写模板
```json
{"category": "邮件回复"}
```

### render_content_template
用给定值渲染内容模板
```json
{"template_id": "email_reply_formal", "values": {"recipient": "boss@company.com", "topic": "Q3规划"}}
```

---

## Dashboard v1.3（3个）

### get_dashboard_overview
团队仪表盘总览
```json
{}
```
返回：team_size, active_tasks, completion_rate, upcoming_events, recent_logs

### get_team_health
团队健康度指标
```json
{}
```
返回：avg_completion_days, overdue_count, overdue_rate, avg_1on1_per_person_30d

### get_alerts
告警信息
```json
{}
```
返回：逾期任务列表、3天内截止任务、无近期1对1的员工

---

## 全局搜索 v1.3（1个）

### global_search
全局加权搜索：跨任务、日志、员工、会议、邮件
```json
{"query": "Q3技术方案"}
```
返回按相关性评分排序的结果列表，每个结果含 source, title, summary, score

---

## 任务扩展 v1.3（3个）

### batch_create_tasks
批量创建任务
```json
{"tasks": [{"title": "任务A", "assignee_id": 1, "priority": "high"}, {"title": "任务B", "assignee_id": 2}]}
```

### add_task_dependency
添加任务依赖关系（被另一个任务阻塞）
```json
{"task_id": 2, "blocked_by_task_id": 1}
```

### get_blocked_tasks
获取所有被阻塞的任务列表
```json
{}
```

---

## 绩效 v1.3（2个）

### get_performance_score
获取员工绩效评分
```json
{"employee_id": 1, "days": 90}
```
评分算法：完成率×50% + 及时率×30% + (100%-逾期率)×20%，评级 A-E

### get_team_ranking
获取团队绩效排名
```json
{"days": 90}
```

---

## 周报摘要 v1.3（1个）

### get_weekly_digest
生成一周活动摘要
```json
{"week_offset": 0}
```
返回：period, summary, top_performers, log_highlights, generated_at

---

## 腾讯会议集成 v1.5（18个）

> 详见 `references/tencent-meeting.md`。双模式：配置凭证走真实 API，否则降级为记录模式。

### configure_tencent_meeting
配置腾讯会议应用凭证（写入 data/tencent_config.json）
```json
{"secret_id": "...", "secret_key": "...", "admin_userid": "admin001", "app_id": "...", "sdk_id": "..."}
```

### get_tencent_meeting_config
查看配置状态（api/manual 模式，secret_key 脱敏）
```json
{}
```

### book_tencent_meeting
通用预定会议
```json
{"topic": "Q3评审", "meeting_type": "work_assignment", "start_time": "2026-08-01 10:00", "duration": 60, "attendee_ids": [1, 2], "agenda": "...", "host_name": "张经理"}
```

### book_work_assignment_meeting
一键预定工作布置会议（中层领导向员工布置工作）
```json
{"topic": "Q3工作布置", "start_time": "2026-08-01 10:00", "attendee_ids": [1, 2, 3], "host_name": "张经理"}
```

### book_employee_report_meeting
预定员工向部门总汇报的会议
```json
{"employee_id": 2, "start_time": "2026-08-02 14:00", "duration": 30, "host_name": "部门总"}
```

### list_tencent_meetings
列出会议记录
```json
{"meeting_type": "work_assignment", "status": "ended"}
```

### get_meeting_detail
会议详情（含纪要、分发记录）
```json
{"meeting_id": 1}
```

### update_meeting_status
更新会议状态
```json
{"meeting_id": 1, "status": "ended"}
```

### import_meeting_transcript
导入会议转写文本（记录模式或手动粘贴）
```json
{"meeting_id": 1, "transcript": "张三：负责在7月25日前完成方案\n李四：推进登录优化"}
```

### fetch_meeting_transcript
从腾讯会议 API 拉取转写并入库（仅 api 模式）
```json
{"meeting_id": 1}
```

### generate_meeting_minutes
根据转写生成会议纪要(Markdown/Word/PPT，默认 md 纯文本便于上传分享)，可选自动建任务与日历
```json
{"meeting_id": 1, "fmt": "md", "auto_create_tasks": true, "template": "business"}
```
fmt: md(默认,纯文本可直接上传) / word(.docx) / ppt(.pptx)。返回：meeting_id, minutes_md, file, format, tasks_created, events_created

### distribute_meeting_minutes
分发纪要给全员/指定人员/分组（生成文档+记录分发+草拟通知，不实际发送）
```json
{"meeting_id": 1, "recipient_type": "all", "doc_format": "md"}
```
recipient_type: all / specific(配 recipient_ids) / group(配 group_name)；doc_format: md(默认) / word / ppt

### generate_employee_report_doc
员工汇报会议结束后生成汇报(Markdown/Word/PPT，默认 md，按部门总要求)
```json
{"meeting_id": 2, "fmt": "md", "template": "business"}
```

### generate_department_report
基于公司腾讯会议要求生成部门汇报(Markdown/Word/PPT，默认 md 纯文本便于上传分享)
```json
{"company_meeting_id": 1, "fmt": "md", "title": "技术部Q3部门汇报", "template": "modern"}
```
fmt: md(默认) / word / ppt

### generate_department_report_ppt
（向后兼容，等价 generate_department_report fmt=ppt）
```json
{"company_meeting_id": 1, "title": "技术部Q3部门汇报", "template": "modern"}
```

### generate_department_report_word
（向后兼容，等价 generate_department_report fmt=word）
```json
{"company_meeting_id": 1, "title": "技术部Q3工作汇报"}
```

### generate_work_calendar_from_meeting
从会议纪要/转写抽取行动项与时间节点，批量生成工作日历事件
```json
{"meeting_id": 1}
```

### get_meeting_reminders
获取近期会议相关提醒（含循环规则）
```json
{"days": 3}
```

---

## v3.0 / v3.3 新增工具（自动补齐，共 54 个）

| 工具 | 说明 |
|------|------|
| `export_employees` | 导出员工列表为Excel |
| `export_tasks` | 导出任务列表为Excel |
| `export_logs` | 导出工作日志为Excel |
| `export_all` | 导出所有数据到一个Excel文件（多sheet） |
| `backup_db` | 备份数据库 |
| `restore_db` | 从备份恢复数据库 |
| `list_backups` | 列出所有备份文件 |
| `list_task_templates` | 列出所有任务模板 |
| `apply_task_template` | 根据模板批量创建任务 |
| `read_meeting_minutes` | 以纯文本读取会议纪要内容（无需下载文件，直接返回Markdown文本） |
| `get_meeting_full_content` | 获取会议全部文本内容（转写+纪要），纯文本返回 |
| `read_document_text` | 读取任意已生成文档的文本内容（Word/PPT的Markdown源，无需下载二进制文件） |
| `create_team_activity` | 创建团建活动（主题/预算/参与人） |
| `list_team_activities` | 列出团建活动 |
| `add_mood_survey` | 记录团队士气/满意度调研（打分1-5） |
| `get_mood_trend` | 获取团队士气趋势 |
| `add_engagement_survey` | 记录季度敬业度调研（eNPS 0-10分） |
| `get_team_building_summary` | 获取团队建设综合汇总 |
| `create_training` | 创建培训计划 |
| `list_trainings` | 列出培训计划 |
| `set_skill` | 设置/更新员工技能评级（1-5级） |
| `get_skill_gaps` | 分析技能差距（当前<目标） |
| `create_talent_review` | 创建人才盘点记录（绩效×潜力九宫格） |
| `get_nine_box` | 获取九宫格人才分布 |
| `get_high_potential_pool` | 获取高潜人才池 |
| `assess_turnover_risk` | 评估员工离职风险（多维度信号） |
| `assess_team_turnover` | 评估整个团队的离职风险 |
| `create_pip` | 创建绩效改进计划(PIP) |
| `add_pip_checkin` | 添加PIP check-in记录 |
| `complete_pip` | 结束PIP（achieved/not_achieved/extended） |
| `create_collab_project` | 创建跨部门协作项目 |
| `list_collab_projects` | 列出跨部门协作项目 |
| `create_collab_request` | 创建跨部门协作请求（资源协调/进度催办/信息共享等） |
| `respond_collab_request` | 响应跨部门协作请求 |
| `list_communication_scripts` | 列出沟通话术模板（按场景/对象） |
| `render_communication_script` | 渲染沟通话术模板（填充占位符） |
| `search_communication_scripts` | 搜索沟通话术 |
| `add_stakeholder` | 添加利益相关方（权力×利益四象限） |
| `get_stakeholder_map` | 获取利益相关方四象限地图 |
| `analyze_workload_balance` | 分析团队工作负荷均衡度（超载/空闲识别+再平衡建议） |
| `analyze_mood_trend` | 分析员工情绪趋势（基于1对1数据） |
| `analyze_collaboration_network` | 分析协作网络（信息孤岛/核心枢纽识别） |
| `analyze_efficiency` | 分析团队人效（排名+效率分） |
| `extract_highlights` | 从数据自动提炼业绩亮点（带数字支撑） |
| `extract_risks` | 从数据自动提炼风险预警 |
| `generate_chart` | 生成图表PNG（bar/line/pie/radar/heatmap/combo，支持中文字体） |
| `postcheck_report` | 对报告文件运行后置校验（字体/表格/占位符/图表字体） |
| `cancel_tencent_meeting` | 取消腾讯会议（同步本地状态为cancelled，可选记录原因；api模式会远程取消并关闭关联日历事件） |
| `delete_meeting` | 删除会议本地记录（不调远程API；适合清理重复预定/测试占位） |
| `prepare_meeting_brief` | 会前简报生成：参会人画像 + 历史会议 + 关联任务 + 准备清单 |
| `search_logs` | 按关键词全文搜索工作日志 |
| `list_logs` | 列出工作日志（支持按日期/分类/员工ID过滤） |
| `update_calendar_event` | 更新日历事件（标题/描述/日期/类型/提醒天数） |
| `get_task` | 获取单个任务的完整详情 |
