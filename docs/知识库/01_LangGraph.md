<!-- page: 1 -->
# 1. 为什么需要 LangGraph ？

和之前的 LangChain 的前缀是一样的最开始一个个人项目, 后面这个作者成立一家公司运营，这家公司就是 LangChain（公司的名字），LangGraph 也是这家公司的。

可以把 **LangGraph 理解为：专门用来管理 AI Agent 工作流程的框架。**

它主要解决一个问题： **当 AI 需要完成一件复杂的事情，需要经过多个步骤、调用多个工具、根据结果做不同判断时，如何让整个过程有序、**

**可控地运行。**

## 1.1 为什么需要 LangGraph ？

先看一个简单的例子。

假设你要开发一个 AI 旅游助手，用户说： 帮我规划一个去上海的三日游。

AI 需要完成以下工作：

- 理解用户的旅游需求。

- 查询上海的景点。

- 查询景点附近的酒店。

- 根据景点和酒店的位置规划路线。

- 如果预算超标，重新调整方案。

- 最后生成旅游攻略。

这不是简单地让大模型回答一个问题，而是一个包含多个步骤的 工作流程。

如果只使用普通的大模型 API，我们需要自己编写大量代码来控制：

- 下一步应该执行什么？

- 上一步执行结果如何传递给下一步？

- 如果某一步失败了怎么办？

- 如果需要重新执行某一步怎么办？

- 如果需要人工确认怎么办？

这些问题就是 LangGraph 想要解决的。

<!-- page: 2 -->
## 1.2 LangGraph 是怎么解决的？

它把整个 AI 工作流程抽象成三个核心概念：

Nodes (actions)
Node
Edges
(choices)
Node Node State
(memory)
Edges
(choices)

### ① 节点（Node）

节点就是一个具体的任务。

### 例如：

- 查询景点

- 查询酒店

- 规划路线

- 生成攻略

每个节点可以调用大模型，也可以执行 Python 代码或调用外部工具。

### ② 边（Edge）

边就是节点之间的连接，决定任务执行的先后顺序。

例如：查询景点 → 查询酒店 → 规划路线 → 生成攻略。

还可以设置条件：如果预算超标，就返回重新规划；如果预算合理，就继续生成攻略。

### ③ 状态（State）

<!-- page: 3 -->
## 状态可以理解为整个工作流程共享的记事本，本质就是每个环节产生的数据

例如：

- 用户的旅游需求 ：用户的输入数据

- 查询到的景点

- 酒店信息

- 当前预算

- 已完成的任务

每个节点都可以读取状态，也可以更新状态，让后续节点使用。

## 1.3 LangGraph 和普通 Agent 有什么区别？

可以这样理解：

**普通 Agent LangGraph**

让 AI 自主决定下一步做什么可以明确设计执行流程

简单任务比较方便 复杂任务更容易管理 流程控制相对有限 支持条件分支、循环 状态管理需要自己处理 提供统一的状态管理机制 复杂流程不容易控制 支持暂停、恢复和人工介入

- 注意：LangGraph 并不是用来替代大模型的，它也不是一个大模型。它是帮助我们组织和管理 Agent 工作流程的工具。

## 1.4 最后用一句话总结

**大模型负责思考和决策，工具负责执行具体任务，而 LangGraph 负责组织、协调和管理整个执行过程。**

如果把开发一个 AI Agent 比作管理一个团队：

- 大模型：团队里的聪明员工。

- 工具：员工可以使用的各种工具。

- LangGraph：团队的工作流程和任务调度系统。

所以，当你开发的 Agent 只是简单地问答、调用一两个工具时，不一定需要 LangGraph。

<!-- page: 4 -->
但当 Agent 开始涉及多步骤任务、复杂判断、循环执行、长期状态管理和人工审批时，LangGraph 就会非常有价值。

**一句话理解：LangGraph 帮助我们把复杂的 AI 任务组织成一个可执行、可控制的工作流。**

## 1.5 为什么不直接使用 Python 基础的语法完成呢？

Python 本身完全可以实现复杂流程。

RAG 流程：检索（知识图谱/向量库/myql）--->增强生成(调用大模型)---->给到用户

# 例如：

