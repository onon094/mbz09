<!-- page: 1 -->
# 1. Agent 到底是什么

需求：“帮我查一下今天北京的天气，如果下雨，提醒我带伞；如果不下雨，就告诉我不用带伞。”

“如果我们现在让大模型完成这个需求，它需要做什么？”

在大模型不去查询天气的情况是无法完成任务的。因为单纯的大模型只是能生成内容，而且是基于概率 生成的。 “那大模型自己知道今天北京的实时天气吗？” 内部做了工具调用。

于是我们给它一个工具：

weather_tool("北京") 工具返回：

{ "temperature": 18, "weather": "小雨", "rain": true }

用户目标

↓ “北京今天需要带伞吗？” ↓ ┌──────────────┐ │ 大模型 │ 意图识别--->决定是否需要外部工具 │ Reasoning │ └──────┬──────┘ ↓ “我需要知道天气” 识别出来的意图 ↓ ┌──────────────┐ │Weather Tool │ 查询天气情况的工具 └──────┬──────┘ ↓ 获取天气信息 工具返回天气的信息 ↓ ┌───────────────┐ │工具调用结果反馈│ 工具是大模型调用的 返回的信息继续给到大模型 │ 小雨 / 18℃ │ └──────┬───────┘ ↓ ┌──────────────┐ │ 大模型 │ 根据工具返回的信息（环境反馈） │ 再次推理 │ └──────┬───────┘ ↓ “今天需要带伞” 把结果给到用户 ↓ 输出

<!-- page: 2 -->
“到这里，我们其实已经碰到了Agent 最核心的东西。”

不是因为我们调用了一个天气 API。

而是因为： 大模型根据目标判断自己需要什么信息→主动选择工具→获取环境反馈（调用工具返 回的结果）→根据反馈再次决策（再次推理）→最终完成目标。

所以 Agent 的本质不是简单地调用大模型，而是利用大模型进行决策，通过工具与外部环境交互，并 根据环境反馈不断调整行动，最终完成目标。

可以抽象成：

## 1.1 整个流程串起来

我们用一个完整例子：

用户： “帮我查北京今天的天气，如果下雨提醒我带伞。”

Goal

用户想知道北京今天是否需要带伞

↓

Perception（环境感知） 意图识别因为用户输入内容到大模型（这个内容相对大模型来说是外部来的信息）

目前已知：北京，时间

目前未知：北京今天的实际天气

↓

Reasoning（推理与决策）

要判断是否需要带伞，需要先获取天气信息 发现需要调用工具才可以实现 ↓

Action（行动） 调用工具 查询北京天气 ↓ Tool（工具）----> get_weather("北京") ↓ Environment（环境） ---> 调用工具得到环境信息(天气情况信息)

天气情况 ↓

Reasoning（推理与决策） 再次推理 小雨+ 80%降雨概率→建议带伞

↓

<!-- page: 3 -->
Action

回答用户

Reasoning /ˈriːzənɪŋ/

## 1.2 和普通 AI 的区别（重点！）

类型 能力 ChatGPT 只能聊天 Agent 能做事（查资料/ 调接口/ 执行任务） Workbuddy 和 codex 和 claude code 都属于 Agent

## 1.3 代码案例

#### ·创建虚拟环境

conda create -n langchain_env python=3.11 -y

conda activate langchain_env

安装 langchain 需要的依赖

这次的安装没有指定版本号，让 pip 工具自己去匹配版本。

pip install -U langchain langchain-core langchain-community langchain-openai langchain-google-genai python-dotenv requests

·本次我们的 demo 中要使用工具，工具的本质就是一个函数

在 Agent 中它如何知道一个函数要作为工具使用？此时就需要使用到注解（装饰器），就是使用 @tool 在函数上使用即可。

### 1.3.1 计算机

import os from dotenv import load_dotenv from langchain_openai import ChatOpenAI from langchain_core.tools import tool from langchain.agents import create_agent # ========================================== # 1. 加载环境变量 # ========================================== load_dotenv() api_key = os.getenv("DEEPSEEK_API_KEY") api_base = os.getenv("DEEPSEEK_API_BASE") # ========================================== # 2. 创建 DeepSeek # ========================================== llm = ChatOpenAI( model="deepseek-chat", api_key=api_key, base_url=api_base, temperature=0 )

========================================== # 3. 创建工具 # ========================================== @tool def calculator(a: float, b: float) -> float:

<!-- page: 4 -->
""" 计算两个数字的和。 """ return a + b

========================================== # 4. 创建 Agent # ========================================== agent = create_agent( model=llm, tools=[calculator], system_prompt=""" 你是一个计算助手。 当用户需要进行加法计算时， 请调用 calculator 工具。 """, ) # ========================================== # 5. 调用 Agent # ========================================== result = agent.invoke({"messages": [{"role": "user", "content": "帮我计算 100 + 200"}]}) # ========================================== # 6. 输出 # ========================================== for message in result["messages"]: print(message.type, ":", message.content)

