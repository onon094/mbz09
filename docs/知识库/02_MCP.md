<!-- page: 1 -->
# 1. MCP 的概念

## 1.1 MCP 出现

MCP 的全称是 **Model Context Protocol** ，中文译为 模型上下文协议 。

它是由 Anthropic 于 2024 年 11 月提出的一种 开放标准 ，旨在为 AI 应用（尤其是大语言模型）与外部数据源、工具及 系统之间提供统一的连接方式。

MCP：Model Context Protocol

一句话：MCP 是一套让AI 标准化访问外部能力的协议。

MCP 的核心目标是“把外部能力以一种Agent 可理解、可发现、可调用的方式暴露出来”。

MCP 的价值是把复杂接口隔离在Agent 之外。

MCP：提供统一规则协议是 实现这个目标的关键条件。

# 2. 实战代码案例

目标实现：用户→Agent →LLM →MCP Client →MCP Server →数据/工具→返回答案

功能：用户可以问：

1. “查询我的学习情况”

2. “计算我的课程完成率”

3. “帮我创建学习任务”

4. “根据我的情况制定学习计划”

<!-- page: 2 -->
## 2.1 技术栈

全部Python：

- MCP Server

- MCP Client

- Agent

- SQLite 数据库

- OpenAI API（可替换）

项目结构：

ai-mcp-agent-demo

├── server.py # MCP Server 在服务端封装了函数工具可理解、可发现、可调用 ├── database.py # 数据库 ├── agent.py # Agent 在内部可以使用 MCP client 调用服务端 ├── requirements.txt # 依赖信息 └── student.db # SqlLite

运行链路：

用户 ↓ agent.py ↓ MCP Client ↓ server.py ↓

SQLite

## 2.2 安装依赖

创建：requirements.txt

mcp[cli]<2 openai python-dotenv

安装：pip install -r requirements.txt

<!-- page: 3 -->
## 2.3 数据库

database.py import sqlite3 DB = "student.db" def init_db(): conn = sqlite3.connect(DB) cursor = conn.cursor() cursor.execute(""" CREATE TABLE IF NOT EXISTS students( id TEXT PRIMARY KEY, name TEXT, completed INTEGER, total INTEGER ) """) cursor.execute(""" CREATE TABLE IF NOT EXISTS tasks( id INTEGER PRIMARY KEY AUTOINCREMENT, student_id TEXT, task TEXT ) """) cursor.execute(""" INSERT OR IGNORE INTO students VALUES( '1001', '张三', 12, 30 ) """) conn.commit() conn.close() def get_student(student_id): conn = sqlite3.connect(DB) cursor = conn.cursor() cursor.execute( """ SELECT * FROM students WHERE id=? """, (student_id,), ) row = cursor.fetchone() conn.close() if row: return {"id": row[0], "name": row[1], "completed": row[2], "total": row[3]} return None def add_task(student_id, task): conn = sqlite3.connect(DB) cursor = conn.cursor() cursor.execute( """ INSERT INTO tasks ( student_id, task ) VALUES(?,?)

<!-- page: 4 -->
""", (student_id, task), ) conn.commit() conn.close()

## 2.4 MCP Server

server.py

""" AI Learning MCP Server 功能： 1. Resource：提供学生信息查询能力 2. Tool：提供学习进度计算能力 3. Tool：提供创建学习任务能力 4. Prompt：提供学习计划生成模板 运行： python server.py 启动后，该程序会作为 MCP Server 等待 Agent 通过 MCP Client 调用。 """ # MCP 核心类 # FastMCP 帮助我们快速创建一个 MCP Server from mcp.server.fastmcp import FastMCP # 导入数据库模块 # 这里模拟真实企业中的数据库访问层 # 实际项目可以替换成 MySQL、PostgreSQL 等 import database

