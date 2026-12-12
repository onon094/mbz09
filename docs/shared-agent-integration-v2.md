> 历史协调说明：现已按组长新授权实施公共代码，当前状态与Agent接入见[公共协同实现报告](公共协同实现报告.md)。本文“未实现/待拍板”为之前文档阶段快照。

# 第二轮协同接入说明（给各业务开发 Agent）

版本：R2 / 2026-12-12；数据库仍为 v0.5，**不是 v0.6 发布**。

本页是首轮开发之后的共同开工入口。先读根 [AGENTS](../AGENTS.md)，再读本页、[当前Shared用法](shared-infrastructure-guide.md) 与本人契约。完整冲突依据和逐项方案见 [协调记录](adr/20261212-shared-round1-reconciliation.md)，本轮改动/检查见 [修改报告](shared-round1-review-report.md)。

## 1. 第一件事：确认你实际拿到哪份代码

~~~bash
git status --short
git branch --show-current
git log -1 --oneline
~~~

本次检查到的公共代码基线为 feature/shared-infrastructure @ a5781e3。当前这轮是文档更新，尚未commit；组长发布后以组长实际通知的新提交为准，不要求成员回退到a5781e3。不得在本地改文档中的提交号来声称代码已同步。当前可见master而未见main/develop，后两者是规约中的目标名称；实际集成目标由组长指定，不自动创建/改名/切换分支。

组员在其他分支完成首轮，不代表公共分支已合入；当前Shared分支仍只有空业务Router。开工先查真实文件与导出，不能照需求清单 import 尚不存在的 PracticeService 工厂。组长只负责本轮已授权文档；代码集成与迁移仍有待办。

状态用词：**现行可用**＝实际存在；**待实现**＝已有方案但没有代码；**待确认**＝尚未冻结范围/签名/权限。模块自测通过不写成全局联调通过。

## 2. 所有Agent共同保持的现行规则

| 项 | 现行约定 |
| --- | --- |
| 分工 | practice=组三个练习领域；sales、teaching各自；analytics/admin由组员4；公共/前端/部署归组长 |
| 文件权限 | 成员只写本人Context/Router/Schema/Repository/Service/私有资源和测试；Shared/ORM/迁移/公共API/根配置不可擅改 |
| ORM | shared.infrastructure.db.models；十表89列，唯一Base；Domain不导入ORM |
| 模块Router | 已预注册，成员维护自己的现有router；公共层只加一次/api/v1，不重复注册 |
| 依赖 | Python3.10；当前锁定依赖；MySQL用asyncmy；向量为可选组；不恢复FakeLLM/LangGraph或本地torch模型 |
| HTTP | 成功直接业务对象，分页items/page/page_size/total；失败字符串code/message/details/request_id；保留HTTP状态 |
| 命名 | Python/SQL/JSON均snake_case，外部平台命名只在Adapter边界转换 |
| 身份 | 本地Bearer验签；用户sub为本地sys_user.user_id且active；访客为后端签名UUID |
| 会话 | 普通用户只查自己source内的会话；序号由Store分配；不扩大为全局查询 |
| LLM | invoke_llm/ainvoke_llm返回str；astream_llm为异步文本增量；SSE/Prompt/业务Schema由领域负责 |
| 公共需求 | 群聊或PR写最小需求/影响/测试；不新增每任务申请文件制度 |
| Git | 同一工作区单写入Agent；未经当前开发者授权不提交/推送/合并/切分支/stash/rebase |

本轮 docs/协同申请/ 五份文件是用户提供的首轮收集材料，保留为证据，不要求后续每人继续创建。发现冲突先处理受影响项，其他独立工作可以继续。

## 3. 当前可直接接入的Shared签名

~~~python
from shared.infrastructure.db.models import CrmLead, PracticeAnswer, ConversationMessage
from shared.infrastructure.db import Base, SessionLocal, transaction
from shared.infrastructure.conversation import ConversationIdentity, ConversationStore
from shared.infrastructure.llm import invoke_llm, ainvoke_llm, astream_llm
from shared.infrastructure.web.dependencies import (
    get_db, get_llm, get_current_identity, get_current_user,
    get_conversation_store, get_course_http_client, get_vectorstore,
    cache_dependency, memory_dependency,
)
~~~

Context从Shared取依赖，不导入api。Application通过本人Port/注入函数编排，Infrastructure做公共组件适配；不要把Shared的SDK/ORM类型引入Domain。

~~~python
# 完整现行Store签名（无answer_type）
# ConversationStore(session_factory)
async def append_message(self, *, identity, source, role, message,
                         conversation_id=None, course_id=None, source_refs=None): ...
async def list_messages(self, *, identity, source, conversation_id,
                        limit=50, after_sequence=0): ...
async def list_conversations(self, *, identity, source, page=1, page_size=20): ...
~~~

append返回ConversationMessage；list_messages按sequence_no升序，下一页after_sequence为上一页末条序号；list_conversations返回conversation_id/last_message_time/message_count字典列表，没有total。不要把SQL查询签名误当HTTP请求体，identity必须来自可信认证。

