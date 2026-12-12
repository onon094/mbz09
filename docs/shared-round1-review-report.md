> 历史协调说明：现已按组长新授权实施公共代码，当前状态与Agent接入见[公共协同实现报告](公共协同实现报告.md)。本文“未实现/待拍板”为之前文档阶段快照。

# 首轮 Shared 公共需求：文档修改报告

日期：2026-12-12。模块：Shared公共文档/跨组协同。分支：feature/shared-infrastructure。任务编号：用户本轮需求，未提供Issue编号。

**交付状态：文档修改完成，尚未commit/push，待组长审核发布。** 本轮按“分析并修改Shared分支文档”执行；未替组员修改业务代码，未实施需求单中的公共代码/迁移/部署补丁。后续代码待办明确保留，不将文档更新当系统集成完成。

## 1. 阅读范围与实际基线

完整阅读docs/协同申请/下五份材料：练习组长任务、前端公共依赖、助教公共层说明、后台三项裁决、销售公共修改清单；原文未改。输入逐项出处与处理见 [完整协调记录](adr/20261212-shared-round1-reconciliation.md) 第1/3节。

同时核对根AGENTS、README、架构、API/端口/数据发布入口、两份v0.5字典/调用说明、Shared/公共API相关实现、依赖清单和测试。原始需求规格在当前分支没有独立完整文件，按用户材料和现存契约分析，不补猜业务。

只读核实的分支证据：

| 来源 | 本地可见基线 | 可证明的事实 |
| --- | --- | --- |
| 当前Shared | a5781e3 | 十表89列、五个空Router、无answer_type/新模型配置/业务工厂 |
| 本地feature/frontend | 652cc68 | requirements有无锁重写、PyMySQL/重模型等差异；.workbuddy文件被跟踪；前端权限仍是临时展示值 |
| 本地origin/master引用 | b54b09e | 只表示本地引用快照，不能据此断言组员最新实现未提交 |
| 其他业务分支 | 当前无可见引用 | 模块代码/工厂/测试数仅有报告自述，本轮不能复跑其完整业务测试 |

本地未见main/develop，保留规约中的目标流程，实际集成目标由组长指定；没有自动建/改名/切换分支。本轮没有fetch/合并，所以不把本地远端引用说成最新远程状态。

## 2. 冲突与解决方案摘要

| 编号 | 冲突 | 文档中给出的处理方案 |
| --- | --- | --- |
| C01 | 不同分支快照当同一事实 | 逐项记录commit/真实导出；模块报告与本分支现状分开；先合代码再装配 |
| C02 | 外部登录Token与本地JWT | 服务端验证外部身份，唯一映射本地sys_user，再签本地JWT；refresh/logout策略待确认 |
| C03 | 公开客服与强制鉴权 | 建议P0访客HTTP入口，复用现有Python签发函数；不取消sales鉴权 |
| C04 | 前端11临时码与后台3码 | 优先协调admin:lead:read/follow与admin:conversation:read；不将lead:write/按来源会话码无条件扩权 |
| C05 | answer_type与89列/草稿不改表 | 助教字段走独立下一版字典与新增迁移，sales保持兼容；本轮仍89列，P“不改表”仅约束草稿 |
| C06 | audit_log与既有operation_log规划 | 先统一唯一审计表/完整字典，持久审计或延期验收由组长确认；本轮不建表、不假称日志已达标 |
| C07 | admin/sales并行写crm_lead | 推荐使用方Port→sales所有权实现→组长装配；单写路径、事务追加，不特批临时跨域UPDATE |
| C08 | pending同时代表草稿/待评分 | 结合会话in_progress区分草稿；保护已提交成绩，学情排除草稿；完整DTO待组员1/前端确认 |
| C09 | 无锁依赖/同步驱动/重框架 | 保持Python3.10和锁定异步基线；不从前端分支整份覆盖，不靠偶然传递依赖 |
| C10 | 新Embedding/Rerank与聊天配置 | 明确九个候选名、SecretStr/按需校验/维度约束；当前Settings未实现，不造重复工厂 |
| C11 | SSE只有方向、无完整终结DTO | 路径/Schema/错误/取消需共同确认；Shared只有文本，不伪造usage，不把失败当done |
| C12 | “只做客服”与其余模块/输入依赖 | 不删领域；UI减法不自动取消身份/练习/学情输入，分类/进度范围待明确，资料无源空态 |
| C13 | 永久空Router断言与合业务后状态 | 实际合入时升级端点/唯一性/鉴权/隔离测试；精确架构例外，不删断言/关规则换绿灯 |
| C14 | 新启动器/代理/日志与公共归属 | run.py后续仅启动器；代理属部署待验证；.workbuddy精确处理；本轮原始收集文档例外不变成强制申请制度 |