human : 帮我计算 100 + 200 【人类的输入的内容】 ai : 【llm 推理决策--->要调用工具】 这一步 ai 不会反馈内容 tool : 300.0 【Action 调用工具得到 300】 ai : 100 + 200 = **300** 【大模型再次推理：根据工具返回的结果+人类输入的内容生成答案】

①human : 帮我计算 100 + 200 用户发给 Agent 的问题。对应你的代码：{"role": "user", "content": "帮我 计算 100 + 200"} ②ai : 这一行比较特殊。它表示：Agent 做出了一次响应。但为什么后面什么内容都没有？ 因为这一次 AI 的“响应”不是给用户看的文字，而是：决定调用哪个工具。 ③tool : 300.0 这就是：工具真正执行后的结果。 ④ai : 100 + 200 = **300**

这一行就是：LLM 拿到工具返回的 300.0 后，再次进行处理，生成最终给用户看的回答。

<!-- page: 5 -->
### 1.3.2 天气查询

https://wttr.in/

天气预报： 35.690000,139.690000
Light rain shower
19 °℃
← 9 km/h
10km
0.8mm
9月30日星期
早上 中午 傍晚 夜间
Light rain Light rain sho... Patchy rain ne... Patchyrain ne...
18 ° 19°℃ 19 °℃ 19
9-13km/h ← 9-14km/h ¥ 11-17 km/h ¥ 13-19km/h
km 10 km 10 km 10 km
2.1mm 80% 0.2 mm 0.1 mm 33% 0.0 mm 29%
10月01日星期四
早上 中午 傍晚 夜间
Patchy rain ne... Overcast Smoky haze Smoky haze
20 °℃ 21'C +24(26)C +23(25)
¥ 13-19km/h ￥ 14-20 km/h ← 5 km/h 个 9-14 km/h
10 km 10 km 10 km 7 km
## 0.0 mm 24% 0.0 mm 20% 0.0 mm 7% 0.0 mm %6
10月02日星期五
早上 中午 傍晚 夜间
Patchyrain ne... Light rain sho... Smokyhaze Overcast
20 °℃ 19 °℃ 19°℃ 18 °c
18-22 km/h < 18-20 km/h  12-13 km/h  12-16 km/h
10 km 10 km 10 km km
## 0.1 mm 31% 0.2 mm 35% 0.0 mm 20% 0.0 mm 19%
地点：水の宏场，西新宿二丁目，新宿区，東京都160-0023， 日本[35.6901916,139.6900375]
chuhin ☆ wttr.in30.608 ☆ weao8.559 ☆ pvphoon 1.520

###### import os

import requests from dotenv import load_dotenv from langchain_openai import ChatOpenAI from langchain_core.tools import tool from langchain.agents import create_agent

========================================== # 1. 环境变量 # ========================================== load_dotenv() api_key = os.getenv("DEEPSEEK_API_KEY") api_base = os.getenv("DEEPSEEK_API_BASE") # ========================================== # 2. LLM # ========================================== llm = ChatOpenAI( model="deepseek-chat", api_key=api_key, base_url=api_base, temperature=0 ) # ========================================== # 3. 天气 Tool # ========================================== @tool def get_weather(city: str) -> str: """ 查询指定城市当前天气。 """ url = f"https://wttr.in/" f"{city}?format=j1" response = requests.get(url, timeout=10) response.raise_for_status() data = response.json() current = data["current_condition"][0] temperature = current["temp_C"] weather = current["weatherDesc"][0]["value"]

3 610)

<!-- page: 6 -->
humidity = current["humidity"] return f""" 城市：{city} 温度：{temperature}°C 天气：{weather} 湿度：{humidity}% """ # ========================================== # 4. Agent # ========================================== agent = create_agent( model=llm, tools=[get_weather], system_prompt=""" 你是一个天气助手。 当用户询问天气时， 必须调用天气工具。 获取天气以后， 用中文给用户解释结果。 """, ) # ========================================== # 5. 执行 # ========================================== result = agent.invoke( {"messages": [{"role": "user", "content": "北京今天的天气怎么样？"}]} ) # ========================================== # 6. 最终回答 # ========================================== print(result["messages"][-1].content) (langchain_env）PsD:\projects\项自阶段VAgent>python.\o2_weather_agent.py 北京今天的天气情况如下： - **温度**： 27℃℃ - **天气**：烟霾（Smoky haze) - **湿度**： 39% 整体来说，北京今天气温比较舒适，在27°C左右，但空气中有烟霾，能见度和空气质量可能受到一定影响。湿度偏低（39%），体感会比较干燥。建议 外出时佩戴口罩，减少长时间户外活动，并注意多补水。 (langchain_env）PSD:\projects\项目阶段\Agent>

## 1.4 回顾 Agent 的概念

