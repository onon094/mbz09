> 历史协调说明：现已按组长新授权实施公共代码，当前状态与Agent接入见[公共协同实现报告](../公共协同实现报告.md)。本文“未实现/待拍板”为之前文档阶段快照。

# 首轮 Shared 需求协调：冲突与处理方案

日期：2026-12-12；文档版本 R1。分析基线：feature/shared-infrastructure @ a5781e3。

**状态：文档协调结果与实施建议，未执行公共代码集成。** 本次更新不发布新数据库结构，不把未落地路径/方法标成可调用。已存在的公共契约继续有效；业务范围、权限分配、下一版数据字典及新 HTTP DTO 仍须组长/消费者确认。

## 1. 输入、证据与判定方式

已完整阅读五份组员原始材料，均保留原文：

| 标识 | 来源 | 覆盖内容 |
| --- | --- | --- |
| P | [练习组长任务](../协同申请/TEAM_LEAD_TASKS(2).md) | run.py、PracticeService 装配、服务端草稿 |
| F | [前端公共依赖报告](../协同申请/公共依赖需求报告_2026-12-12.md) | 三项公共文件、认证/SSE/权限/429、范围和资料 |
| T | [助教公共层报告](../协同申请/公共基础层变更与确认报告(1).md) | answer_type、线上向量模型、依赖、缓存/测试、页面 |
| A | [后台三项裁决](../协同申请/待提交-后台三项裁决.md) | 权限码、审计、跨域跟进写入 |
| S | [销售公共修改清单](../协同申请/销售助手-公共部分修改清单.md) | 访客签发、可选全局聚合、课程 API、chat 契约 |

读取实际 Shared/配置/ORM/应用与测试、API/端口/数据契约；另以 git show 只读核对本地 feature/frontend @ 652cc68。当前可见 origin/master 仅 b54b09e，不能据此代表组员最新远端实现；没有 fetch、切分支、合并或推送。当前没有 teaching/practice/analytics-admin/sales 的业务分支引用，组员报告内测试数/签名只能视为提交者自述。

区分三种状态：

- **现行**：当前代码/已确认公共规则，可直接消费。
- **建议采纳，待实现/验收**：技术方案兼容，但没有对应代码，不能当作联调已通。
- **待确认**：影响业务范围、数据版本或权限语义，不能单靠某一份需求单视为全组已批准。

## 2. 主要冲突及解决方案

### C01 不同分支快照被当成同一事实

F/T 描述依赖被重写，P 要直接 import 业务工厂；本 Shared 分支依赖仍锁定，Context 只有空 Router。F 的本地前端分支确有无版本重写 requirements.txt、跟踪 .workbuddy 文件；并非本 Shared 分支已经丢依赖。

**处理**：保留当前依赖基线，先列模块 commit/实际导出/测试再集成。不能在业务实现未出现时照 P 的示例导入，否则全应用在 import 阶段失败。业务报告测试数不写成组长已复跑结果。当前本地仅见master、Shared、frontend及其部分origin引用，AGENTS中的main/develop是团队目标命名；本轮不新建/改名分支，实际集成目标由组长指定，Agent不自动checkout不存在的develop。统一状态表见本页第3节。

### C02 老师平台 Token 与本地 JWT 不兼容

F：前端已直连平台登录，平台用 token 头；S/T/P：本系统依赖本地 Bearer JWT，且 sub 必须是本地 UUID、sys_user 必须 active。直接把外部 Token 放进本系统 Bearer 会401；前端仅“已登录”不能证明本地已认证。

**建议方案**：保留两套凭证的清晰边界。外部登录身份由后端调用可信身份接口验证，取得稳定 external_user_id 后，通过 sys_user.external_user_id 唯一映射建立本地用户，再签发本地 JWT；客户端自报用户ID、手机号或无验签解码结果不能作为信任依据。身份桥接归 admin 业务/组长装配，不在 Shared 编写平台专属登录业务，不复制密码库。

本地 API 继续 Authorization: Bearer；外部 token 只向已确认的平台 Adapter 发送，不发给 LLM/OSS。外部完整登录用户响应尚缺实证，桥接 HTTP 路径/请求体未冻结。refresh 不因旧示例自动成为需求；建议首版无 refresh、401 重新认证，logout 首版可清客户端凭证，但这不等于服务端立即撤销已签发 JWT。是否提供后端 logout/撤销能力须单独确认。