================================================== # 初始化数据库 # ================================================== # 程序启动时： # 1. 创建数据表 # 2. 插入初始化数据 # 实际企业项目中：这里通常是连接数据库连接池 database.init_db() # ================================================== # 创建 MCP Server # ================================================== # 创建一个 MCP 服务实例 # 参数："Learning MCP Server" # 是这个服务的名称 # Agent 连接后，可以看到这个 Server 提供的能力 mcp = FastMCP("Learning MCP Server")

================================================== # Resource # 查询学生信息 # ================================================== # Resource 的作用：给 AI 提供上下文数据 # 特点： # - 主要用于读取信息 # - 不产生业务副作用 # 类似传统接口中的： GET /student/{id} # MCP Resource 格式：student://1001 # 类似文件路径或者 URL @mcp.resource("student://{student_id}") def student_info(student_id: str): """

<!-- page: 5 -->
查询学生信息 Resource 当 AI 需要了解学生情况时： 例如,用户： "分析一下我的学习情况" AI 可以读取：student://1001 参数： student_id: 学生编号 返回：学生基本信息 """ # 调用数据库查询学生信息 return database.get_student(student_id)

================================================== # Tool # 计算课程完成率 # ================================================== # Tool 的作用：让 AI 执行某个动作 # 类似： API 接口 # 例如用户： # "我完成 30 节课，总共 100 节，完成率是多少？" # AI 发现： calculate_progress # 然后自动调用 @mcp.tool() def calculate_progress(completed: int, total: int): """ 计算课程完成率 Tool 参数： completed: 已完成课程数量 total: 总课程数量 返回： { "progress":40 } 注意： Tool 可能被 AI 主动调用。 不是普通 Python 函数调用。 """ # 防止除零错误 if total <= 0: return {"error": "课程总数必须大于 0"} # 计算百分比 progress = round(completed / total * 100, 2) return {"progress": progress} # ================================================== # Tool # 创建学习任务 # ================================================== # 这个 Tool 模拟真实业务操作 # 例如：用户： # "帮我创建一个学习 Python 的任务" # AI 调用： create_task # Server 执行： # 保存数据库 @mcp.tool() def create_task(student_id: str, task: str): """ 创建学习任务 Tool 参数： student_id: 学生编号 task: 任务内容 返回： {

<!-- page: 6 -->
"status":"success" } 企业场景： 这里可以替换为： - 创建订单 - 发送通知 - 创建审批流程 """ # 调用业务层 # 保存任务 database.add_task(student_id, task) return {"status": "success"} # ================================================== # Prompt # 学习计划生成模板 # ================================================== # Prompt 不是执行动作 # 它的作用：给 LLM 提供标准化提示模板 # 类似：企业里的提示词模板库 @mcp.prompt() def study_plan(name, progress): """ 学习计划 Prompt 模板 输入： name: 学生姓名 progress: 当前学习完成率 输出： 一段标准 Prompt 提供给 LLM 生成学习计划 """ return f""" 你是一名专业 AI 学习导师。 学生姓名： {name} 当前课程完成率： {progress}% 请制定未来 7 天学习计划。 要求： 1. 分析当前学习情况 2. 制定每天学习任务 3. 指出需要加强的知识点 4. 给出学习建议 """

================================================== # 启动 MCP Server # ================================================== # Python 直接运行该文件时执行 if __name__ == "__main__": print("Learning MCP Server Started...") # 启动 MCP 服务 # 启动后： # MCP Client # | # | # MCP Server # 可以进行通信 mcp.run()

<!-- page: 7 -->
## 2.5 Agent

这里我们实现一个简单Agent。

Agent.py

""" AI Learning Agent 功能： 1. 启动 MCP Server 2. 创建 MCP Client 3. 连接 MCP Server 4. 获取 MCP Server 提供的工具 5. 根据用户输入调用对应工具 运行方式： python agent.py 调用流程： 用户 ↓ Agent ↓ MCP Client ↓ MCP Server ↓ Tool 执行 ↓ 返回结果 """ # Python 异步编程库 # MCP 通信采用异步方式，因此需要使用 asyncio import asyncio # MCP 客户端会话对象 # ClientSession 负责： # 1. 与 MCP Server 建立通信 # 2. 发送请求 # 3. 接收 Server 返回的数据 from mcp import ClientSession """ MCP stdio 通信客户端 stdio 表示标准输入输出通信方式 当前案例中： Agent 通过启动本地 Python 进程的方式连接 server.py 即： agent.py | | ↓ server.py """ from mcp.client.stdio import stdio_client, StdioServerParameters """ OpenAI 客户端 当前代码中暂未使用 在完整 Agent 中： 用户问题 | ↓ LLM | ↓

