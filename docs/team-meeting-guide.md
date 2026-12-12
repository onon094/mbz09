# 五人团队协作协议（开会版）

> 2026-12-12会议补充：先看 [首轮冲突与方案](adr/20261212-shared-round1-reconciliation.md) 和 [给Agent的R2接入说明](shared-agent-integration-v2.md)。现有公共规则继续有效；候选变更没有在本轮写进运行时代码。

这轮开会重点确认五件事：平台登录如何换成本地JWT、三项后台权限及角色绑定、审计要本期持久化还是正式延期、answer_type的新数据版本、UI减法会不会影响练习/学情输入。访客入口、草稿和SSE还需完整请求/响应合同；不能只说“路径定了”就让前端真连。

口语解释：大家都写完第一轮，不等于把分支一合就能跑。先确认“拿的哪份代码、依赖谁、缺哪一段”，再由组长统一接公共入口。需求单里建议加的东西，也不等于Shared已经有了。

2026-12-11 公共基线；与根 AGENTS.md 同步。大家开会按下面顺序过一遍即可。Agent 读 [开工说明](team-agent-guide.md)，接口细节看 [Shared 指南](shared-infrastructure-guide.md)。

## 1. 每个人管哪一块

| 谁 | 自己负责的目录 | 分支 |
| --- | --- | --- |
| 组员 1 | contexts/self_practice、exam_paper_generation、exam_grading | feature/practice |
| 组员 2 | contexts/sales_assistant | feature/sales |
| 组员 3 | contexts/teaching_assistant | feature/teaching |
| 组员 4 | contexts/learning_analytics、admin_console | feature/analytics-admin |
| 组长 | shared、全部 ORM、迁移、api 聚合、配置/依赖、前端、CI、部署及联调 | feature/shared / integration / frontend |

**口语解释：**自己模块里的 Router、Schema、Service、Repository、私有资源和测试自己写。别人的目录只读，不顺手修别人的代码。Shared 里的“公共”是大家都能用，不是大家一起改。

## 2. 哪些文件别让业务 Agent 动

shared/、api/main.py、api/dependencies.py、api/routes/ 聚合、requirements/pyproject、.env.example、全局测试配置、migrations/、README、AGENTS、公共契约、前端和部署/CI 都由组长维护。

**口语解释：**四个人都去 main.py 加一行 import，照样会撞在同一个位置。我们让每个人只改自己 Router，公共入口已经提前接好。

真有公共问题，在群聊或 PR 描述说清“哪个模块、需要改哪里、为什么、最小变化、影响谁、测了什么”，组长统一改。不再要求每个人新建集成申请文件。可以先注入 Mock 写自己的测试，不用等所有公共代码齐活；但交付时注明哪些仍待接。

禁止为了绕开限制，复制一套自己的数据库连接、ORM、模型客户端或认证工具。

## 3. 表已经统一，大家怎么用

当前确认的是 [数据库设计 v0.5](数据库设计_v0.5.md) 和 [调用说明 v0.5](数据表调用说明_v0.5.md)，状态见 [发布入口](database-contract.md)。十张表、89 列由组长集中实现。后续有新版先让组长确认，不让各个 Agent 自己补字段。

~~~python
# 在自己 infrastructure/repository.py 中引用现成模型
from shared.infrastructure.db.models import CrmLead
from sqlalchemy import select

async def get_lead(session, lead_id):
    return await session.scalar(select(CrmLead).where(CrmLead.lead_id == lead_id))
~~~

**口语解释：**组长负责把“表长什么样”定成一份，大家负责“自己的业务怎么读写这张表”。不要再写一份同名 User/Course/Conversation ORM；Domain 还是自己的纯业务对象，由 Repository 做映射。

- 本地 SQLite，不用每个人装 MySQL。每人 .env 配自己的文件，例如 data/sales.db；运行 python -m shared.infrastructure.db.init_db 建库。
- 不需要分享或合并数据库文件。共享的是模型代码，不是大家电脑里的数据。
- Repository 可以 flush，提交/回滚由用例事务控制；不要写到一半就 commit。
- 不建课程、分类、视频表，课程来自老师 API；FAQ 是 faq.md，不建 faq；跟进已合并在 crm_lead，不建 crm_follow_up；向量/切片不塞 SQLite。
- UTC 时间入库，应用使用带时区时间；字段和 JSON 都统一 snake_case。
- 改表、索引、默认值或迁移找组长。旧库没有版本记录时初始化会停下，不能删库“解决”。

## 4. Router 怎么加，不碰公共文件

五个入口已准备好：

| 本人 interface/router.py | 已有模块前缀 | 最终路径开头 |
| --- | --- | --- |
| self_practice | /practice | /api/v1/practice |
| sales_assistant | /sales | /api/v1/sales |
| teaching_assistant | /teaching | /api/v1/teaching |
| learning_analytics | /analytics | /api/v1/analytics |
| admin_console | /admin | /api/v1/admin |