目前可以直接统一的事项：现行成功/错误协议、snake_case、RATE_LIMITED/429补入文档、依赖与驱动、实际导入路径、文件归属、状态标记和接入顺序。

仍需组长/消费者确认的取舍：审计本期持久化或正式延期及命名/字段；answer_type新数据版本；后台角色/权限矩阵；外部用户字段与桥接HTTP合同；refresh/logout策略；草稿/SSE完整Schema；课程分类/进度输入和UI减法的边界。文档提供明确推荐路径，没有冒充这些业务决策已全组批准。

## 3. 实际修改文件（14份，新增3份、修改11份）

~~~text
./
├── AGENTS.md                                             [修改]
├── README.md                                             [修改]
└── docs/
    ├── adr/20261212-shared-round1-reconciliation.md        [新增：完整冲突和逐项落点]
    ├── shared-agent-integration-v2.md                     [新增：发给各Agent的协同入口]
    ├── shared-round1-review-report.md                    [新增：本报告]
    ├── api-contract.md                                   [修改：错误码、候选HTTP、冻结规则]
    ├── architecture.md                                   [修改：生产装配与精确依赖边界]
    ├── database-contract.md                              [修改：现行版本与待迁移需求]
    ├── deployment.md                                     [修改：纠正旧PG/pgvector目标，记录代理/上线门禁]
    ├── port-contract.md                                  [修改：真实签名与未实现候选分开]
    ├── shared-infrastructure-guide.md                    [修改：现行用法与兼容限制]
    ├── team-agent-guide.md                               [修改：指向R2]
    ├── team-meeting-guide.md                             [修改：首轮会后重点]
    └── 数据表调用说明_v0.5.md                            [修改：引用JSON命名及协作说明，无字段变更]
~~~

保留不动：五份用户原始收集文档、shared/所有Python、api/、contexts/、ORM/迁移、依赖/配置/模板、真实.env、测试、前端/部署源文件。没有新建不存在的练习设计书，也没有把原始需求单改成“已解决”掩盖待办。

## 4. 文档中的公共接口变化

- **运行时API/Port/数据结构：无改动。** 现行Store签名、身份/会话行为、十表89列保持。
- API文档补全已存在的RATE_LIMITED(429)、DATABASE_ERROR(503)、CACHE_ERROR(502)、TOOL_EXECUTION_ERROR(400)，未新造业务错误码或统一envelope。
- 候选/auth/visitor、/sales/chat、teaching消息、practice草稿及后台跟进分别标“待实现/待确认/报告称实现，未合入”，不是可调用新端点。
- v0.5调用说明source_refs示例改为document_id/chunk_id/page_number，修正与已确认snake_case不一致；没有SQL列/JSON历史数据迁移。
- 新版Agent文档列出当前可用import、完整Store签名、九项模型配置候选、角色/事务/合并顺序与任务开场模板。新增字段和方法未伪装成现存能力。

## 5. 实际执行检查与结果