### C03 公开客服需要访客凭证，不能取消鉴权

S 的必须项与 F 的公开落地页一致；当前 issue_visitor_token 已存在，HTTP 签发端点不存在。

**建议方案**：组长公共 API 增加 POST /api/v1/auth/visitor，服务端生成 visitor UUID 并签发 JWT。最小结果 visitor_id/access_token，建议再明确 token_type/expires_in；完整字段和状态须前后端确认并通过测试后发布。该端点自身不要求已有 Token，但需要限流/安全日志；其他 sales 入口仍验签。visitor 不可进入 teaching/practice/后台，不因前端猜 ID 读取旧会话，匿名转登录不自动合并历史。

这是首个真实客服联调阻塞，不能用正式 dependency_overrides 或默认身份绕过。当前路径仅为方案，没有实现。

### C04 权限码不一致，且前端角色不是授权依据

A 提供 admin:lead:read / admin:lead:follow / admin:conversation:read；F 使用11个临时展示码，本地可见前端还按角色静态推导权限。三处不一致会403；直接给临时码别名可能扩大权限。

**建议方案**：优先沿用 A 的三个已有后端语义，作为待确认的正式候选；admin:question:read 仍只保留候选，不因常量存在而授权题目管理。后端按本地RBAC查表决定；前端消费服务端确认的权限，仅用于展示。

映射要求：lead:read 可在前端展示适配到 admin:lead:read；lead:write 不能全量等同 admin:lead:follow，只有“添加跟进”按钮消费 follow 权限；按 sales/teaching 区分的前端会话码不能自动扩成后台全局阅读权。其他八类展示能力未在 A 冻结，不一并批量授权。范围/角色授权矩阵和权限返回 DTO 待组长与组员4、前端确认。

RBAC seed 的角色/权限绑定属于 admin 业务数据，不是结构迁移。建议模块脚本显式、幂等、可审查，由操作者提供管理员身份/强口令，不自动创建默认管理员或给所有外部用户 admin 角色；不把账号/角色管理页面重新纳入前端范围。

### C05 answer_type 与十表89列基线冲突，但不与 sales 调用冲突

T 记录“会已同意”增加可空 answer_type；P 要求不修改89列测试。二者不是对同一变更的授权：P 的“不改表”只针对草稿，不能否定独立的公共字段升级；T 的会议记录也不代表本分支已经有该字段。

**建议采纳为下一版最小迁移候选**：conversation_message.answer_type String(20), nullable=True，旧行 NULL；append_message 新增可选 keyword-only 参数 answer_type=None，原 sales 调用不变。grounded/not_found/degraded 为助教约定候选，具体业务解释由 teaching 维护；未配置不能把降级答复伪装成有据答案。

落地前由组长确认发布新数据版本（如 v0.6，不覆盖 v0.5）、新增迁移、更新ORM/Store/DTO和契约测试。仅这一列会使总数变为90，不得删除或放宽89列测试来伪装通过；应按新版本更新精确断言，同时测试从v0.5升级后旧消息保留。不能改写初始 revision、用 create_all 升级、将字段偷偷塞进 source_refs 或生产中静默丢弃。T 的签名探测只是前向兼容，实际数据库持久化与读回必须验证。

本轮仍为十表89列；没有改ORM、Settings、迁移或测试代码。

### C06 audit_log 与既有 operation_log 扩展规划冲突

A 希望新增 audit_log；v0.5 第七节已有 operation_log 审计扩展占位，但两者都不在十表核心范围。A 的建议缺少完整 nullable/默认值/FK/保留期/并发与回滚规则，不能直接变成已冻结字典。

**解决路径**：本轮不建任何审计表。若本期要求可查询持久审计，组长先从两个命名中确定唯一表（建议复用 operation_log 名称统一需求），补齐字段/脱敏/读权限/保留策略及同业务事务约定，再由集中ORM和新迁移实现；不得同时建 audit_log 与 operation_log。

若选择延期，必须由组长明确接受验收范围调整，记录“仅日志、未满足持久可查审计”，不能称已完成审计，更不能把未审计写操作直接认定可上线。日志只记最小安全元数据，不记录完整联系方式、Prompt、前后明文正文。该业务取舍保留待确认。