第一步：判断用户的问题属于哪一类 # 例如：知识类问题，或者需要查询业务数据库的问题 question_type = classify(question) # 第二步：根据问题类型，选择不同的数据获取方式 if question_type == "knowledge": # 如果是知识类问题，就从知识库中检索相关资料 context = retrieve(question) else: # 如果是业务类问题，就查询数据库，获取真实的业务数据 context = query_database(question) # 第三步：检查获取到的信息是完整 # 如果信息不够准确、相关性不高，就尝试重新检索 while not is_good_enough(context): # 根据当前问题重新组织或优化查询问题 question = rewrite(question) # 使用优化后的问题，再次从知识库中检索相关信息 context = retrieve(question) # 第四步：将获取到的信息交给大模型，生成最终回答 answer = generate(context)

这段代码本身并没有问题。但随着项目变复杂，我们还需要考虑：

**1.5.1** 如何统一管理不同步骤之间的数据？

例如，第一步识别出用户要 查询考试时间，第二步 查询数据库，第三步生成回答。

每个步骤都需要用到前面步骤产生的数据。普通 Python 可能需要不断传递参数：

question_type = classify(question) data = query_database(question, question_type) result = check_data(data, question) answer = generate_answer(question, data, result)

步骤变多以后，参数可能越来越多，难以管理，容易传递错误，所以要花时间去检测，但是如果每个函数传递的参数统一

<!-- page: 5 -->
那就可以避免这种问题的出现了，此时 LangGraph 就提供了一个 状态管理机制 来解决这个问题。

LangGraph 可以通过一个 **共享的 State（状态）** 保存流程中需要的数据：

state = { "question": "计算机考试什么时候举行？", "question_type": "exam_date", "context": "", "answer": "" }

每个节点（暂时理解为函数）都可以读取状态中的数据，并更新自己负责的字段。可以把 State 理解为：整个工作流程 共享的一份数据记录。

### 1.5.2 如何追踪每个节点的执行情况？（了解）

假设用户发现答案不对，你需要排查问题出在哪里。是问题分类错了？数据库没查到数据？还是最后生成的回答有误？ 如果整个流程只是一大段代码，排查起来可能比较困难。使用 LangGraph，可以将每个处理步骤组织成独立的节点，并 结合运行日志、追踪工具（langsmith）等观察：

- 哪个节点执行了？

- 节点输入和输出是什么？

- 哪个步骤报错了？

- 为什么流程走到了这个分支？

简单说，就是让你更容易定位问题发生在哪一步。

注意：节点化本身不代表自动记录了所有细节，具体追踪能力取决于日志和监控配置。

# 2. 理解 LangGraph 的三个核心概念

面试：LangGraph 核心组件有那三个？

**2.1 LangGraph** 的基本组成

LangGraph 的核心思想可以概括为：

**State + Node（函数）+ Edge（边） = 可执行的工作流图**

State：流程中需要传递的数据。

<!-- page: 6 -->
Node：负责完成具体任务的节点。

Edge：决定节点之间的执行关系。

例如：

State ↓ 用户问题→ [分类节点] ↓ 条件边判断 ↙ ↘ [知识检索] [数据库查询] ↘ ↙ [生成答案]

图不仅描述有哪些任务，还描述任务之间的关系。

## 2.2 案例需求

我们要实现一个简化的 AI 学习助手。

系统需要：

- 接收用户问题。

- 判断问题类型。

- 知识问题进入知识检索节点。

- 教务问题进入数据库查询节点。

- 检查查询结果是否需要优化。

- 不满足要求时改写问题并重试。

- 满足要求后生成答案。

为了让示例能够独立运行，我们使用模拟数据和确定性的质量判断逻辑。后续可以将模拟节点替换成真实的大模型、向 量数据库和业务系统。

<!-- page: 7 -->
## 2.3 完整代码

安装依赖：

pip install -U langgraph

第一次见到是内存记忆管理

## 完整代码：

