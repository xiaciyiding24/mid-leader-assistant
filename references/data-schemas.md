# 数据模型定义

本文档由 `scripts/gen_schema_docs.py` 从 `scripts/models.py` 的 DDL 自动生成，
覆盖 24 张表；Mode A 使用 JSON 文件存储，Mode B 使用 SQLite。
字段类型以 SQLite DDL 为准，历史 ALTER 追加列已合并进对应表。

## employees 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| name | text | ✅ |  |
| email | text |  |  |
| phone | text |  |  |
| department | text |  |  |
| position | text |  |  |
| work_content | text |  |  |
| group_name | text |  |  |
| status | text |  |  |
| created_at | text |  |  |
| updated_at | text |  |  |

## tasks 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| title | text | ✅ |  |
| description | text |  |  |
| assignee_id | int |  |  |
| assigner | text |  |  |
| priority | text |  |  |
| status | text |  |  |
| deadline | text |  |  |
| completed_at | text |  |  |
| blocked_by | text |  |  |
| created_at | text |  |  |
| updated_at | text |  |  |

## task_dependencies 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| task_id | int | ✅ |  |
| blocked_by_task_id | int | ✅ |  |
| created_at | text |  |  |

## work_logs 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| log_date | text | ✅ |  |
| content | text | ✅ |  |
| category | text |  |  |
| tags | text |  |  |
| created_at | text |  |  |
| employee_id | int |  |  |

## calendar_events 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| title | text | ✅ |  |
| description | text |  |  |
| event_date | text | ✅ |  |
| event_time | text |  |  |
| event_type | text |  |  |
| reminder_days | int |  |  |
| is_done | int |  |  |
| source | text |  |  |
| created_at | text |  |  |
| meeting_id | int |  |  |
| repeat_rule | text |  |  |
| reminder_time | text |  |  |

## emails 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| subject | text |  |  |
| sender | text |  |  |
| recipients | text |  |  |
| content | text |  |  |
| email_type | text |  |  |
| parsed_items | text |  |  |
| linked_task_ids | text |  |  |
| received_at | text |  |  |
| created_at | text |  |  |

## work_reports 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| employee_id | int |  |  |
| report_type | text |  |  |
| report_period | text |  |  |
| content | text |  |  |
| tasks_completed | int |  |  |
| tasks_in_progress | int |  |  |
| work_hours | float |  |  |
| submitted_at | text |  |  |

## evolution_log 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| pattern_type | text |  |  |
| pattern_data | text |  |  |
| confidence | float |  |  |
| usage_count | int |  |  |
| created_at | text |  |  |
| updated_at | text |  |  |

## one_on_one 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| employee_id | int | ✅ |  |
| meeting_date | text | ✅ |  |
| content | text | ✅ |  |
| mood | text |  |  |
| action_items | text |  |  |
| rating | int |  |  |
| created_at | text |  |  |

## okrs 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| title | text | ✅ |  |
| description | text |  |  |
| owner_id | int |  |  |
| quarter | text |  |  |
| year | int |  |  |
| status | text |  |  |
| progress | float |  |  |
| created_at | text |  |  |
| updated_at | text |  |  |

## key_results 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| okr_id | int | ✅ |  |
| title | text | ✅ |  |
| target_value | float |  |  |
| current_value | float |  |  |
| unit | text |  |  |
| status | text |  |  |
| created_at | text |  |  |
| updated_at | text |  |  |

## tencent_meetings 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| topic | text | ✅ |  |
| meeting_type | text |  |  |
| start_time | text |  |  |
| end_time | text |  |  |
| duration_minutes | int |  |  |
| meeting_code | text |  |  |
| meeting_id_remote | text |  |  |
| join_url | text |  |  |
| host_name | text |  |  |
| host_id | int |  |  |
| status | text |  |  |
| attendees | text |  |  |
| recording_url | text |  |  |
| transcript | text |  |  |
| minutes_md | text |  |  |
| minutes_doc_path | text |  |  |
| minutes_ppt_path | text |  |  |
| minutes_md_path | text |  |  |
| source_meeting_id | int |  |  |
| config_mode | text |  |  |
| created_at | text |  |  |
| updated_at | text |  |  |
| cancel_reason | text |  |  |

