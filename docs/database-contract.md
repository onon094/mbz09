# 数据库当前契约

本轮组长授权发布v0.6，来源：[数据库设计_v0.6.md](数据库设计_v0.6.md)。原v0.5保留为历史，不改写初始迁移。

当前11表98列；新增conversation_message.answer_type可空字段与operation_log审计表（不再重复建立audit_log）。执行`python -m shared.infrastructure.db.init_db`升级到0002。原数据保留，老消息answer_type=NULL；无版本旧库仍拒绝自动覆盖。

草稿复用practice_answer.pending，不新增表；字段语义仍结合in_progress会话判断。后台跟进经组长批准的api.lead_writer适配器，权限、CAS更新及审计同事务。其他业务规则仍由各自领域负责。