|# 导入TypedDict，用于定义State 中各个字段的名称和数据类型
from typing import TypedDict
# 导入LangGraph 的核心组件：
StateGraph：用于创建工作流图|
|---|
|# START：表示工作流的入口
END：表示工作流的结束|
|from langgraph.graph import StateGraph, START, END|
|# ============================================================|
|# 1. 定义State：统一管理整个工作流中的共享数据|
|# ============================================================|
|class AgentState(TypedDict, total=False):
用户提出的问题|
|question: str|
|# 问题分类结果，例如academic [/ˌækəˈdemɪk/ 学术的]（课程相关）或knowledge（一般知识）|
|question_type: str|
|# 从知识库或数据库中获取的信息|
|context: str|
|# 最终生成的回答
answer: str|
|# 是否需要优化查询问题，True 表示需要重新查询|
|need_optimize: bool|
|# 已经重试的次数，用于控制循环|
|retry_count: int|
|# ============================================================|
|# 2. 定义节点：每个节点负责完成一项具体任务|
|# ============================================================|
|def classify_question(state: AgentState):|
|# 从当前State 中读取用户的问题|
|question = state["question"]
简单演示问题分类：|
|# 如果问题中包含“课程”或“考试”，就归类为课程相关问题|
|if "课程" in question or "考试" in question:|
|# 返回需要更新的State 字段
return {"question_type": "academic"}|
|# 其他问题归类为一般知识问题|
|return {"question_type": "knowledge"}|

<!-- page: 8 -->
|def retrieve_knowledge(state: AgentState):
知识检索节点：|
|---|
|# 实际项目中可以在这里调用向量数据库或知识库进行检索
# 此处直接返回固定文本，模拟检索结果
return {"context": "知识库：LangGraph 用图管理AI 任务流程。"}|
|def query_database(state: AgentState):|
|# 数据库查询节点：
实际项目中可以在这里查询教务系统或其他业务数据库|
|# 此处直接返回固定文本，模拟数据库查询结果|
|return {"context": "教务系统：本课程考试时间为11月15日。"}|
|def check_quality(state: AgentState):|
|# 质量检查节点：|
|# 从State 中读取当前的重试次数，如果还没有该字段，就默认为0|
|retry_count = state.get("retry_count", 0)
教学演示逻辑：|
|# 第一次检查时retry_count 为0，需要重试；|
|# 重试一次后retry_count 为1，不再需要重试|
|# 注意：这里是模拟判断，实际项目中可以根据检索结果的相关性、|
|# 完整性等指标，判断是否需要重新查询|
|return {"need_optimize": retry_count < 1}|
|def rewrite_question(state: AgentState):|
|# 查询结果不理想时，重新组织用户的问题|
|# 读取当前重试次数，默认为0|
|retry_count = state.get("retry_count", 0)|
|# 更新State 中的两个字段：|
|# 1. 在原问题后增加提示，让问题表达得更明确|
|# 2. 将重试次数加1|
|return {
"question": state["question"] + " 请提供更准确的信息",|
|"retry_count": retry_count + 1,
}|
|def generate_answer(state: AgentState):|
|# 根据前面检索或查询得到的context，生成最终回答|
|# 此处直接拼接文本进行演示；实际项目中可以调用大模型生成答案
return {"answer": f"根据查询结果：{state['context']}"}|
|# ============================================================
|
|# 3. 创建工作流图|
|# ============================================================|
|# 使用AgentState 指定整个工作流共享的数据结构|
|builder = StateGraph(AgentState)
#
初始化状态图|
|# 将各个处理函数注册为节点|
|# 第一个参数是节点名称，第二个参数是负责执行任务的函数|

<!-- page: 9 -->
|builder.add_node("classify", classify_question)
# 问题分类