~~~python
from shared.infrastructure.llm import ainvoke_llm

async def reply(history):
    return await ainvoke_llm([
        {"role": "system", "content": "本模块自己的Prompt"},
        *history,
    ])
~~~

不创建第二套Base/Engine/OpenAI/HTTP池。Repository仅flush，用例控制事务；ConversationStore.append独立提交消息，不会加入调用方CRM事务。缓存和短期Memory不是持久业务事实。

## 4. 待办不能当现成功能用

| 项目 | 当前状态 | 正确接法 |
| --- | --- | --- |
| POST /auth/visitor | 仅建议；签发Python函数已存在 | 组长实现/测试HTTP后前端接入；普通客服仍不能取消鉴权 |
| 平台登录→本地用户JWT | 未实现，平台用户完整响应待核实 | 后端验证外部身份→唯一映射本地UUID→签本地JWT；测试只注入Mock |
| auth/login/me/refresh/logout | 旧路径或建议，不代表正式API | 签名/refresh/撤销策略前后端确认；401不能自动假登录 |
| answer_type | ORM/Store均没有 | 升级字典/迁移/Store发布前不传生产kwargs，不静默假称已保存 |
| EMBEDDING_*/RERANK_* | Settings均未定义 | 可在测试注入；统一配置上线后再接，不能只填.env就访问不存在的属性 |
| PracticeService生产装配 | 当前无模块工厂 | 等准确导出/资源契约合入，再在API生命周期按需装配 |
| PUT practice draft | 新业务方案，当前路由为空 | 由组员1实现，和前端确认完整Schema，按第6节测试 |
| 后台权限码/RBAC seed | 三个码为建议候选，当前无正式业务实现/seed | 由组员4/组长/前端确认，显式种子，不默认管理员 |
| 审计表 | 没有；audit_log/operation_log命名和取舍待确认 | 不私自建表，不把普通日志描述成持久审计 |
| sales跟进写入Port | 报告未给公开签名 | 使用方Port、sales实现、组长注入；不启用临时直接跨域写入 |
| run.py | 当前不存在 | 仍用README的uvicorn或scripts.run_module；新增启动器完成后再改命令 |
| 生产封面代理 | 部署待办 | Vite开发代理通过不能当生产通过 |

同一能力只有在代码、迁移（如有）、测试、消费方确认都具备时才能标记“可用/已冻结”。本轮接口文档补齐RATE_LIMITED是现有代码说明，不代表实现了所有端点的限流。

### 4.1 线上模型配置命名预留（全部未实现）

| 环境变量候选 | Settings属性候选 | 验证要求 |
| --- | --- | --- |
| EMBEDDING_API_KEY | embedding_api_key | SecretStr，不记录/不提交 |
| EMBEDDING_BASE_URL | embedding_base_url | 经确认的Embedding服务地址 |
| EMBEDDING_MODEL | embedding_model | 实际供应商模型，不复用聊天默认值 |
| EMBEDDING_DIM | embedding_dim | 正整数且等于输出与Collection维度，不擅定固定值 |
| EMBEDDING_TIMEOUT | embedding_timeout | 正数，仅启用时验证 |
| RERANK_API_KEY | rerank_api_key | SecretStr，不默认复制聊天Key |
| RERANK_BASE_URL | rerank_base_url | 先确认供应商协议和端点含义 |
| RERANK_MODEL | rerank_model | 实际可用模型 |
| RERANK_TIMEOUT | rerank_timeout | 正数，仅启用时验证 |

该表是后续统一实现的候选命名，不授予当前Settings这些属性；新增超时默认值、是否允许不启用Rerank等行为在实现PR明确。测试应注入配置/Adapter，不把未实现变量写成正式部署已生效。

## 5. 认证、权限与前端必须对齐

- 老师平台token与本系统JWT分开管理；不得把外部userId直接当sys_user主键，不能只解码未验证外部JWT就签本地Token。
- 公开客服采用验签访客；助教/练习/学情要求本地用户；后台还要求本地权限。页面可见性/前端角色不是后端鉴权。
- 建议后台优先协调admin:lead:read、admin:lead:follow、admin:conversation:read；未批准角色授权矩阵前不批量seed全部前端临时码。
- lead:write不是任意跟进/编辑的正式授权；会话分来源码不能自动换成全来源权限。权限适配在前端集中做，后端服务端校验不能随前端字符串变化自动放宽。
- 无refresh可先设计401重新认证；本地退出不等于撤销服务端JWT。HTTP端点和策略仍待消费方确认。
- 匿名转登录会话不自动换owner，客户端传conversation_id不授予归属权。

## 6. 分模块接入与防冲突任务