一个 Agent 可以推理决策---->调用工具（可以调用多个）--->根据工具返回的内容继续推理决策（观察） ----->可能再继续调用工具（Agent loop）

### 1.4.1 发邮件

·获取 qq 邮箱授权码地址：https://mail.qq.com/?utm_source=chatgpt.com

·右上角设置---->账号安全

<!-- page: 7 -->
##### 安全设置

辅助验证方式 静哥哥 当你绑定的手机无法使用时，可通过辅助验证方式验证你的身份，确保账号安全 1076186161@qq.com 需要先绑定手机号码后才可以绑定辅助验证方式前往绑定 账号设置 口绑定辅助邮箱 1绑定辅助手机 安全设置 独立密码 设备管理 设置独立密码后，进入邮箱需要输入独立密码验证，使用QQ邮箱更加安全 需要先绑定手机号码后才可以设置独立密码前往绑定 设置独立密码 文件夹区域加锁 “文件夹区域”是由“我的文件夹”、“代收邮箱”、“记事本”组成。加锁即对这几部分设置密码，以保护你的信息 需要先绑定手机号码后才可以设置文件夹区域加锁前往绑定 设置加锁密码 POP3/IMAP/SMTP/Exchange/CardDAV服务（未开启) 开启该服务即可在第三方邮件客户端收取QQ邮箱的邮件配置方法 需要先绑定手机号码后才可以开启服务前往绑定 开启服务

发邮件+function_call import os import smtplib import requests import json from email.mime.text import MIMEText from email.header import Header from email.utils import formataddr from langchain_openai import ChatOpenAI from langchain_core.messages import HumanMessage, ToolMessage from langchain_core.tools import tool

========================= # 1 LLM 配置 # ========================= llm = ChatOpenAI( model="deepseek-chat", # 模型名称 api_key=os.getenv("DEEPSEEK_API_KEY"), # 获取的 api_key base_url=os.getenv("DEEPSEEK_API_BASE"), # API 地址 temperature=0.7, # 模型温度 max_tokens=1000, # 最大输出长度 )

========================= # 2 天气工具 # ========================= @tool def get_location(city): """获取的是经纬度信息""" url = "https://geocoding-api.open-meteo.com/v1/search" params = {"name": city, "count": 1} resp = requests.get(url, params=params) data = resp.json() if "results" not in data: raise Exception(f"找不到城市: {city}") r = data["results"][0] return r["latitude"], r["longitude"]

3 610)

<!-- page: 8 -->
@tool def get_weather(city: str) -> str: """获取某个城市天气，比如：深圳、北京""" lat, lon = get_location(city) url = "https://api.open-meteo.com/v1/forecast" params = { "latitude": lat, "longitude": lon, "current_weather": True, } resp = requests.get(url, params=params) data = resp.json() weather = data["current_weather"] return f"{city}当前温度{weather['temperature']}℃，风速{weather['windspeed']}km/h" # 319564833@qq.com # etqdxgojjtvsbifc # ========================= # 4 邮件发送函数 # ========================= @tool def send_mail(content): """发邮件""" mail_host = "smtp.qq.com" # 帮我们发送邮件的服务器 mail_port = 465 # 发送邮件的端口 mail_user = "319564833@qq.com" # � 替换成你的 QQ 邮箱 # mail_pass = "sxxximwnyfnudgai" # � 不是密码！是授权码 mail_pass = "etqdxgojjtvsbifc" # � 不是密码！是授权码 sender = mail_user receivers = [ "1374332532@qq.com", "3211239335@qq.com", "723217924@qq.com", ] # � 可以多个 message = MIMEText(content, "plain", "utf-8") message["From"] = formataddr((str(Header("AI 助手", "utf-8")), sender)) message["To"] = formataddr((str(Header("用户", "utf-8")), receivers[0])) message["Subject"] = Header("AI 邮件通知", "utf-8") smtp = smtplib.SMTP_SSL(mail_host, mail_port) smtp.login(mail_user, mail_pass) smtp.sendmail(sender, receivers, message.as_string()) smtp.quit()

========================= # 3 绑定工具 大模型会 Action 阶段需要调用工具 # ========================= llm_with_tools = llm.bind_tools([get_weather, get_location, send_mail])

========================= # 5 核心 Agent 逻辑 # ========================= def chat(user_input): # 把信息封装一下 messages = [HumanMessage(content=user_input)] # 工具注册表 tools = { "get_weather": get_weather, "get_location": get_location, "send_mail": send_mail, } # 最多允许调用 5 轮工具 防止无限调用