|
|---|
|builder.add_node("retrieve", retrieve_knowledge)
# 知识库检索
builder.add_node("query_db", query_database)
# 数据库查询
builder.add_node("check", check_quality)
# 检查查询结果
builder.add_node("rewrite", rewrite_question)
# 改写问题
builder.add_node("generate", generate_answer)
# 生成最终回答
#此时所有的节点都添加到状态图中但是还没有组织这些节点先后顺序关系
要通过边来组织
#============================================================|
|
# 4. 设置工作流入口
============================================================|
|# 工作流启动后，首先执行classify 节点|
|# **add_edge(START, "classify") ——** 固定路由|
|builder.add_edge(START, "classify")
#============================================================|
|
# 5. 设置问题分类分支
============================================================
def route_by_type(state: AgentState):
根据classify 节点写入State 的question_type，
# 决定接下来执行哪个节点
if state["question_type"] == "knowledge":
return "go_retrieve"
# 一般知识问题，进入知识库检索节点
return "go_query_db"
课程相关问题，进入数据库查询节点|
|# 为classify 节点添加条件边
route_by_type 负责判断走哪条分支；
# 后面的字典将判断函数返回的结果映射到实际节点
builder.add_conditional_edges(
"classify",
**#**从这个节点出发也就是这个节点返回出来的值给到
函数route_by_type
route_by_type,
#根据route_by_type 函数的返回值，决定走到retrieve 还是query_db。
{
"go_retrieve": "retrieve", _#_ 返回_"retrieve" →_走_retrieve_ 节点_[_这个是节点的名字_]_
"go_query_db": "query_db", _#_ 返回_"query_db" →_走_query_db_ 节点
},|
|)
============================================================
# 6. 查询完成后，统一进入质量检查节点
============================================================|
|# 无论执行的是知识库检索，还是数据库查询，
# 查询完成后都进入check 节点检查结果
builder.add_edge("retrieve", "check")
add_edge只是注册边与顺序没关系|
|# 只要执行到query_db 节点，执行完之后就一定会走check 节点。
builder.add_edge("query_db", "check")
只要进入query_db节点就可以走check 节点|
|# ============================================================
# 7. 根据质量检查结果，决定重试还是生成答案
============================================================|
|9
def route_by_quality(state: AgentState):
# 读取check 节点写入State 的判断结果
if state["need_optimize"]:|

<!-- page: 10 -->
|return "go_rewrite"
结果还不理想，改写问题后重新查询|
|---|
|return "go_generate"
结果满足要求，生成最终答案|
|# 为check 节点添加条件边
builder.add_conditional_edges(
"check",
route_by_quality,
{
"go_rewrite": "rewrite",
"go_generate": "generate",
},
)
============================================================|
|# 8. 建立循环：问题改写后，重新进行分类
|
|# ============================================================
# rewrite 执行完毕后，回到classify 节点
# 重新分类，并再次选择知识库检索或数据库查询
builder.add_edge("rewrite", "classify")
============================================================|
|# 9. 设置工作流出口
============================================================|
|# generate 节点完成后，工作流结束
builder.add_edge("generate", END)|
|# ============================================================
# 10. 编译并执行工作流
============================================================
# compile() 将图结构编译成可以执行的工作流
graph = builder.compile()
# invoke() 启动工作流，并传入初始State
初始状态中只提供用户问题和初始重试次数；
# 其他字段会在执行过程中由各个节点逐步补充
result = graph.invoke(
{
"question": "这门课程什么时候考试？",
"retry_count": 0,
}
)
从执行结束后的State 中读取最终答案和重试次数|
|print(result["answer"])|
|print("重试次数：", result["retry_count"])|

<!-- page: 11 -->

start classify
条件边 条件边
retrieve query_db
循环边
check
generate
rewrite
end

# 根据代码画出上面的流程

预期输出：

根据查询结果：教务系统，本课程考试时间为 11 月 15 日。

重试次数：1

注意：这里的检索、质量检查和答案生成均为教学模拟，并未真正连接数据库或调用大模型。

<!-- page: 12 -->

LangGraph状态图
Node（节点：执行具体任务）
classify.
问题分类
条件边 条件边 Edge（边：控制执行流转）
固定边
query_db数据库查询 知识库检索retrieve Oabpa ppe
固定边 循环边 固定边 循环边
rewriteclassify
check
质量检查
条件边
add_conditional_edges()
条件边 条件边
rewrite generate
改写问题 生成回答
读取 读取 写入 更新 读取 写入 写入 写入 读取 读取
State（共享状态）
question_type:问题类型 question：用户问题 retry_count:重试次数 context:检素索结果 need_optimize：是否优化 answer:最终答案

# 3. 进一步理解 LangGraph

## 3.1 LangGraph 能解决什么问题？（面试问题）

### 3.1.1 流程组织