### C07 sales/admin 同时写 crm_lead 会覆盖历史并破坏边界

A 的临时 lead_write_local 直接写销售表；S 清单没有提供 follow-up 公开签名，而且“无需公共改动”不代表端口已具备。

**建议选择 A 的端口方案**：admin 在使用方定义跟进写入 Port，sales 实现其自身写入能力，组长在 api 装配注入。避免 admin 导入 sales 内部 Service/Repository；具体接口签名必须双方确认，本文不虚构现成 append_follow_up 方法。

保持已定 history 项 follow_up_id/sales_user_id/content/created_at，同事务追加并更新最近跟进字段与状态；从已验证操作者取得销售身份。单写入路径，SQLite 需要有效写锁/事务或乐观校验，不能把 MySQL FOR UPDATE 原样当 SQLite 并发保证。验证并发追加、失败回滚、权限与重复提交策略。临时直接写适配器可保留在成员工作分支用于隔离测试，正式装配不启用，不能用注释当特批。

### C08 草稿复用 pending 与评分/学情统计混淆

P 的方案不新增表/列，在结构上与v0.5兼容；但 pending 也可表示未完成批改，不能只凭 pending 就判断为草稿。

**建议采纳业务方案，等待组员1合同与实现验证**：草稿限定 practice_session.status=in_progress 且所有权/题目归属匹配；is_correct/score/feedback 为空。整份覆盖只能作用于当前用户当前练习的草稿，不碰其他会话或已提交作答；提交事务锁定并再次检查会话状态，按方案替换草稿并写最终结果，重复提交不二次判分/记成绩。保留 manual_review，不把失败判分写成0分。

拟议 PUT /practice/sessions/{practice_id}/draft，未提交详情可返回可选 answer_content，仍不得返回 reference_answer/explanation。完整 body/响应/限额/重复请求规则由 P 与前端确认，不能只有一行URL就称冻结。学情已判分指标排除草稿，按已提交会话及合法判分条件读取；统计需验证新草稿不会增加分数/正确率。

此方案无结构迁移，但属于新增业务语义，未在当前分支实现。P 引用的自主练习设计说明书当前分支不存在；不新造同名设计书，待模块提交准确路径后同步。

### C09 依赖重写、运行时驱动和线上模型方向冲突

只读核实：当前 requirements.txt 与 pyproject 的运行时依赖仍逐项固定，包含 jsonschema/asyncmy/asyncpg/argon2-cffi/tzdata；本地 feature/frontend 的 requirements 则改为不锁版本、PyMySQL/pwdlib，增加 langchain/langgraph/torch 等，且说明 Python3.11。

**统一方案**：当前继续 Python3.10、SQLAlchemy async + asyncmy、显式 argon2-cffi/jsonschema/tzdata、现有开发工具；不因间接依赖“碰巧安装”就删除直接依赖。PyMySQL 不替代 asyncmy；pwdlib 的传递 argon2 不等于现有密码组件已迁移。当前目标仍 SQLite→MySQL；asyncpg 保留兼容，不将旧部署文档的PostgreSQL当新目标。

合前端分支时公共依赖文件由组长逐项核对，不能整份覆盖；没有执行 merge 或 ours/theirs。向量包继续 vector 可选组。LangGraph/本地torch模型与当前简化/线上Embedding方案不符，不自动引入。确需 python-multipart 等新包由实际业务依赖触发，锁定版本并同时更新两个清单。开发包按 .[dev] 安装，不把“未出现在运行时requirements”一律判缺包。安装已有虚拟环境的 pip check 不能替代未来干净环境安装验收。

### C10 Embedding/Rerank 与聊天模型配置不应混用

T/S 的语义检索可共享技术配置，但无需再造多供应商工厂。

**建议配置命名预留，未实现**：EMBEDDING_API_KEY/BASE_URL/MODEL/DIM/TIMEOUT，RERANK_API_KEY/BASE_URL/MODEL/TIMEOUT。密钥用 SecretStr，仅实际启用检索时验证；没有Key不能阻断无关模块，不能自动复制聊天Key到别的服务地址。维度必须和实际模型输出、Collection一致；切模型/维度需新集合或版本化重建，不能往旧向量混写。