<!-- page: 9 -->
for _ in range(5): # 1. 请求 LLM 调用大模型 response = llm_with_tools.invoke(messages) # 2. 保存 LLM 响应 messages.append(response) # 把大模型返回的内容追加到 messages 中 # 3. 如果没有工具调用，说明生成结束 if not response.tool_calls: return response # 4. 执行工具调用 for tool_call in response.tool_calls: tool_name = tool_call["name"] # 取得工具名称（Ai 推理之后返回来的） tool_args = tool_call["args"] # 取得工具参数（AI 推理之后返回过来的） # 根据工具名称找到对应工具 tool = tools.get(tool_name) if tool is None: result = f"不存在的工具：{tool_name}" else: try: result = tool.invoke(tool_args) except Exception as e: result = f"工具执行失败：{str(e)}" # 5. 将工具执行结果返回给 LLM messages.append( ToolMessage(content=str(result), tool_call_id=tool_call["id"]) ) raise Exception("Agent 超过最大工具调用次数")

========================= # 6 测试 # ========================= if __name__ == "__main__": print( chat( "我要发一封表白邮件，我是女生，对方是男生，我的性格比较腼腆，发件人渊博,发送的内容你帮我写好！之后直接调 用工具工具执行 " ) ) # 查询经纬度信息 # print(chat("帮我查询 shenzhen 的经纬度信息")) # print(chat("请帮我发送邮件，内容是：今天天气不错")) # postman 测试接口

# 2. Agent 核心组成

## 2.1 四大核心模块

①大脑（LLM）

>  决策中心

>  理解任务

②工具（Tools）

 调接口 / 查数据库 / 执行代码

<!-- page: 10 -->
- 例如：

- 天气 API

- 搜索引擎

### ③记忆（Memory）

- 短期记忆（上下文），比如可以直接在内存中记性

- 长期记忆,将对话记忆到 mysql ,redis 等等（本质就是持久化聊天记录）

### ④执行循环（Agent Loop）

驱动 Agent 反复进行“思考 → 调用工具 → 观察结果”的 行动过程 ，直到任务完成。这比单称“行动”更准确地描述了那个 动态的、迭代的环节。

# 3. Agent 是怎么工作核心流程

## 3.1 标准执行流程

用户提问 ↓ 大模型分析 ↓ 决定是否调用工具 ↓ 调用工具 ↓ 拿到结果 ↓ 整理输出

## 3.2 举例

� 用户说：帮我查北京天气并推荐穿搭

Agent 流程：

1. 判断需要天气数据

2. 调天气 API

3. 分析温度

4. 给出穿搭建议

import os import requests from dotenv import load_dotenv from langchain_openai import ChatOpenAI from langchain_core.tools import tool from langchain.agents import create_agent

<!-- page: 11 -->
load_dotenv() # ====================================== # LLM # ====================================== llm = ChatOpenAI( model="deepseek-chat", api_key=os.getenv("DEEPSEEK_API_KEY"), base_url=os.getenv("DEEPSEEK_API_BASE"), temperature=0.3, ) # ====================================== # 天气工具 # ====================================== @tool def get_weather(city: str) -> str: """ 查询城市天气。 """ url = f"https://wttr.in/" f"{city}?format=j1" response = requests.get(url, timeout=10) data = response.json() current = data["current_condition"][0] return f""" 城市：{city} 温度： {current["temp_C"]}°C 天气： {current["weatherDesc"][0]["value"]} 湿度： {current["humidity"]}% """

====================================== # Agent # ====================================== agent = create_agent( model=llm, tools=[get_weather], system_prompt=""" 你是天气和穿搭助手。 当用户询问某个城市天气时： 1. 调用天气工具 2. 分析天气 3. 根据温度和天气情况 给出穿衣建议 最终使用中文回答。 """, ) # ====================================== # 用户问题 # ====================================== question = input("请输入问题：") result = agent.invoke({"messages": [{"role": "user", "content": question}]}) print("\nAI：") print(result["messages"][-1].content)

<!-- page: 12 -->
**温度**：27°℃ **天气**：烟霾(Smoky haze) -**湿度**：39%

#天气分析

北京目前气温27°C，属于比较舒适的暖温区间，湿度39%偏干燥，体感不会太闷。但**天气状况为烟霾**，空气质量不佳，能见度较低， 游时最需要注意的问题。

##穿衣建议 **上装**：短袖T恤或薄款长袖衬衫即可，透气吸汗的棉质面料更舒适。 -**下装**：薄长裤或休闲裤，避免过厚。 **外套**：早晚可备一件轻薄外套，室内空调环境也用得上。 -**配件**：建议佩戴**N95/KN95口罩**（应对烟霾），可带太阳镜减少眼部不适；湿度低，记得备好保湿用品和饮用水。 ##是否适合旅游？ 人、儿童及有呼吸系统疾病的人群尤其不友好。 **建议：** 一如行程已定，尽量选择**室内景点**（博物馆、美术馆、商场、展馆等）。 －减少剧烈户外运动，外出务必戴口罩。 －若时间灵活，可考虑改期至空气质量较好的日子出行。 Agent │ ├──思考 │ ├──调用 Tool │ ├──获取数据 │ └──根据数据生成答案

# 4. Agent Memory