| Agent | 本轮可继续的任务 | 必须等/交组长的事项 |
| --- | --- | --- |
| practice | 本人Repository/草稿与提交并发测试、DTO、内部生产者Port | 确认draft完整合同、实际工厂导出、精确架构依赖例外及生产装配 |
| sales | 本人chat Schema/FAQ/课程Adapter；提出给admin的公开跟进能力 | 访客HTTP；后端身份桥接；follow-up双方签名；热门课程全局聚合延期候选 |
| teaching | 复用Store/Cache/向量包装；保持Markdown和旧索引安全 | answer_type新版本、统一线上模型配置；RAG/SSE的正式接口与引用DTO |
| analytics/admin | 本人只读投影/权限校验、明确排除草稿；跟进写入Port和模块seed方案 | 权限/审计取舍、sales端口、正式身份映射；不私自建审计表 |
| frontend | 公共API Adapter、权限映射、SSE消费、无资料空态和现有页面 | 本地JWT/访客接口、最终HTTP Schema、权限矩阵和生产代理 |
| 组长 | 发布公共文档与后续最小公共变更，审核各模块实际commit和依赖 | 不复制业务实现；先确认字段/范围，再做迁移和生产装配 |

草稿关键规则：同一学员/练习/题目一行，in_progress+pending才是未提交草稿；已提交pending可能仍在判分，不能混同。整份覆盖/提交必须在事务里重新校验状态/归属并防并发；提交后不允许草稿覆盖成绩，不泄露reference_answer/explanation。学情已完成/得分指标排除草稿、保留manual_review语义。

跟进关键规则：只有sales写入能力拥有crm_lead更新；同事务追加follow_up_history并同步最近字段。SQLite不靠无效FOR UPDATE宣称已锁；失败不写半条历史，不把临时lead_write_local默认接到正式应用。

助教关键规则：当前answer_type前向探测不证明持久化已完成；新字段需真实读回和旧sales回归。Embedding维度/Collection/模型一致；teaching_assistant_chunks与sales_faq分开备案，具体集合版本由对应负责人确认。首版L0精确缓存不等于语义缓存，未命中不能伪造有据回答。

前端“课程/视频/账号管理UI不做”的范围说明不得被Agent解释为删除练习/助教/学情或放弃本地认证。分类/已购/进度输入与现有后端需求仍有冲突，等组长澄清；用fixture自测不能冒充真实学习数据。

## 7. 合并顺序与同一公共文件的处理

1. 当前公共基线和依赖版本先对齐；禁止把feature/frontend无锁requirements整份盖过Shared锁定清单。
2. 模块PR列出实际commit、公开导出路径、消费的Shared能力、测试和公共依赖；组长核实真实实现。
3. 身份/RBAC/访客先打通，必要的新数据字典/迁移先于消费字段的业务代码上线。
4. 模块代码合入后，组长才做统一服务装配及精确跨域规则；业务成员不都去改api/main.py。
5. 草稿/成绩统计、跟进端口、SSE/引用、权限映射联调后再验收部署代理与云端资源。

公共/跨域冲突交组长语义合并，不能盲选ours/theirs或删检查。已有Context里的临时测试app只用于测试/调试，不复制为多套正式应用。不自动执行需求单里的git rm、安装包、迁移或部署命令。

## 8. 测试与结束汇报

当前Shared可运行：

~~~bash
python -m pytest tests/unit/shared/test_models_v05.py tests/integration/shared/test_router_auth.py -q
~~~

成员模块目录在自己业务分支建立后运行本人unit/integration，不在Shared骨架中虚构目录已存在。Router用临时FastAPI只挂本人router，dependency_overrides注入数据库/身份/外部模型；临时SQLite用公共Base，最后关闭资源并清空overrides。正式环境不得启用测试绕过。

业务路由合入后，由组长将“所有Router必须为空”的旧断言升级为实际端点/前缀/唯一性/鉴权/单模块隔离测试，不删除或放宽测试。生产者→practice端口的规则只允许经确认的精确方向，不一并解除Context独立性。

真实LLM/外部账号/Redis/MySQL/Milvus显式联调，不拿报告自述次数代替复跑。不得上传Key、Token、个人数据库/向量库或工作日志。

结束按AGENTS模板：模块/分支/任务、完成内容、真实修改文件、API/Port/字段状态、数据库版本、实际测试命令/数量、公共需求和待集成、风险。标明“模块自测完成/公共未合入/待真实联调”，不写成已上线。

## 9. 可直接发给Agent的任务开场

~~~text
读取AGENTS.md、docs/shared-agent-integration-v2.md、Shared指南及本人需求/契约。
本次只负责【模块】，分支【分支】，目标【任务】。
先检查status/branch/commit，保留已有修改；报告拟改文件与真实Shared消费签名。
数据库仍按v0.5十表89列；answer_type/审计表/新模型配置与新HTTP入口须查实际发布状态。
不得修改Shared、迁移、公共API、根依赖或其他成员目录；公共需求放群聊/PR交组长。
复用本人已注册Router、统一依赖；不复制Engine/ORM/LLM/认证，不默认放行。
先完成本模块可独立测试部分；缺外部能力通过测试注入，不把Mock放正式路径。
检查实际diff并如实报告接口状态、测试、待集成和风险；未经授权不提交/推送/合并。
~~~