<!-- page: 8 -->
自动选择 MCP Tool 这里预留，后续可以接入大模型 """ from openai import OpenAI # 创建 OpenAI 客户端对象 # 后续接入 GPT 模型时使用 client = OpenAI() # ===================================================== # Agent 主函数 # ===================================================== async def main(): # ================================================= # 配置 MCP Server 启动参数 # ================================================= # 告诉 MCP Client：如何启动需要连接的 MCP Server # command: 启动命令 # args: 启动参数 # 当前表示： python server.py # 启动 MCP Server server_params = StdioServerParameters( command="python", args=["server.py"] ) # 这里相当于启动了服务端 # ================================================= # 创建 stdio 通信连接 # ================================================= # stdio_client 负责： # 1. 启动 MCP Server # 2. 建立通信连接创建输入输出通道 # read: 用于读取 Server 返回的数据 # write: 用于向 Server 发送请求 # 客户端与 server 建立连接通道 async with stdio_client(server_params) as ( read, write, ): # ================================================= # 创建 MCP Session # ================================================= # Session 代表一次 MCP 通信会话 # 后续所有操作：都通过 session 完成 async with ClientSession(read, write) as session: # 建立会话 # ================================================= # 初始化 MCP 连接 # ================================================= # MCP 通信第一步： Client 向 Server 发送 initialize 请求 # 双方交换： # - 协议版本 # - 支持能力 # - Server 信息 # 客户端（Agent）向服务端（MCP Server）打个招呼，说：你好，我是谁、我支持什么、你支持什么？咱们能怎么合作？ await session.initialize() # ================================================= # 获取 MCP Server 提供的工具列表 # ================================================= # Client 向 Server 询问： "你有哪些 Tool 可以使用？" # Server 返回： calculate_progress # create_task tools = await session.list_tools() # 发现 MCP Server 提供的所有 Tool(能力) # 发现 MCP Server 提供的资源 resources = await session.list_resource_templates() # 现成的提示词模板 prompts = await session.list_prompts() # 发现 MCP Server 提供的提示词 print("MCP Tools:") # 遍历打印 Server 提供的所有 Tool for t in tools.tools: print(t.name)

<!-- page: 9 -->
print("MCP resources:") # 遍历打印 Server 提供的所有 Tool for r in resources: print(r) print("MCP prompts:") # 遍历打印 Server 提供的所有 Tool for p in prompts: print(p) # ================================================= # 获取用户输入 # ================================================= question = input("\n 请输入问题:") # ================================================= # Agent 决策逻辑 # ================================================= # 当前为了演示简单：使用关键词判断用户意图 # 真实 Agent 流程： # 用户问题 # | # ↓ # LLM 分析 # | # ↓ # 自动选择对应 Tool # 当前代码使用 if 模拟 LLM 决策 # ================================================= # 调用计算进度 Tool # ================================================= if "进度" in question: # 调用 MCP Server 中的 Tool # 对应 server.py： # @mcp.tool() # def calculate_progress() result = await session.call_tool( "calculate_progress", {"completed": 12, "total": 30} ) print(result) # ================================================= # 调用创建任务 Tool # ================================================= elif "任务" in question: # 调用 MCP Server 中的 create_task 工具 result = await session.call_tool( "create_task", {"student_id": "1001", "task": "学习 MCP"} ) print(result) # ================================================= # 无法匹配用户需求 # ================================================= else: print("暂时无法处理")

===================================================== # Python 程序入口 # ===================================================== if __name__ == "__main__": # 启动异步任务 asyncio.run(main())

## 2.6 运行

先启动Agent：python agent.py

输出：MCP Tools:

<!-- page: 10 -->
calculate_progress create_task 输入：我的课程进度是多少？ 返回：progress:40 输入：帮我创建一个学习任务 返回：status:success **2.7 当前 demo 现阶段能力** 现在这个版本更准确地说：MCP Client Demo 或者：规则驱动Agent + MCP 它的价值是：生先理解MCP 通信机制。 下一步升级应该改 agent.py： 把：if "进度" in question: 替换成： 用户问题 ↓ 发送给 LLM ↓ 把 MCP tools 描述告诉 LLM ↓ LLM 返回： 我要调用 LLM 参数： { completed:12, total:30 } ↓ MCP Client 执行 Tool ↓ 结果交给 LLM ↓ GPT 回答用户 这一步完成后，才是真正意义上的： **LLM Agent + MCP。**

<!-- page: 11 -->
# 3. MCP 核心架构（面试题）

## 3.1 四个角色

- 3.1.1 MCP Host

例如：

- Claude Desktop 桌面应用

- ChatGPT

职责：

管理用户交互 调用 LLM 管理 MCP Client

### 3.1.2 MCP Client

作用：连接 MCP Server

通信协议处理

类比：电话

### 3.1.3 MCP Server

开发者提供，负责暴露：

Tool Resource Prompt

类比：能力中心

## 3.2 完整结构

用户 | MCP Host | MCP Client |

<!-- page: 12 -->
| |

MCP Server MCP Server |

数据库 API 文件系统

# 4. MCP Host 的理解

严格来说MCP Host 是一个比Agent 更大的范围。比如我们的大健康问答助手这个项目，这个项目里 面包括了很多Agent 而这些Agent 可能要找到MPC client --->MCP Server

MCP Host 是“住着Agent 的房子”，MCP Client 是“房子里的电话”，MCP Server 是“外面的服 务商”

# 5. MCP 三大核心能力(面试)

## 5.1 Tool

类似：API 接口。

例如：create_order()

send_email() calculate_score()

例如：

创建订单 删除数据 发送消息 **5.2 Resource**

给AI 提供数据。

例如：

student://10001 customer://8888

特点：只读。

<!-- page: 13 -->
## 5.3 Prompt

提供标准提示模板。

例如：生成学习计划

生成销售报告 生成总结

## 5.4 三者区别

类型 作用 类比 Tool 执行动作POST Resource 提供数据GET Prompt 提供模板Prompt 工程

记忆：

Tool 负责干活 Resource 负责提供资料 Prompt 负责指导思考

# 6. MCP 调用流程

重点：AI 为什么会自动调用工具？

## 6.1 Step1 建立连接

Client ↓ Server **6.2** 建立会话

## 6.3 Step2 initialize

交换信息：Server：我是学习助手

支持：Tool Resource Prompt **6.4 Step3 能力发现**

Client 请求：

tools/list

Server 返回：

[

<!-- page: 14 -->
{ "name":"calculate_progress", "description":"计算课程完成率" } ] **6.5 Step4 调用工具** 例如：我完成 30%，总课程 100 节

# 7. 从Demo 到企业系统

## 7.1 企业架构

Agent | MCP | Business Service 业务处理流程

|

DB API ERP

# 8. MCP 部署方式（了解）

**stdio：MCP Client 和MCP Server 在本地通过标准输入输出进行通信。**

**HTTP：MCP Client 和MCP Server 通过网络进行通信。**

<!-- page: 15 -->
## 8.1 Stdio

创建
标准输出接口
监听子进程输出 stout
父进程 子进程
标准输入接口
stin
写入数据到子进程
监听父进程输入
client server

Claude（MCP Client）

|
| stdin / stdout
|

本地MCP Server

| | 本地文件

##### 它的工作过程：

1. 用户在Claude 中提出需求，例如：读取某个文件。

2. Claude 启动本地MCP Server。

3. Claude 通过标准输入（stdin）向MCP Server 发送请求。

4. MCP Server 处理请求。

5. MCP Server 通过标准输出（stdout）返回结果。

6. Claude 获取结果并展示给用户。

##### 特点：

1. MCP Server 通常运行在本地。

2. 不需要单独部署HTTP 服务。

3. Client 通常负责启动和管理Server 进程。

4. 适合本地工具集成。

典型场景：

1. 本地文件助手。

<!-- page: 16 -->
2. IDE 插件。

3. 本地数据库查询。

4. 本地代码分析工具。

## 8.2 HTTP

例如，发了一个面向大学生的AI Agent 平台，希望多个用户都能使用同一个MCP 服务。

|</》纯文本|
|---|
|用户|
|Agent服务|
|1 HTTP|
|MCP Server|
|业务系统|

它的工作过程：

1. 用户向Agent 服务发送请求。

2. Agent 分析用户意图，判断是否需要调用工具。

3. Agent 通过HTTP 向MCP Server 发起请求。

4. MCP Server 调用底层业务系统。

5. 业务系统返回处理结果。

6. MCP Server 将结果返回给Agent。

7. Agent 整理结果并回复用户。

##### 特点：

1. MCP Server 可以独立部署在服务器上。

2. Client 和Server 可以运行在不同机器上。

3. 多个Agent 可以连接同一个MCP Server。

进行请求和响应，也支持流式通信。

4. 更适合远程访问和生产环境。

补充：现在MCP 的HTTP 传输主要使用 **Streamable HTTP** ，它支持通过HTTP 进行请求和响应，也支持流式通信。

# 9. MCP 工程设计规范

<!-- page: 17 -->
## 9.1 Tool 设计原则

原则1: 一个Tool 只做一件事。

错误：manage_user()

正确：

create_user() update_user() delete_user()

##### 原则2:名称使用动作推荐

get_xxx create_xxx calculate_xxx send_xxx

##### 原则3:描述必须明确

错误：处理用户

正确：查询学生当前课程完成情况

# 10. MCP 的访问权限问题

MCP 暴露的工具或者资源是不是所有人都可以去访问的？ 可能要权限控制。和之前访问fastapi 接口的思想是一样的要鉴 权，之前使用jwt 实现鉴权。 MCP 提供的工具的权限如何控制,了解概念 **OAuth**

## 10.1 HTTP：远程权限管理

ResourceOwner Client Authorization Server Resource Server
1.AuthorizationRequest
2.Authorization Grant
3.AuthorizationGrant
4.Access Token
5.Access Token
6.ProtectedResource
ResourceOwner Client Authorization Server
Resource Server

Resource Server

<!-- page: 18 -->
- 如： **Resource Owner** （资源所有者） ： 你 （你拥有微信头像、昵称等数据）。

- **Client** （客户端） ： 第三方小说 **App** （掌阅） （它想获取你的头像和昵称来创建账号）。

- **Authorization Server** （授权服务器） ： 微信授权中心 （负责弹出“是否允许授权”的页面，并发放令牌）。

- **Resource Server** （资源服务器） ： 微信用户信息 **API** 服务器 （存储着你的头像和昵称的真实数据库）。

- 用户可以通过登录系统进行身份认证。

- 使用OAuth 2.1 等机制传递访问令牌。

- MCP Server 验证令牌和权限范围。

- 适合多用户、多租户、企业级应用。

# 11. 作业

## 11.1 基础

扩展学习助手新增：

Tool：

- 查询成绩

- 删除任务

Resource：

- 课程信息

## 11.2 进阶

连接：SQLite

实现：学生表 课程表 任务表

## 11.3 挑战

设计：企业AI 助手MCP

功能：

- 查询客户

- 创建订单

- 发送通知

<!-- page: 19 -->