将复杂任务拆分成明确的节点，避免所有逻辑集中在一个大函数中。

### 3.1.2 状态管理

通过统一的 State 结构组织不同节点之间的数据传递。

### 3.1.3 条件路由

条件路由可以产生条件边

可以根据分类结果、业务规则或模型判断选择不同执行路径。

### 3.1.4 循环与重试

产生循环边

支持将流程连接成循环，并根据条件决定何时继续或退出。

<!-- page: 13 -->
## 3.2 State 、 Checkpointer 和记忆的区别

这三个概念在实际开发中容易混淆。

**State：** 当前执行流程的数据，一般是我们自己定义好的数据

**Checkpointer：** 保存图执行过程中的状态快照，以便后续继续执行、恢复或检查。

**对话记忆：前面的 langchain 中的状态数据有 messages[ HumanMessages，AIMessages，ToolMessages]**

让应用在不同轮次的交互中利用历史消息或提炼后的用户信息。

例如，学生今天询问考试时间，明天又询问复习计划。

如果希望系统能够利用昨天的对话，需要进一步设计对话历史、存储方式和记忆检索策略，而不能仅依赖一个普通的 State 定义。

### 3.2.1 如何处理中断、恢复与人工审批？

开始
AI收集报名信息
检查报名信息是否完整
生成审批申请
人工审批interrupt
管理员输入审批结果
同意 拒绝
提交报名 拒绝报名
结束

同意 拒绝 提交报名 拒绝报名 结束 中断恢复：比如一个任务需要 1 小时执行到 30 分钟的时候出现异常中断了，需求是重新执行的时候要从之前的中断之

<!-- page: 14 -->
前的最后一个成功点的基础上继续执行，而不是从 0 开始

人工审批 ：一个任务执行到中途的某个环节需要人工审批，人工审批之后才能继续后续的任务。

比如:生成文章而且可以发布的一个 Agent , 根据主题生成文章---->自己做一遍质量检查

---->现在生成叫做草稿，这个草稿内容需要人工审批---->人工审批通过之后--->继续发布任务

假设 AI 学习助手不只是查询考试时间，还可以帮用户报名考试。用户点击“报名”后，系统可能需要先让用户确认，再真 正提交报名。

流程就会变成：

- AI 收集报名信息。

- 系统检查信息是否完整。

- 暂停流程，等待用户(管理员)确认。

- 管理员确认后，继续提交报名。

如果涉及退款、转账等高风险操作，也可能需要人工审核，LangGraph 支持通过中断机制暂停执行，并在满足条件后恢 复流程，这就像办事办到需要签字的环节时，先停下来等人确认，确认之后再继续办理。

### 3.2.2 如何保存执行状态并在之后继续运行？

假设 AI 已经完成了报名信息收集，但需要等用户第二天审批，如果程序关闭了，第二天重新启动时，系统还需要知道：

- 用户之前填写了什么？

- 已经执行到了哪一步？

- 是否已经审批？

- 接下来应该执行什么？

LangGraph 可以配合 Checkpointer（检查点机制）保存特定会话的图状态，在正确配置持久化存储和会话标识后，支持 之后恢复执行。

需要注意：State 是运行流程中的状态数据，Checkpointer 则负责保存检查点；它们不是一回事。恢复执行也不意味着所 有外部操作都会自动回滚或重做，因此实际业务还需要考虑重复提交等问题。

其实上中断恢复在 langchain 中讲过类似的代码

<!-- page: 15 -->
### 3.2.3 人工审批代码案例

## 把状态数据缓存到 mysql 中