Agent 的记忆功能实现，本次实现直接记忆保存到内存中，实际的开发中可以缓存到 redis 中是比较常见

的。

import os from dotenv import load_dotenv from langchain_openai import ChatOpenAI from langchain.agents import create_agent from langgraph.checkpoint.memory import InMemorySaver # ====================================== # 环境变量 # ====================================== load_dotenv() # ====================================== # LLM # ====================================== llm = ChatOpenAI( model="deepseek-chat", api_key=os.getenv("DEEPSEEK_API_KEY"), base_url=os.getenv("DEEPSEEK_API_BASE"), temperature=0.7, ) # ====================================== # Memory # ====================================== memory = InMemorySaver() # ====================================== # Agent # ====================================== agent = create_agent(

3 610)

<!-- page: 13 -->
model=llm, tools=[], checkpointer=memory, system_prompt=""" 你是一个友好的聊天助手。 """, ) # ====================================== # 对话 ID # ====================================== config = {"configurable": {"thread_id": "user-001"}} # ====================================== # 多轮对话 # ====================================== while True: question = input("\n 你：") if question == "exit": break result = agent.invoke( {"messages": [{"role": "user", "content": question}]}, config=config ) print("\nAI：", result["messages"][-1].content)

(langchain_env）Ps D:\projects\项目阶段Agent>python.\o4_simple_agent_memory.py

你：我是张三

AI：你好，张三！很高兴认识你。有什么我可以帮Menu你聊的，或者需要我帮忙的吗？ 你：请问我是谁

AI：你是张三呀！这是你刚才告诉我的。

如果你是在问更深层的问题（比如“我是谁这种哲学思考），那我们可以慢慢聊；如果你只是想确认一下，那答案就是一一你是张三。 你：今天是周几

AI：抱款，我无法获取当前的日期或时间，所以不能告诉你今天具体是周几。

不过你可以看看手机、电脑右下角，或者直接问一下语音助手（比如Siri、小爱同学），它们都能立刻告诉你今天的日期和星期。 如果你想，也可以告诉我今天的日期，我可以帮你算出是周几。

你：前面我问了什么问题？

AI：你前面一共问了这几个问题：

- 1．**“我是张三"**--你告诉我你的名字。

2．**“请问我是谁"**--我回答你是张三。

3．**“今天是周几"**--我说我无法获取当前日期时间，没法告诉你。 现在你问的是第4个问题：**“前面我问了什么问题？**

# 5. Agent 类型

常见的 Agent

## 5.1 工具型 Agent

- 会调用 API

- 最常见

import os from dotenv import load_dotenv from langchain_openai import ChatOpenAI

<!-- page: 14 -->
from langchain_core.tools import tool from langchain.agents import create_agent load_dotenv() # ====================================== # LLM # ====================================== llm = ChatOpenAI( model="deepseek-chat", api_key=os.getenv("DEEPSEEK_API_KEY"), base_url=os.getenv("DEEPSEEK_API_BASE"), temperature=0, ) # ====================================== # Tool 1 # ====================================== @tool def calculator(a: float, b: float, operation: str) -> float: """ 数学计算工具。 operation: add subtract multiply divide """ if operation == "add": return a + b if operation == "subtract": return a - b if operation == "multiply": return a * b if operation == "divide": if b == 0: raise ValueError("不能除以 0") return a / b raise ValueError("不支持的运算") # ====================================== # Tool 2 # ====================================== @tool def query_order(order_id: str) -> str: """ 查询订单信息。 """ orders = { "10001": {"product": "iPhone", "status": "已发货"}, "10002": {"product": "MacBook", "status": "运输中"}, } order = orders.get(order_id) if not order: return "订单不存在" return f"商品：{order['product']}\n" f"状态：{order['status']}" # ====================================== # Agent # ====================================== agent = create_agent( model=llm, tools=[calculator, query_order], # 工具的注册 system_prompt=""" 你是一个综合助手。

<!-- page: 15 -->
你可以： 1. 进行数学计算 2. 查询订单 根据用户问题自动选择正确工具。 """, ) # ====================================== # 测试 # ====================================== while True: question = input("\n 请输入问题：") if question == "exit": break result = agent.invoke({"messages": [{"role": "user", "content": question}]}) print("\nAI：", result["messages"][-1].content) 请输入问题：帮我计算 100 * 200 AI： 100 × 200 = **20000** 请输入问题：10001 订单是什么状态？ AI：订单 10001 的状态是：**已发货**（商品：iPhone） ·体现了 Agent 会自动决策调用不同工具 ·工具越多，Agent 能做的事情越多。 **5.2 Loop Agent**

需求：

现在我们要做一个“智能计算助手”。 用户输入： “计算25 × 8，然后加上100，最后除以5。” 系统最终需要告诉用户答案。 要求：所有数学计算，都必须交给一个外部计算器完成，大模型自己不能计算。

发现：因为大模型需要和“计算器”这个外部环境进行交互。

工具：

@tool def calculator(a: float, b: float, operation: str) -> float: ...

#### 引出一个非常重要的问题：工具什么时候调用？

例如用户输入：计算 25 × 8，然后加上 100，最后除以 5。

真正需要发生的是：

LLM ↓ 决定：先乘法 ↓

<!-- page: 16 -->
calculator(25, 8, multiply) ↓ 得到 200 ↓ LLM ↓ 决定：下一步加法 ↓ calculator(200, 100, add) ↓ 得到 300 ↓ LLM ↓ 决定：下一步除法 ↓ calculator(300, 5, divide) ↓ 得到 60 ↓ LLM ↓ 最终回答 这里面谁决定下一步做什么？

LLM

谁真正执行计算？

###### 函数

工具执行完以后，结果去哪了？

LLM **重新交给大模型。**

于是 Agent 的核心循环自然就出来了：

┌────────┐
│ LLM │
│ 决策 │
└────────┘
│
Action
↓
┌───────┐
│ Tool │
│ 执行动作 │
└───────┘
│
Observation
↓
┌───────┐
│ LLM │
│ 继续决策 │
└───────┘
│
...

这就是Agent Loop。

Agent 并不是“调用了一次大模型”。

<!-- page: 17 -->
而是： 让大模型决策→执行动作→获得环境反馈→再让大模型决策→……直到任务完成。

import os from dotenv import load_dotenv from langchain_openai import ChatOpenAI from langchain_core.tools import tool # ====================================== # 1. 初始化大模型 # ====================================== load_dotenv() llm = ChatOpenAI( model="deepseek-chat", api_key=os.getenv("DEEPSEEK_API_KEY"), base_url=os.getenv("DEEPSEEK_API_BASE"), temperature=0, ) # ====================================== # 2. 定义工具 # calculator 函数多了一个参数 operation 最终 agent 调用的时候 会自主决策 operation 是什么操作 # ====================================== @tool def calculator(a: float, b: float, operation: str) -> float: """ 执行数学计算。 """ if operation == "add": return a + b if operation == "subtract": return a - b if operation == "multiply": return a * b if operation == "divide": if b == 0: raise ValueError("不能除以 0") return a / b raise ValueError(f"不支持的运算：{operation}")

工具保存到字典中 tools = {"calculator": calculator} # ====================================== # 3. 让 LLM 知道有哪些工具 # 把所有的工具注册给 llm # ====================================== llm = llm.bind_tools(list(tools.values())) # ====================================== # 4. Agent Loop # ====================================== question = input("请输入任务：") messages = [{"role": "user", "content": question}] while True: print("\n==============================") print("� LLM 思考...") print("==============================") # ---------------------------------# Step 1：让 LLM 决策 # 为什么大模型能决策调用哪个函数 # response.tool_calls：表示即将调用的函数 # ---------------------------------response = llm.invoke(messages) # 保存 LLM 消息 messages.append(response)

<!-- page: 18 -->
---------------------------------# Step 2：判断是否需要调用工具 # ---------------------------------if not response.tool_calls: print("\n==============================") print("✅ Agent 完成任务") print("==============================") print(response.content) break # ---------------------------------# Step 3：执行工具 # ---------------------------------for tool_call in response.tool_calls: tool_name = tool_call["name"] tool_args = tool_call["args"] print("\n==============================") print("� Action") print("==============================") print(f"工具：{tool_name}") print(f"参数：{tool_args}") # 找到工具 tool = tools[tool_name] # 执行工具 tool_result = tool.invoke(tool_args) # ---------------------------------# Step 4：Observation # ---------------------------------print("\n==============================") print("� Observation") print("==============================") print(tool_result) # ---------------------------------# Step 5：把工具结果交给 LLM # ---------------------------------messages.append( { "role": "tool", "tool_call_id": tool_call["id"], "content": str(tool_result), } ) print("\n➡ 将 Observation 返回给 LLM...")

请输入任务：计算 25 × 8，然后加上 100，最后除以 5

============================== � LLM 思考... ============================== ============================== � Action ============================== 工具：calculator 参数：{'a': 25, 'b': 8, 'operation': 'multiply'} ============================== � Observation ============================== 200.0 ➡ 将 Observation 返回给 LLM... ============================== � LLM 思考... ==============================

<!-- page: 19 -->
============================== � Action ============================== 工具：calculator 参数：{'a': 200, 'b': 100, 'operation': 'add'}

============================== � Observation ============================== 300.0 ➡ 将 Observation 返回给 LLM... ============================== � LLM 思考... ============================== ============================== � Action ============================== 工具：calculator 参数：{'a': 300, 'b': 5, 'operation': 'divide'}

============================== � Observation ============================== 60.0 ➡ 将 Observation 返回给 LLM... ============================== � LLM 思考... ============================== ============================== ✅ Agent 完成任务 ============================== 计算结果： 1. 25 × 8 = **200** 2. 200 + 100 = **300** 3. 300 ÷ 5 = **60** **最终答案：60**

## 5.3 搜索 Agent

可以帮我们实现网络搜索。

https://app.tavily.com/playground

<!-- page: 20 -->

@https/app.tavily.com/playground
Pages / API Playground
tavilyby NEBIUS APIPlayground Operational
Personal Q Search  Extract Paste the proept into ary coding agent.Set up Tavily Claude Code @ Codex  Cursor
Research
Overview API key defaut tvly-dev
Search query
《> API Playground
Queryrequtred
+ Use Casos Code B Response <> Code
What are the latest updates with Nvidia?
日Billing
Python  JavaScript >_ Shell
#Settings Include answer
none tavily imp rt TavilyClient
client Tavilyclient("tvly
Documentation
TavilyMCP Send Request search_depth-"ndvanced"
m Discord Community + Try a random example
X Additionalfields 1B

也可以用其他方式替代。

pip install tavily-python langchain-tavily import os from dotenv import load_dotenv from langchain_openai import ChatOpenAI from langchain.agents import create_agent from langchain_tavily import TavilySearch TAVILY_API_KEY = "tvly-xxxxxxxxcCXYodG1ARY5za79FCl" load_dotenv() # DeepSeek llm = ChatOpenAI( model="deepseek-chat", api_key=os.getenv("DEEPSEEK_API_KEY"), base_url=os.getenv("DEEPSEEK_API_BASE"), temperature=0, ) # Tavily search = TavilySearch(max_results=5, tavily_api_key=TAVILY_API_KEY) agent = create_agent( model=llm, tools=[search], system_prompt=""" 你是一个搜索助手。 当用户的问题需要最新信息时， 请调用搜索工具。 根据搜索结果回答问题。 不要编造搜索结果。 """, ) question = input("请输入问题：") result = agent.invoke({"messages": [{"role": "user", "content": question}]}) print("\nAI：") print(result["messages"][-1].content)

<!-- page: 21 -->
2.试飞 3.行业验收 4.机场使用许可证申报

##### #机场基本情况

项目 信息 名称 威宁草海机场（2024年12月23日经民航局批准命名） 位置 威宁县城东面，距县城中心直线距离约5公里1 标高 2450.1米，是贵州省唯一的高高原民用运输机场1 总投资118.16亿元1 开工时间12019年3月23日1 飞行区等级14C 跑道1长3000米、宽45米 航站楼14000平方米1 站坪机位5个1 设计目标 年旅客吞吐量35万人次、货邮吞吐量1050吨

### #小结

威宁草海机场**尚未开通**，目前正处于校飞阶段，官方表示将力争机场早日通航"。此前曾有"预计2025年底通航"的 关注"云上毕节"毕节发布等官方渠道获取正式通航日期的消息。 (langchain_env) PS D:\projects\项目阶段\Agent>python .107_search__agent.py 请输入问题：梁金是谁

AI:

根据搜索结果，"梁金“这个名字对应多个不同的人物，具体取决于您指的是哪一位。以下是搜索到的几种可能： ##1．梁金（县纪律检查委员会干部） 根据百度百科资料：

# 6. Agent 进阶

## 6.1 RAG + Agent

 检索增强生成

 企业知识库

import os

pip install -U langchain-chroma chromadb # pip install -U langchain-huggingface from dotenv import load_dotenv from langchain_openai import ChatOpenAI from langchain_core.documents import Document from langchain_core.tools import tool from langchain_chroma import Chroma from langchain_huggingface import HuggingFaceEmbeddings from langchain.agents import create_agent load_dotenv() # ====================================== # LLM # ====================================== llm = ChatOpenAI( model="deepseek-chat", api_key=os.getenv("DEEPSEEK_API_KEY"), base_url=os.getenv("DEEPSEEK_API_BASE"), temperature=0, ) # ====================================== # 1. 读取知识库 # ======================================

3 610)

<!-- page: 22 -->
with open("./data/knowledge.txt", "r", encoding="utf-8") as f: text = f.read() documents = [Document(page_content=text)] # ====================================== # 2. Embedding # ====================================== embeddings = HuggingFaceEmbeddings( model_name="sentence-transformers/" "paraphrase-multilingual-MiniLM-L12-v2" ) # ====================================== # 3. 向量数据库 # ====================================== vector_store = Chroma.from_documents( documents, embedding=embeddings, collection_name="company_knowledge" ) # ====================================== # 4. Retriever # ====================================== retriever = vector_store.as_retriever(search_kwargs={"k": 3}) # ====================================== # 5. RAG Tool # ====================================== @tool def search_company_knowledge(question: str) -> str: """ 查询公司内部知识库。 """ docs = retriever.invoke(question) if not docs: return "知识库没有找到相关信息" return "\n\n".join(doc.page_content for doc in docs) # ====================================== # 6. Agent # ====================================== agent = create_agent( model=llm, tools=[search_company_knowledge], system_prompt=""" 你是企业内部知识库助手。 当用户询问公司制度、 报销、员工规定等问题时， 必须先查询知识库。 只能根据知识库回答。 如果知识库没有答案， 请明确告诉用户。 """, ) # ====================================== # 7. 执行 # ====================================== question = input("请输入问题：") result = agent.invoke({"messages": [{"role": "user", "content": question}]}) print("\nAI：") print(result["messages"][-1].content)

<!-- page: 23 -->
199/

Loading weights: 100% 请输入问题：公司如何报销

AI: 根据《星海科技员工手册（2024版）》，公司报销的相关规定如下： ##报销流程 员工因公产生的费用可申请报销，包括**差旅费、招待费、办公用品费**等。 **报销步骤：** 1.填写报销单 2．粘贴发票 3.直属主管审批 4．财务审核 5.打款

- **时限要求：**需在费用发生后**30天内**提交，逾期原则上不予受理。 **到账时间：**报销款项通常在审批通过后**7个工作日内**到账。

##各项费用标准 ，**差旅费：**高铁二等座、经济型酒店（每晚不超过400元）、市内交通实报实销 **招待费：**需提前申请，单次不超过人均200元

##常见问题 **问：报销发票丢失怎么办？** 答：需提供发票复印件和情况说明，经财务负责人审批后可特殊处理。

# 7. 智能客服实战案例

- 智能客服

- 自动运营

- 数据分析助手

- AI 销售助手

用户 ↓ Customer Agent ↓ ┌─────────────┐ ↓ ↓ ↓ 订单查询 物流查询 售后政策 ↓ ↓ ↓ 数据库 物流 API 知识库

import os from dotenv import load_dotenv from langchain_openai import ChatOpenAI from langchain_core.tools import tool from langchain.agents import create_agent

~~3 6~~ 10)

load_dotenv()

======================================

<!-- page: 24 -->
LLM # ====================================== llm = ChatOpenAI( model="deepseek-chat", api_key=os.getenv("DEEPSEEK_API_KEY"), base_url=os.getenv("DEEPSEEK_API_BASE"), temperature=0.2, ) # ====================================== # Tool 1：订单 # ====================================== @tool def query_order(order_id: str) -> str: """ 查询订单信息。 """ orders = { "10001": {"product": "iPhone", "status": "已发货", "company": "顺丰"}, "10002": {"product": "MacBook", "status": "运输中", "company": "京东物流"}, } order = orders.get(order_id) if not order: return "订单不存在" return f""" 订单号： {order_id} 商品： {order['product']} 状态： {order['status']} 物流公司： {order['company']} """

====================================== # Tool 2：退款政策 # ====================================== @tool def refund_policy() -> str: """ 查询退款政策。 """ return """ 商品签收后 7 天内， 在商品保持完好的情况下， 可以申请 7 天无理由退货。 退款申请需要经过审核。 """ # ====================================== # Tool 3：人工客服 # ====================================== @tool def transfer_to_human(reason: str) -> str: """ 转接人工客服。 """ return "已经为您提交人工客服请求。\n" f"转人工原因：{reason}"

====================================== # Agent # ======================================

<!-- page: 25 -->
agent = create_agent( model=llm, tools=[query_order, refund_policy, transfer_to_human], system_prompt=""" 你是一名企业智能客服。 你可以： 1. 查询订单 2. 查询退款政策 3. 转人工客服 处理用户问题时： - 如果是订单问题，查询订单 - 如果是退款问题，查询退款政策 - 如果用户明确要求人工客服， 调用转人工工具 不要编造订单信息。 不要编造公司政策。 使用中文回答。 """, ) # ====================================== # 对话 # ====================================== while True: question = input("\n 用户：") if question == "exit": break result = agent.invoke({"messages": [{"role": "user", "content": question}]}) print("\n 客服：", result["messages"][-1].content)

以上是知识库中关于报销的全部内容。如需了解其他制度（如请假、薪酬、普升等），可以继续问我。 (langchain_env）PsD:\projects\项目阶段\Agent>python '.\10_customer service_agent.py

用户：我的10001订单怎么样了？

客服：您好，您的订单10001查询结果如下：

**商品**：iPhone

**状态**：已发货 **物流公司**：顺丰

您的订单已经发货，正在由顺丰配送中。如需了解更详细的物流进度，建议您通过顺丰官网或客服查询运单号。请问还有什么 用户：我想退货怎么办？

客服：#您好！关于退货，我需要先了解一下您的具体情况。请问：

1.您是想咨询**退款政策**（比如退货条件、时限等）？ 2．还是想查询某个**具体订单**的退货情况？如果是，请提供订单号。

您也可以直接告诉我您的需求，我来帮您处理。 用户：我要人工客服。

客服：已为您提交人工客服请求，请稍候，人工客服会尽快为您服务。如有其他问题，也可以随时告诉我。 用户：口