当前 Settings extra=ignore，单填这些环境变量不会自动得到 settings.embedding_model 属性。公共Settings和无密钥模板完成前，模块只用测试注入；不各自读取同义新变量形成多份配置。助教已经有领域内Adapter，先复用并接统一配置；公共Embedding客户端仅在确有共同消费者时再小范围抽取。Rerank协议由供应商确认，不假定是Chat Completions。

### C11 SSE 事件、路径与模型用量不完整

F 的 chat/teaching 路径是建议，S 未给完整Schema；Shared 只有文本增量，不产生业务message_id/引用/usage。现有done示例不能让前端误以为SDK已返回统一计费统计。

**方案**：统一保留增量 delta/content、业务完成 done 的方向，具体路径/最终DTO/错误事件必须双方确认。缺usage时省略或空值策略先确认，绝不造0充数；提交headers前走正常HTTP错误，之后用已确认的安全流错误事件并关闭，不能把失败/取消当done成功。前端fetch携带本地用户/访客Bearer；断开关闭迭代器和底层连接。业务RAG/Prompt/SSE编码属于Context Interface/Application，Shared不实现统一Agent流程。

### C12 前端“只做客服”与其他领域已开发/后端权限基础冲突

F 在范围说明中写“只做智能客服”，同时第8节保留登录后助教/练习/学情；还关闭章节/进度/分类，而 v0.5/营销与练习原计划消费这些数据。

**保守处理**：本轮不删除任何领域或其既有规则，也不把“无账号管理页面”解释成“不做本地身份/RBAC映射”。明确前端可按现有页面布局展示；课程管理/视频播放/进度UI的减法不自动取消练习、学情的输入依赖。分类是否仍用于客服、练习/学情缺视频/进度时的业务范围，列组长待确认；缺数据返回空/不可用或测试fixture，不伪造已学/已购事实，不新建投影表补猜。资料接口未知则空态，不能未经授权将助教内部课件暴露下载。

### C13 路由集成测试与空骨架测试冲突

T 指出的 assert all(not r.routes...) 在当前空基线成立，业务Router合入后失效。

**方案**：在真正合业务代码时替换“必须空”断言为五模块前缀只拼一次、预期端点、唯一(method,path)/operation_id、单模块隔离、鉴权/资源生命周期；不删测试或关闭检查。当前文档轮不改测试，不把该断言当永久协作规则。

.importlinter 当前叶子Context独立规则尚未给 practice生产者端口导入例外。合入后若出现经约定允许的 producer→practice.domain.ports，组长只审核该精确方向的例外；不解开所有Context独立检查、不反向放行。

### C14 启动、代理、日志文件与文档归属

P 的 run.py 可以只做uvicorn启动器，保留唯一create_app和scripts/run_module；不会和DDD冲突，建议后续采纳但当前文件不存在。应用不得启动时自动迁移/seed，模块装配等实际工厂可读后再做；只挂所选模块时不构造无关模块业务服务。

F 的 .workbuddy 误提交只在本地可见前端分支查到；本Shared当前未跟踪它。后续组长按精确路径取消版本跟踪并保留本地文件，不使用 git rm --cached -r . 等全仓索引操作；本轮未改索引/ignore。

封面代理需求纳入部署待办：仅固定上游和经确认的路径，不接受任意URL；只读资源不转发本站Authorization/Cookie，TLS/SNI及上线403/缓存行为必须实测。本轮不改Nginx、不声称生产已通；访问权限及上游使用条件由部署负责人确认。

五份 docs/协同申请 是本轮用户提供的收集材料，允许作为历史证据保留；不恢复“每人每次必须建申请文件”制度。后续公共需求仍放群聊/PR。

## 3. 五份需求逐项落点（无遗漏关闭）

