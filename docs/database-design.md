> 历史文档说明：本页是历史 PostgreSQL/pgvector 设计，已被 v0.5 十表方案替代，不得据此创建表。当前定义见 [数据库发布入口](database-contract.md)、[v0.5 数据字典](数据库设计_v0.5.md)。

# 数据库设计

## 1. 总体原则

- **一个数据库，按上下文划分 schema**：`auth`、`teaching`、`practice`、`exam`、`analytics`、`admin`。
  上下文只能读写自己的 schema；跨 schema 只读通过视图（`analytics` 专用）。
- 主键统一 `uuid`（`gen_random_uuid()`），对外暴露不含业务含义。
- 时间字段统一 `timestamptz`，库内 UTC，展示层转本地时区。
- 逻辑删除用 `deleted_at timestamptz NULL`，查询默认过滤。
- 每表必备：`id`、`created_at`、`updated_at`；多租户表加 `tenant_id`。
- 迁移只加不删：先加列（可空）→ 回填 → 双写 → 停用旧列 → 删除。三步跨版本完成。

## 2. 核心实体关系

```
users 1─n conversations 1─n messages
users 1─n enrollments n─1 classes
classes 1─n papers 1─n paper_items n─1 questions
questions n─1 knowledge_points
users 1─n practice_sessions 1─n answers n─1 questions
papers 1─n submissions 1─n grade_results
users 1─n mastery_snapshots n─1 knowledge_points
```

## 3. 表设计（核心部分）

### auth.users
| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | uuid PK | |
| tenant_id | uuid | 多租户隔离 |
| username | varchar(64) | 唯一（租户内） |
| email | varchar(128) | 可空，唯一 |
| password_hash | varchar(255) | argon2 |
| role | varchar(32) | `admin` / `teacher` / `student` / `sales` |
| status | varchar(16) | `active` / `disabled` |
| last_login_at | timestamptz | |

索引：`unique (tenant_id, username)`、`index (tenant_id, role)`

### teaching.knowledge_points
| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | uuid PK | |
| subject / chapter / name | varchar | 学科/章节/名称 |
| parent_id | uuid FK self | 支持三级树 |
| difficulty | smallint | 1–5 |

索引：`index (subject, chapter)`、`unique (parent_id, name)`

### exam.questions
| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | uuid PK | |
| type | varchar(16) | `single` / `multiple` / `blank` / `subjective` |
| stem | text | 题干 |
| options | jsonb | 选项数组 |
| answer | jsonb | 标准答案 |
| rubric | jsonb | 主观题评分要点 `[{point, score}]` |
| difficulty | smallint | 1–5 |
| status | varchar(16) | `draft` / `reviewed` / `published` |
| source | varchar(16) | `manual` / `ai` |

索引：`index (type, difficulty, status)`；`gin (options)` 可选。
知识点关联用 `exam.question_knowledge_points(question_id, knowledge_point_id, weight)`。

### exam.papers / paper_items
`papers`：`id`、`title`、`blueprint jsonb`、`total_score`、`status`、`created_by`。
`paper_items`：`paper_id`、`question_id`、`seq`、`score`、`section`。
索引：`unique (paper_id, seq)`

### practice.practice_sessions / answers
`practice_sessions`：`id`、`student_id`、`mode`（`adaptive`/`mistake`）、`started_at`、`finished_at`。
`answers`：`session_id`、`question_id`、`response jsonb`、`is_correct bool`、`duration_ms`、`submitted_at`。
索引：`index (student_id, started_at desc)`

### exam.submissions / grade_results
`submissions`：`id`、`paper_id`、`student_id`、`answers jsonb`、`status`（`submitted`/`grading`/`reviewing`/`finalized`）。
`grade_results`：`submission_id`、`question_id`、`score numeric(5,2)`、`confidence numeric(3,2)`、`comment text`、`graded_by`（`ai`/`human`）。
索引：`unique (submission_id, question_id)`、`index (submission_id, confidence)`

约束：`confidence < 0.75` 的记录必须有对应 `review_tasks` 行（应用层校验 + 定时对账）。

### analytics.mastery_snapshots
| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | uuid PK | |
| student_id / knowledge_point_id | uuid | |
| mastery | numeric(4,3) | 0–1，掌握度 |
| sample_size | int | 参与计算的题数 |
| period | date | 快照日期（按天/周汇总） |

索引：`unique (student_id, knowledge_point_id, period)`

### admin.audit_logs
`id`、`actor_id`、`action`、`target_type`、`target_id`、`before jsonb`、`after jsonb`、`ip`、`created_at`。
索引：`index (actor_id, created_at desc)`、`index (target_type, target_id)`

## 4. 向量检索（阶段四）

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE teaching.knowledge_embeddings (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    knowledge_point_id uuid NOT NULL REFERENCES teaching.knowledge_points(id),
    content text NOT NULL,
    embedding vector(1536) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ON teaching.knowledge_embeddings
    USING hnsw (embedding vector_cosine_ops);
```

## 5. 性能与运维

- 列表查询必须带 `tenant_id` + 时间范围，避免全表扫描。
- 大表（`messages`、`answers`、`audit_logs`）按月分区，`PARTITION BY RANGE (created_at)`。
- 慢查询阈值 200ms，由 `pg_stat_statements` 采集。
- 备份：每日全量 + WAL 归档（PITR），保留 7 天。
- 所有迁移脚本需可回滚，`downgrade()` 不得为空（数据删除类除外，需注释说明）。