| 检查/命令 | 实际结果 |
| --- | --- |
| git status --short / git branch --show-current / git log -1 | 当前feature/shared-infrastructure，开工只有docs/协同申请/未跟踪材料 |
| git branch -a、git show / git diff（只读feature/frontend） | 确认跨分支依赖差异/.workbuddy/前端临时权限，未切换或修改分支 |
| Python运行时盘点（inspect/metadata/Settings/OpenAPI） | 十表89列；Store无answer_type；新模型配置字段为空；五个业务Router均0路由；业务路径只有health/ready；run.py/Practice工厂/指定设计书缺失；RATE_LIMITED=429 |
| python -X utf8 -m pytest tests/unit/shared/test_models_v05.py tests/integration/shared/test_router_auth.py -q -o addopts= | **6 passed，3.42s**（现行数据/身份/路由契约） |
| .venv/Scripts/lint-imports.exe | **4 kept，0 broken**；76文件、114依赖 |
| 文档Python代码块AST与真实导入校验（一次性只读脚本） | **32个代码块、68个实际导入符号通过** |
| requirements与pyproject运行时逐项比对 | **17项现行固定依赖完全一致**；其他分支覆盖风险仍需未来合并时审查 |
| 本地Markdown链接、空白/冲突标记、代码围栏及Git差异检查 | 65个本地文件链接通过；无空白错误/冲突标记/未闭合围栏；git diff --check exit 0 |
| 输入保护/范围审计 | 五份需求材料与.env哈希不变；代码/迁移/依赖等无改动，无删除，无暂存 |

未运行全量业务回归、组员分支自述的25/77/114/185等测试集合、前端构建、真实LLM/平台账号/OSS/Redis/MySQL/Milvus网络检查。本轮只改文档，没有理由重复外部服务测试；现有公共契约测试不等于首轮业务已集成。

Git的LF→CRLF提示来自已有配置；没有全仓格式化/转换换行符。git diff --stat仅统计11份已跟踪修改，3份新增文档需单独查看，不能漏审。用户已有五份未跟踪资料保留，不计成本Agent新增交付。

## 6. 组员如何使用新协同文档

给每名Agent先读 [R2接入说明](shared-agent-integration-v2.md)，再按其中分工表和任务模板开工：

1. 报实际分支/commit/dirty状态，先判断公共能力是否真的存在。
2. 复用现行Shared导入/签名，依赖未落实时继续本人Mock/Port测试。
3. 需要公共配置/表/装配时在群聊或PR写最小需求，组长集中处理；五份历史材料不用后续反复新建。
4. 涉及候选接口时，前后端确认完整Schema/错误/权限/状态/幂等或SSE取消后再发布，不能只有URL。
5. 代码集成按身份/权限→必要迁移→模块实现/服务装配→契约联调→部署验证推进，记录待办，避免所有Agent修改同一公共入口。

## 7. 后续代码工作与风险

- P0：明确本地身份桥接、访客签发与权限矩阵；否则前端外部登录和本地业务鉴权无法真实贯通。
- P0：核实各业务实际提交及工厂/Port，审查依赖差异，解决sales/admin跟进写入与Practice生产装配；当前分支缺这些实现。
- 新结构：answer_type需要新字典/迁移/回归，审计表先做业务取舍/统一命名；本轮不允许以文档建议直接建表。
- 业务验收：草稿与学情统计、SSE完成/错误、资料和课程/进度范围仍需消费方确认，不能伪造数据或提前泄露答案。
- 部署：封面代理与上云Redis/正式向量/模型需另行真实验证；Vite或Mock通过不代表生产通过。

当前状态：**文档协调完成；公共代码候选待确认/实现，模块待集成。** 适合发给各组Agent统一下一轮工作，不代表全部公共修改已落地。未stage、commit、push、merge或执行任何数据库/部署动作，由用户自行审核和推送。

## 8. 最终文档审计记录

- 14份文档变化：新增3份、修改11份；五份原始需求材料不计入本Agent新增交付。
- 65个本地链接全部存在；未出现尾部空白、Git冲突标记或未配对代码围栏。
- 现存受版本管理文件无删除；14份变化全在授权文档范围，shared/api/contexts/迁移/配置/测试/前端源文件均与开工快照一致。
- 原始五份材料、真实.env的SHA256未变；暂存区为空，HEAD/分支保持原状。
- 上述检查通过不改变候选事项状态；代码实现和真实服务验收仍按第7节继续安排。