|import pymysql
from contextlib import contextmanager|
|---|
|from typing import Iterator, TypedDict|
|from pymysql.cursors import DictCursor|
|from langgraph.graph import StateGraph, START, END|
|from langgraph.types import interrupt, Command|
|from langgraph.checkpoint.mysql import base as mysql_base|
|from langgraph.checkpoint.mysql.pymysql import PyMySQLSaver|
|# ============================================================
# 1. MySQL 数据库配置
|
|# ============================================================
DB_URI = "mysql://root:1234@127.0.0.1:3306/langgraph_demo"
# 与现有MySQL 检查点表的排序规则保持一致
TARGET_COLLATION = "utf8mb4_unicode_ci"|
|# ============================================================|
|# 2. 兼容MySQL 8.4 的排序规则问题|
|# ============================================================|
|patched_select_sql = mysql_base.SELECT_SQL.replace(
"channel VARCHAR(150) CHARACTER SET utf8mb4 PATH '$'",
(
"channel VARCHAR(150) CHARACTER SET utf8mb4 "
f"COLLATE {TARGET_COLLATION} PATH '$'"
),|
|)
if patched_select_sql == mysql_base.SELECT_SQL:
raise RuntimeError(
"没有找到需要修改的SQL 片段，请检查" "langgraph-checkpoint-mysql 版本。"
)|
|from typing import Generator
from contextlib import contextmanager|
|class CompatiblePyMySQLSaver(PyMySQLSaver):|
|@staticmethod
def _select_sql(where: str) -> str:
return patched_select_sql.replace("{WHERE}", where)|
|@classmethod|
|15
@contextmanager
def from_conn_string(
cls, conn_string: str
) -> Generator["CompatiblePyMySQLSaver", None, None]:
with pymysql.connect(
**cls.parse_conn_string(conn_string), autocommit=True
) as conn:|

<!-- page: 16 -->
with conn.cursor(DictCursor) as cur:

cur.execute(f"SET SESSION collation_connection = '{TARGET_COLLATION}'") yield cls(conn)

============================================================ # 3. 定义 State # ============================================================ class ArticleState(TypedDict, total=False): # 文章信息 topic: str # 文章主题 article: str # 文章内容 # 审批信息 approval_status: str # 审批状态 approval_comment: str # 审批意见 # 工作流状态 status: str # ============================================================ # 4. 定义 Node # ============================================================ def generate_article(state: ArticleState): """ AI 生成文章。 当前使用模拟数据，实际项目中可以替换成大模型调用。 """ topic = state["topic"] article = f""" # {topic} 这是一篇关于{topic}的文章。 本文将从背景、现状和未来发展三个方面进行分析。 ## 一、背景 {topic}正在受到越来越多的关注。 ## 二、现状 随着技术不断发展，相关应用场景也在不断扩大。 ## 三、未来发展 未来，{topic}将拥有更多的发展机会。 """ print("\n========== 文章生成完成 ==========") print(article) return { "article": article, "approval_status": "待审批", # 要么拒绝要么通过 "approval_comment": "", "status": "等待人工审批", # 工作流的状态 } def human_review(state: ArticleState): """ 人工审批节点。

