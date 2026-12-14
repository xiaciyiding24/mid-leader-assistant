# Mode A — 零依赖模式（v3.5 边界澄清版）

让本 skill 在任何 AI Agent 中直接使用，无需安装任何软件。本文件是 AI Agent 在 Mode A 下的执行手册。

> **能力边界（v3.5 澄清）**：Mode A 仅覆盖约 11 类基础能力——工作日志、日历、任务、员工档案、
> 1对1、OKR、汇报材料、邮件解析、内容撰写、基础数据分析、会议记录。
> 以下 9 类**不支持 Mode A，必须切到 Mode B**（Python + CLI/MCP）：
> 团建/培训/技能矩阵、人才盘点九宫格、离职预警与 PIP、协作项目与请求工单、沟通话术库、
> 利益相关方四象限、团队深度分析（负荷/情绪/协作网络/人效）、`generate_chart` 图表生成、
> `postcheck_report` 报告校验，以及会前简报 `prepare_meeting_brief` 与 eNPS 敬业度调研。
> 收到这些需求时，不要在本手册里硬套纯文本流程，先提示切换到 Mode B。

## 适用场景

- 临时使用：快速记录日志或生成周报
- 无 Python 环境：受限企业电脑
- 纯文本偏好：不需要 Web UI 或数据库

## 一、环境初始化

在 Agent 的工作目录下创建如下结构：

```
leader-data/
  logs/              # 工作日志（每天一个 .md 文件）
  calendar/          # events.json
  tasks/             # tasks.json
  employees/         # employees.json
  reports/           # 生成的报告（.md）
  presentations/     # PPT 大纲（.md）
  one_on_one/        # records.json
  okrs/              # okrs.json
  meetings/          # meetings.json（腾讯会议记录，v1.5）
  preferences.json   # 用户偏好
  backups/           # 备份文件
```

## 二、操作指令（按功能模块）

### 工作日志

**创建/追加日志**
1. 生成文件名：`leader-data/logs/{date}.md`，date 格式 YYYY-MM-DD
2. 如果文件不存在，创建并写入标题 `# {date} 工作日志`
3. 追加内容到文件末尾，格式：
```markdown
## 今日完成
- {内容1}
- {内容2}

## 明日计划
- {内容1}

## 遇到的问题
- {内容1}
```
4. 每次追加时保留已有内容，在对应章节下新增条目

**查看日志**
1. 读取指定日期范围的所有 .md 文件
2. 支持关键词 grep 搜索
3. 输出时按日期倒序排列

### 日历管理

**添加事件** → 读取 `leader-data/calendar/events.json`，新事件追加到 events 数组末尾
**查看当日** → 过滤 event_date == 今天的事件，按 event_time 排序
**提醒检查** → 过滤 event_date 在未来 N 天内且 is_done == false 的事件
**标记完成** → 找到对应 id 的事件，设置 is_done = true

### 任务管理

**创建任务** → 读取 `leader-data/tasks/tasks.json`，追加到 tasks 数组，id 自增
**更新状态** → 找到对应 id 的任务，修改 status 字段
**看板视图** → 分别统计 pending / in_progress / completed / overdue 四个状态
**批量创建** → 接收任务列表数组，逐个追加，id 连续自增
**逾期自动标记** → 遍历 tasks，deadline 已过且 status 未完成的标记为 overdue

### 员工管理

**添加/编辑/搜索** → 读取 `leader-data/employees/employees.json`，操作 employees 数组
**员工画像** → 从 tasks.json 统计该员工的任务分布，从 one_on_one/records.json 统计谈话记录
**批量导入** → 接收列表，逐个追加

### 1对1 谈话

**记录谈话** → 读取 `leader-data/one_on_one/records.json`，追加记录
**查看记录** → 按 employee_id 过滤并按 meeting_date 排序
**统计总结** → 统计总次数、平均评分、心情分布

### OKR 管理

**创建/更新** → 读取 `leader-data/okrs/okrs.json`，操作 okrs 和 key_results 嵌套数组
**进度计算** → progress = key_results 的 current/target 加权平均值
**季度汇总** → 按 year+quarter 过滤，统计 on_track/at_risk/behind/completed 分布

### 汇报生成

**周报** → 汇总本周范围内的 logs + tasks 数据，按 `references/templates-all.md` 的周报模板输出
**月报** → 同上，时间范围为当月
**季度汇报** → 同上，时间范围为当季

### 邮件处理

**解析** → 在邮件文本中查找日期格式（YYYY-MM-DD / X月X日 / X月X号）和行动项动词（请/需/务必/麻烦）
**回复** → 从 `references/templates-all.md` 中选择邮件回复模板，填充字段

### 内容撰写

**模板选择** → 参考 `references/templates-all.md` 中的模板 ID
**占位符替换** → 将 `{key}` 替换为用户提供的值，未填充的标记为 `[TODO: key]`

### 数据分析

**仪表盘** → 汇总各 JSON 文件的统计数据：团队规模、任务统计、完成率、近期事件
**全局搜索** → grep 所有 leader-data/ 下的 JSON 和 MD 文件，按匹配次数排序
**排名** → 从 tasks.json 计算每个人的完成率，排序输出

### 腾讯会议 (v1.5)

> Mode A 下以 `leader-data/meetings/meetings.json` 存储会议记录；真实 API 调用需 Mode B。详见 `references/tencent-meeting.md`。

**预定会议** -> 读取 `leader-data/meetings/meetings.json`，追加会议记录（含 meeting_type/start_time/attendees/meeting_code/status/config_mode=manual）。同步在 `calendar/events.json` 建一条关联事件。
**导入转写** -> 找到对应 id 的会议，写入 transcript 字段。
**生成纪要** -> 据 transcript 结构化生成纪要 Markdown（背景/讨论要点/决议/行动项表/时间节点），可由 AI Agent 进一步润色；按需导出 Word/PPT 大纲到 `presentations/`。抽取行动项追加到 `tasks/tasks.json`，时间节点追加到 `calendar/events.json`。
**分发** -> 在会议记录中追加 distributions：recipient_type(all/specific/group)、recipient_ids、document_path、notification_draft。由 Agent/用户送达。
**员工汇报/部门汇报** -> 据 employee_report / company 类型会议的转写/纪要生成汇报文档大纲；部门汇报派生记录以 source_meeting_id 关联公司会议。
**工作日历与提醒** -> 从纪要抽取行动项/截止日建日历事件（含 repeat_rule）；按 event_date + reminder_days 过滤即将到期项作为提醒。

## 三、注意事项

- 所有 JSON 文件使用 UTF-8 编码，写入时确保 `ensure_ascii=False`
- 日期格式统一为 `YYYY-MM-DD`
- ID 自增，从已有最大 ID+1 开始
- 定期备份 `leader-data/` 目录（复制到 backups/ 子目录）
- 关键字段缺失时主动询问用户，不静默跳过