## meeting_distributions 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| meeting_id | int | ✅ |  |
| recipient_type | text |  |  |
| recipient_ids | text |  |  |
| document_path | text |  |  |
| doc_format | text |  |  |
| notification_draft | text |  |  |
| status | text |  |  |
| sent_at | text |  |  |
| created_at | text |  |  |

## team_activities 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| title | text | ✅ |  |
| activity_type | text |  |  |
| activity_date | text | ✅ |  |
| budget | float |  |  |
| location | text |  |  |
| participant_ids | text |  |  |
| description | text |  |  |
| status | text |  |  |
| feedback_score | float |  |  |
| created_at | text |  |  |
| updated_at | text |  |  |

## team_mood_surveys 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| survey_type | text |  |  |
| survey_date | text | ✅ |  |
| employee_id | int |  |  |
| score | float | ✅ |  |
| dimensions | text |  |  |
| comment | text |  |  |
| is_anonymous | int |  |  |
| created_at | text |  |  |

## training_plans 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| title | text | ✅ |  |
| employee_id | int |  |  |
| course_name | text | ✅ |  |
| instructor | text |  |  |
| start_date | text |  |  |
| end_date | text |  |  |
| status | text |  |  |
| progress | float |  |  |
| certificate | text |  |  |
| cost | float |  |  |
| notes | text |  |  |
| created_at | text |  |  |
| updated_at | text |  |  |

## skill_matrix 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| employee_id | int | ✅ |  |
| skill_name | text | ✅ |  |
| level | int |  |  |
| target_level | int |  |  |
| assessed_at | text |  |  |
| created_at | text |  |  |
| updated_at | text |  |  |

## talent_reviews 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| employee_id | int | ✅ |  |
| review_period | text |  |  |
| performance_score | float |  |  |
| potential_score | float |  |  |
| grid_position | text |  |  |
| category | text |  |  |
| strengths | text |  |  |
| improvement_areas | text |  |  |
| action_plan | text |  |  |
| created_at | text |  |  |
| updated_at | text |  |  |

## succession_plans 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| position_title | text | ✅ |  |
| current_holder_id | int |  |  |
| successor_id | int |  |  |
| readiness | text |  |  |
| gap_analysis | text |  |  |
| development_plan | text |  |  |
| target_date | text |  |  |
| created_at | text |  |  |
| updated_at | text |  |  |

## pip_records 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| employee_id | int | ✅ |  |
| start_date | text | ✅ |  |
| end_date | text |  |  |
| status | text |  |  |
| improvement_goals | text | ✅ |  |
| success_metrics | text |  |  |
| support_measures | text |  |  |
| manager_notes | text |  |  |
| outcome | text |  |  |
| created_at | text |  |  |
| updated_at | text |  |  |

## collab_projects 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| title | text | ✅ |  |
| my_department | text |  |  |
| partner_department | text |  |  |
| my_lead | text |  |  |
| partner_lead | text |  |  |
| status | text |  |  |
| priority | text |  |  |
| start_date | text |  |  |
| target_date | text |  |  |
| sla_days | int |  |  |
| milestones | text |  |  |
| raci | text |  |  |
| blockers | text |  |  |
| description | text |  |  |
| created_at | text |  |  |
| updated_at | text |  |  |

## collab_requests 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| project_id | int |  |  |
| request_type | text |  |  |
| title | text | ✅ |  |
| to_department | text | ✅ |  |
| to_person | text |  |  |
| content | text |  |  |
| priority | text |  |  |
| status | text |  |  |
| sent_at | text |  |  |
| responded_at | text |  |  |
| response | text |  |  |
| due_date | text |  |  |

## communication_scripts 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| title | text | ✅ |  |
| scenario | text | ✅ |  |
| target_audience | text |  |  |
| content | text | ✅ |  |
| tips | text |  |  |
| effectiveness_score | float |  |  |
| usage_count | int |  |  |
| tags | text |  |  |
| created_at | text |  |  |
| updated_at | text |  |  |

## stakeholders 表

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | int | 自动 | 主键 |
| name | text | ✅ |  |
| role | text |  |  |
| department | text |  |  |
| influence_level | text |  |  |
| interest_level | text |  |  |
| quadrant | text |  |  |
| communication_freq | text |  |  |
| last_contact | text |  |  |
| notes | text |  |  |
| created_at | text |  |  |
| updated_at | text |  |  |
