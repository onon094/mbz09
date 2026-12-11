# 数据库契约发布入口

## 当前确认基线

| 项目 | 当前值 |
| --- | --- |
| 状态 | v0.5 十张核心 SQL 表已确认，可基于集中 ORM 开发 Repository |
| 正式定义 | [数据库设计_v0.5.md](数据库设计_v0.5.md) |
| 使用边界 | [数据表调用说明_v0.5.md](数据表调用说明_v0.5.md) |
| 确认来源 | 组长于 2026-12-11 本轮公共设施任务明确要求按上述最新版实现十表；同日确认 JSON 继续 snake_case |
| 模型位置与维护者 | shared/infrastructure/db/models/；组长维护全部 ORM |
| 迁移 | migrations/versions/0001_v05_core_v0_5_ten_core_tables.py；组长维护 |
| 数据库 | 本地 SQLite，后期 MySQL 8；UTC 时间存储、应用使用有时区 datetime |
| Git 发布状态 | 工作区实现，尚未 commit；组长审核并发布公共基线后通知各成员同步 |

本页是发布入口，不复制第二份字段字典。字段、默认值、约束和索引必须逐项服从上述两份 v0.5 文档。
历史 database-design.md 的 PostgreSQL/FAQ/其他表规划已被此基线替代。外部课程 URL、认证、参数和部分业务范围仍待核实，不因此阻塞已确认十表，但不能自行补充外部契约。

## 表与消费范围

| 表 | 集中类 | 主要消费模块 |
| --- | --- | --- |
| practice_session | PracticeSession | practice；analytics/admin 按已确认读模型访问 |
| practice_question | PracticeQuestion | practice（内部出题生产者由端口交互） |
| practice_answer | PracticeAnswer | practice（内部批改生产者由端口交互） |
| crm_lead | CrmLead | sales，后台按权限访问 |
| knowledge_document | KnowledgeDocument | teaching，后台按权限访问 |
| sys_user | SysUser | admin，其他模块引用本地用户 ID |
| sys_role | SysRole | admin |
| sys_user_role | SysUserRole | admin |
| sys_role_permission | SysRolePermission | admin |
| conversation_message | ConversationMessage | 公共 ConversationStore，sales/teaching 消费 |

Shared 只是集中定义表，不授予跨领域任意读写权。成员在自己的 infrastructure 实现 Repository/Mapper，通过既有端口协调跨领域行为；Domain 不导入 ORM。

禁止新增 course、course_category、video、faq、crm_follow_up、knowledge_chunk 等表。课程来自外部 API；FAQ 为 faq.md 内容源；切片和向量进入 Milvus；线索跟进合并进 crm_lead.follow_up_history。具体 JSON 结构及更新约束看 v0.5，不自加字段。

## 初始化与升级

新库或已有版本化库运行：

~~~bash
python -m shared.infrastructure.db.init_db
~~~

初始化显式注册十张模型并执行 Alembic upgrade head。自动创建 SQLite 父目录；不插入用户、课程或业务样例。已有未版本化表会被拒绝，不自动 stamp、不删除旧 FAQ/跟进表。组长先备份、核对旧结构/数据，再制定专项迁移。

create_all() 只允许隔离的新测试/开发库，不用于升级已有结构。每人本地文件独立，不上传或合并 SQLite/Milvus 数据文件。正式迁移由组长生成审核，不能让成员各自创建 migration head。

## 后续变更

成员在群聊或 PR 描述说明差异、原因、消费者影响、数据兼容和回滚风险；不要求建立独立申请文件。由组长确认新版本、修改集中 ORM 和迁移。缺少定义的部分暂停，其他独立逻辑和 Mock 测试继续。