<!-- page: 17 -->
interrupt() 暂停工作流， 等待管理员提交审批结果和审批意见。 """ print("\n========== 等待人工审批 ==========") # 暂停工作流，向外部返回待审批信息 # 执行到这里的时候工作流不能继续 使用 interrupt 函数中断工作流 approval = interrupt( { # 下面的信息要给到审核人员去看的 "message": "文章已经生成，请管理员审批。", "article": state["article"], "approval_status": "待审批", "options": ["同意", "拒绝"], } ) # 恢复执行后，接收管理员传入的数据 result = approval["result"] comment = approval["comment"] print("\n========== 收到审批结果 ==========") print("审批结果：", result) print("审批意见：", comment) if result == "同意": return { "approval_status": "已同意", "approval_comment": comment, "status": "审批通过", } else: return { "approval_status": "已拒绝", "approval_comment": comment, "status": "审批拒绝", } def publish_article(state: ArticleState): """ 发布文章节点。 实际项目中可以调用公众号或网站发布接口。 """ print("\n========== 发布文章 ==========") print(state["article"]) print("\n 文章发布成功！") return {"status": "已发布"} def reject_article(state: ArticleState): """ 拒绝发布节点。 """ print("\n========== 文章审核未通过 ==========") print("拒绝原因：", state["approval_comment"]) return {"status": "已驳回"}

<!-- page: 18 -->
|# ============================================================
# 5. 条件路由
|
|---|
|# ============================================================
def approval_router(state: ArticleState):
if state["approval_status"] == "已同意":
return "go_publish"
return "go_reject"|
|# ============================================================
# 6. 构建工作流
============================================================|
|builder = StateGraph(ArticleState)|
|# 注册节点|
|builder.add_node("generate", generate_article)|
|builder.add_node("review", human_review)|
|builder.add_node("publish", publish_article)|
|builder.add_node("reject", reject_article)|
|# 固定边|
|builder.add_edge(START, "generate")|
|builder.add_edge("generate", "review")
审批后的条件边|
|builder.add_conditional_edges(|
|"review", approval_router, {"go_publish": "publish", "go_reject": "reject"}
|
|)|
|builder.add_edge("publish", END)
builder.add_edge("reject", END)|
|# ============================================================
7. 主程序|
|# ============================================================|
|def main():
print("\n========== AI 文章审批系统==========")|
|# 每次操作都输入thread_id
其实就是之前说的会话id
# 恢复时必须使用启动时相同的thread_id
thread_id = input("请输入工作流thread_id：").strip()
if not thread_id:
print("thread_id 不能为空！")
return|
|# 配置会话的id
config = {"configurable": {"thread_id": thread_id}}
InMemorySaver|
|with CompatiblePyMySQLSaver.from_conn_string(DB_URI) as checkpointer:
# 初始化MySQL 检查点表
如果数据库中没有数据表就会自动创建
checkpointer.setup()
# 编译工作流
graph = builder.compile(checkpointer=checkpointer)
print("\n请选择操作：")
print("1. 创建文章并启动审批")|

<!-- page: 19 -->
print("2. 恢复工作流并进行人工审批") print("3. 查看当前工作流状态") # 目的是记录操作日志 要做什么操作 choice = input("\n 请输入操作编号：").strip() # ---------------------------------------------------# 操作 1：创建文章并启动工作流 # ---------------------------------------------------if choice == "1": topic = input("请输入文章主题：").strip() if not topic: print("文章主题不能为空！") return result = graph.invoke({"topic": topic}, config=config) print("\n========== 工作流执行结果 ==========") print(result) print("\n 工作流已暂停，等待管理员审批。") # ---------------------------------------------------# 操作 2：恢复工作流并进行人工审批 # ---------------------------------------------------elif choice == "2": # 先检查当前工作流状态 snapshot = graph.get_state(config) if not snapshot.next: print("\n 当前工作流没有待恢复的任务！") return if snapshot.values.get("approval_status") != "待审批": print("\n 当前工作流不处于待审批状态！") print("当前状态：", snapshot.values.get("approval_status")) return print("\n========== 管理员审批 ==========") print("待审批文章：") print(snapshot.values.get("article", "")) print("\n 请选择审批结果：") print("1. 同意") print("2. 拒绝") approval_choice = input("\n 请输入审批编号：").strip() if approval_choice == "1": approval_result = "同意" elif approval_choice == "2": approval_result = "拒绝" else: print("无效的审批编号！") return approval_comment = input("\n 请输入审批意见：").strip() if not approval_comment: print("审批意见不能为空！") return # 恢复工作流，将管理员输入传入 interrupt() result = graph.invoke( Command( resume={"result": approval_result, "comment": approval_comment}

<!-- page: 20 -->
), config=config, ) print("\n========== 审批完成 ==========") print("最终工作流状态：") print(result) # ---------------------------------------------------# 操作 3：查看当前工作流状态 # ---------------------------------------------------elif choice == "3": snapshot = graph.get_state(config) print("\n========== 当前工作流状态 ==========") print("\nState：") print(snapshot.values) print("\n 下一步执行节点：") print(snapshot.next) print("\n 审批状态：") print(snapshot.values.get("approval_status", "暂无")) print("\n 工作流是否暂停：") print(bool(snapshot.next)) else: print("无效的操作编号！")

if __name__ == "__main__": main()

# 4. 课堂作业

- **4.1** 课堂练习

请基于已有代码，完成以下任务。

## 练习一：增加一种问题类型

新增一种“规划问题”。

当用户询问“帮我制定一周学习计划”时，进入 planning 节点。

要求：

- 定义一个新的节点函数。

- 将节点注册到图中。

<!-- page: 21 -->
- 修改分类逻辑。

- 修改条件边的映射。

## 练习二：增加重试上限

将最大重试次数设置为 2 次。

要求：

- 使用 retry_count 记录次数。

- 超过限制后停止重试。

- 给出合理的失败提示或降级回答。

## 练习三：设计一个新的 Agent 流程

任选一个场景：

- AI 客服

- 智能学习助手

- 文档问答

- 企业报销助手

画出流程图，标记 State、Node、Edge，并说明每个节点负责什么。

## 4.2 总结

记住以下六点：

- LangGraph 用于组织和执行有状态的工作流。

- State 描述流程需要传递的数据。

- Node 负责执行具体任务。

- Edge 决定节点之间的执行关系。

- 条件边实现分支，循环边实现重复执行。

- compile() 构建可执行图，invoke() 启动一次图执行。

最终目标：不仅能够看懂 LangGraph 代码，还能够根据业务需求独立设计工作流。

<!-- page: 22 -->
**4.3 LangChain** 与 **LangGraph** 的区别（面试题）

对比 LangChain LangGraph 主要定位 AI 应用组件与集成 有状态工作流与 Agent 执行

典型用途模型调用、工具、检索、Prompt 多步骤任务、条件路由、循环 流程组织可通过代码或其他方式组合 通过节点和边显式定义图

状态管理取决于所使用的组件和应用设计通过 State 组织节点间的数据传递 持续执行需要结合相应机制 支持结合 Checkpointer 等能力

两者不是互相替代的关系，可以结合使用。

例如，LangChain 可以提供模型调用和检索组件，LangGraph 则负责安排它们在什么条件下执行。

# 5. LangChain 是什么（可以整理成面试题）？

可以将 LangChain 理解为构建大模型应用的一组组件和集成工具。

它可以帮助我们：

- 调用 OpenAI、DeepSeek 等模型。

- 组织 Prompt 和消息。

- 调用工具与外部 API。

- 接入检索器和向量数据库。

- 构建 RAG 应用。

### 例如：

from langchain_openai import ChatOpenAI model = ChatOpenAI( model="你的模型名称", api_key="你的 API 密钥", base_url="你的模型服务地址", ) response = model.invoke("什么是人工智能？") print(response.content)

这段代码展示的是模型调用过程。

<!-- page: 23 -->
注意：这里使用 OpenAI 兼容接口作为示例，具体参数取决于模型服务提供商。

**核心理解：LangChain 帮助我们构建 AI 应用的各个功能模块。**

# 6. LangSmith

不是用来“做功能”的，而是用来“看你做得对不对”的

## 6.1 它到底是干嘛的？

你可以把它理解成： **AI 系统的“监控 + 调试平台”**

## 6.2 它解决什么问题？

当你用：

- LangChain

- LangGraph

- RAG

- Agent

你一定会遇到�问题：

- � 为什么这个回答是错的？

- � 是 Prompt 问题？还是检索问题？

- � 到底走了哪条流程？

- � 哪一步变差了？

### � LangSmith 专门解决这些问题

## 6.3 它能做什么

- 可以看到完整链路：

用户问题

- → Prompt

- → LLM 调用

→检索内容

→最终答案

- 就像： **AI 版“调用链日志”**

<!-- page: 24 -->
### 6.3.1 调试（ Debug ）

你可以看到：

- 每一步输入是什么

- 每一步输出是什么

- Prompt 长什么样

- 模型返回了啥

### � 哪一步错，一眼就知道

### 6.3.2 评估（ Evaluation ）

� 你可以：

- 对比不同 Prompt 效果

- 批量测试问题

- 自动打分

- 这个非常适合： **做产品优化**

## 6.4 结合刚刚那个案例（重点）

你的流程是：分类 → 检索 → 判断 → 改写 → 再检索 → 生成答案

### 6.4.1 � 没有 LangSmith

❌ 你只看到：print(answer)

� 完全不知道中间发生了什么

### 6.4.2 � 有 LangSmith

可以看到�

[分类节点]

输入：用户问题

输出：knowledge

<!-- page: 25 -->
# [检索节点]

返回：3 条文档

[质量检查]

结果：不合格

[改写问题]

新问题：xxx

[再次检索]

返回：更好的内容

[最终生成]

## � 整个流程透明化