| 来源条目 | 处理状态/位置 | 后续拥有者 |
| --- | --- | --- |
| P 启动器 | 建议采纳，待实现；C14 | 组长 |
| P PracticeService装配 | 阻塞于业务工厂合入和资源契约；C01/C14 | 组长+组员1 |
| P 草稿/API/设计书 | 兼容结构的业务方案；Schema待确认，设计书缺失；C08 | 组员1+前端 |
| P 不改表/89列/迁移 | 草稿范围内保持；不是其他升级的全局否决；C05 | 组长 |
| F A-1 .workbuddy | 前端分支实证，Shared当前未跟踪；C14 | 组长 |
| F A-2 封面代理 | 部署待实施/验证；C14 | 组长+前端 |
| F A-3 依赖清单 | 保留Shared锁定基线，合并时逐项协调；C09 | 组长 |
| F B-1/C-8 范围关闭 | UI减法与其他业务输入有冲突，待确认；C12 | 组长+相关组员 |
| F B-2/C-2/C-5 认证 | Bearer不变，桥接/refresh/logout待确认；C02 | 组员4+组长+前端 |
| F B-3/S b chat/SSE | 只有路径建议，完整DTO/错误/完成事件待确认；C11 | 组员2/3+前端 |
| F B-4/A 1 权限 | 三个后台码优先候选，不扩大前端权限；C04 | 组员4+前端 |
| F B-5 429 | 现行RateLimitError已实现；API文档补RATE_LIMITED | 组长文档（本轮完成） |
| F C-1/C-3/C-4/§4 平台接口与登录响应 | 记录前端报告的端点/业务码；本轮未实测，登录用户字段待脱敏样例 | 前端+接口负责人 |
| F C-6/C-7 分页/追踪 | 保持公共协议；外部字段在Adapter转换，不改服务端标准 | 各消费者 |
| F §8/8.1 页面/资料 | 前端布局归前端，资料无源空态，范围冲突按C12处理 | 前端+组长 |
| T 1 不购课校验/MD/内存缓存/线上模型 | 记录助教会后边界；不全局放宽其他模块权限，v0.5文档字段不变 | 助教+组长确认范围 |
| T 2.1 answer_type | 下一版最小迁移候选；当前未实现；C05 | 组长 |
| T 2.2 模型配置/可选客户端 | 九个配置名预留、统一注入，未实现；C10 | 组长+组员2/3 |
| T 2.3 依赖/架构 | 保留锁定异步/轻量基线；C09 | 组长 |
| T 2.4 Redis/Collection/空路由测试 | 内存现行，上云Redis按容量启用；集合为助教备案，部署验证；C10/C13 | 组长+助教 |
| T 2.5 Markdown/页面 | 前端统一选现有渲染组件，外部文本不得不受控执行HTML；不因候选包名就安装 | 前端 |
| A 1 权限/seed | 码候选与幂等seed边界；C04 | 组员4+组长 |
| A 2 audit_log | 与operation_log统一，持久审计/延期验收待确认；C06 | 组长+组员4 |
| A 3 crm_lead写入 | 推荐sales所有权Port+组长装配；不特批直接跨域写；C07 | 组员2/4+组长 |
| S 1 访客签发 | P0，需公共HTTP实现；C03 | 组长 |
| S 2 热门课程全局聚合 | 可选超范围，建议本期延期；不开放跨用户消息查询 | 组长确认范围 |
| S 3 无新增依赖/配置/表 | 对sales现有实现成立；不否定助教独立公共扩展 | 销售+组长 |
| S a 课程真实接口 | 使用F提供的核实线索，经领域Adapter归一和受控验证 | 组员2+接口负责人 |

## 4. 建议依赖顺序及验收

1. 先确认业务范围、身份桥接输入/本地JWT、三项权限候选、审计取舍；发布接口签名需有模块/前端共同确认。
2. 锁住当前Shared依赖与v0.5，防止其他分支公共文件覆盖；按模块commit只读审查真实代码。
3. 实现/验收访客HTTP入口、用户身份桥接与RBAC种子，再接真实客服/登录后模块；未经鉴权不临时放行。
4. answer_type 若批准，先发布新字典和向后兼容迁移，再部署使用字段的Store/teaching；audit表待完整批准后独立迁移。
5. 合模块实现后再装配Practice/销售跟进等服务，先检查精确跨域依赖和生命周期，再更新空骨架测试。
6. 联调草稿、学情排除、chat/SSE；最后处理正式封面代理、前端Markdown和上线Redis，完整代码集成另行验收。

文档协调完成不等于上述实现已完成。当前可直接调用的签名见Shared指南；组员可继续局部Mock/Port测试，不得把未确认需求固化到公共代码。