直接在本人文件里给现有 router 加装饰器，路径和请求/响应照冻结 API 文档。不要重复写 /api/v1，不要重新定义第二个 router 或正式 FastAPI app。静态路径放动态 ID 路径之前，接口名/operation_id 用模块含义区分。

出题、批改是 practice 内部协作能力，不再开单独 HTTP 入口。现在这些 Router 是空的，注册完成不等于业务已经做完。

只调 sales：python -m scripts.run_module sales --port 8002。它复用同一个公共应用工厂，只挂 sales 和健康检查。

**口语解释：**插座提前装好了，往自己的插座接设备就行，不用每加一个接口就拆总电箱。

## 5. 公共调用记住这几个点

- LLM 从 shared.infrastructure.llm 导入 invoke_llm/ainvoke_llm；异步用后者，传 system/user/assistant 列表，返回字符串。业务 Prompt 自己写，不重复 new OpenAI。
- SQL 长期会话用 ConversationStore；短期 Memory 只是模型上下文，会过期。不要把 Memory 当完整聊天记录。
- 认证依赖从 shared.infrastructure.web.dependencies 取 get_current_identity/get_current_user。前者允许已验签访客，后者只允许本地登录用户；不能直接相信前端传来的 user_id。
- 登录、用户和 RBAC 具体业务由组员 4 实现，当前没有“默认放行”。课程访问权限也由业务验证。
- 成功返回业务对象，错误统一字符串 code/message/details/request_id 和正确 HTTP 状态；不另包一层全局响应。
- Milvus Lite 可选，按需安装；Embedding、维度、Collection、RAG 由领域后续确定。当前 Windows 连接和释放已经验证，其他机器有问题如实报，优先 WSL2，不私自换向量库。
- 老师课程接口目前只有 getAllSubject/getFrontCourseList 名称，真实 URL、参数和认证没给全，不能让 Agent 猜地址。用 Mock 推进自己的转换/编排即可。

## 6. 自己的模块怎么测

Domain 测纯逻辑，Application 注入 Mock Port/Repository，Repository 用独立临时 SQLite，Router 在测试里建临时 FastAPI 只挂本人 router。用 dependency_overrides 替换数据库/身份/模型/外部接口，测完释放资源并清掉覆盖。不要为了测试修改 main.py。

业务测试按 tests/unit/<模块>、tests/integration/<模块> 独立组织；目录建立后只跑自己的模块。出题批改也由组员 1 覆盖。不要碰根 tests/conftest.py 或其他人的测试。

**口语解释：**别人的模块没写完，不应该卡住你测自己的用例。先用替身验证自己的逻辑，最后再统一接真服务。替身通过只能说自测通过，不能说真实系统联调通过。

日常不用真实模型 Key，不花 Token。真实模型、Redis、MySQL、正式 Milvus 单独验证；缺环境就明确写没测，不伪造结果、不删断言换绿灯。

## 7. Git 冲突怎么少一点

1. main 是稳定版，develop 是公共集成版；大家从同一公共基线开/同步自己的 feature 分支。
2. 每人独立工作区；同一工作区同一时间只让一个 Agent 写。开工先看 git status 和当前分支，已有改动先保留。
3. 一次只做一个责任范围，别全仓格式化、改换行、移动无关文件或升级公共依赖。
4. 提交前看 status、diff --stat、diff、diff --check；未跟踪的新文件也要看。只暂存自己这次的文件，不用 git add . 把别人的东西带上。
5. PR 描述写完成内容、改动文件、契约、测试结果、数据库使用、公共需求和待联调项。组长审核/CI 后合并；别直接推 main/develop。
6. Agent 不自动 commit/push/merge、切分支、stash 或 rebase；这些按当前开发者明确授权处理。

**口语解释：**分支名只是提醒你在哪工作，不会替你管权限。改错公共文件，Git 也不会自动拦住，所以提交前一定看“实际上改了什么”。

## 8. 真冲突了怎么办

先停下冲突文件的写入，确认正在做什么 Git 操作、撞了哪个文件、双方想保留什么。公共文件/跨领域冲突交组长；自己的文件也要理解双方业务含义后再合，不能点“全用我的/全用对方的”。

合完检查冲突标记和差异、跑受影响测试。不能删功能、删测试、关架构检查，也不能 reset --hard、clean -fd 或强推把问题抹掉。遇到问题先记录，不让 Agent 自动回滚其他人的工作。

## 9. 开会结束确认清单

- 每人下一任务、本人分支/目录，以及当前依据的 v0.5/API/端口版本。
- 需要组长补的配置、依赖、装配或字段，放群聊/PR 描述，不再建专门申请文件。
- 模块自测归本人，公共装配/正式迁移/跨模块联调归组长。
- 真实外部接口还缺什么文档、谁去确认；没有确认就不写成“已支持”。

交付时说清：完成了什么、改了哪些文件、测了什么、还有什么没接。公共基线不是业务完成证明。
