<!-- page: 1 -->
# 1. Milvus 快速入门

Milvus 是一个专门用于向量存储与检索的数据库（Vector Database），是开源系统，它解决的核心问题 是：如何在海量向量数据中快速找到与目标向量最相似的数据。

简单来说： **Milvus = 面向 AI 应用的高性能搜索引擎。**

它主要解决以下几个问题：

## 1.1 解决海量向量数据存储问题

Milvus 可以直接存储：

- 文本 Embedding 向量；

- 图片特征向量；

- 视频特征向量；

- 音频特征向量；

- 用户兴趣向量等。

例如：

商品信息商品名称：

##### "运动鞋"

转换：[0.123,0.456,...,0.789]

存入 Milvus

之后可以通过向量快速找到相似商品。

## 1.2 解决大规模相似搜索效率问题

Milvus 内部使用各种向量索引算法，例如：

- HNSW

- IVF_FLAT

- IVF_SQ8

- DiskANN

通过建立索引，将搜索范围从：

1000 万个数据

↓ 逐个比较

<!-- page: 2 -->
优化为： 1000 万个数据

↓

索引快速定位候选区域

↓ 返回最相似的几十个结果

大幅提升查询速度。

## 1.3 解决 AI 知识库检索问题

目前很多企业使用大语言模型构建知识库问答系统。

典型流程：

用户问题 ↓ Embedding 模型 ↓

生成问题向量 ↓

Milvus 搜索相似文档 ↓

返回相关知识 ↓

大模型生成答案

例如企业内部知识库：

员工：“公司的报销流程是什么？”

Milvus、找到：《员工费用报销管理制度.pdf》

然后交给大模型生成答案。

<!-- page: 3 -->
# 2. 常见的向量数据库

向量数据库 特点 常见使用场景 Chroma 简单、轻量，适合快速开发 学习、Demo、小型RAG Milvus/MilvusLite 专业向量数据库，性能和扩展性强 大规模RAG、生产环境 Qdrant 简洁、现代，过滤能力比较好 RAG、语义搜索 Weaviate 功能丰富，支持混合搜索 RAG、知识库 FAISS Facebook 开源，向量检索性能强 本地检索、实验、研究

# 3. 安装Milvus

Milvus 提供了三种安装方式。分别是是

• Milvus Lite：轻量级，适合学习，所以一般不怎么用(需要快速验证想法的时候)，因为轻量意味着功能有阉割，有一定的局 限性。不推荐

- Milvus Standalone：单机部署， **Standalone** 就是单机的意思。是完整版向量数据库，功能没阉割。可用于测试和生产环境。

###### 推荐

- Milvus Distributed：分布式向量数据库，可以理解为集群部署。推荐

## 3.1 怎么安装呢？

部署方式参考官方文档：https://milvus.io/docs/zh/install_standalone-docker.md

这里重点介绍 Milvus Standalone（单机部署）。根据官方文档介绍，单机部署既可以在 Linux 上部署，也可以在 Windows 上部署。 公司内部肯定使用 Linux 部署

# 4. Milvus 的部署(windows)

说明：只要用 Milvus 2.x，就 **必须同时部署元数据存储（etcd/MySQL）和对象存储（MinIO）** ，这是由其架构 设计决定的，没有例外。

## 4.1 第一步创建专门目录

在宿主机上创建一个专门的目录（比如 milvus-docker），用于存放配置文件和数据

||此电脑>软件(D:)|搜索"软件(D:)"||
|---|---|---|---|
||名称|修改日期|类型|
||installer|2026/1/1917:58|文件夹
|
|过象|LaoMaoTao|2026/1/1916:18|文件夹
|
||milvus-docker|2026/1/1919:48|文件夹
|
||Snipaste|2026/1/1918:02|文件夹|
||teacherliproject|2026/1/1919:26|文件夹
|
||Typora|2026/1/1918:00|文件夹|

<!-- page: 4 -->
## 4.2 创建 docker-compose.yml

先在上一步的目录路径下创建一个 docker-compose.txt 文件，然后将下面命令（配置文件 docker-compose.yml） 复制进去，保存并关闭，然后改变文件的后缀名为 yml。

milvus-docker 文件 主页 共享 查看 ①配置命令复制后保存 “软件(D:）>milvus-docker 搜索"milvus-docker" 名称 修改日 version:3.5 WPS网盘 此电脑 docker-compose.txt 2026/ services: etcd: 3D对象 container_name:milvus-etcd 视频 ②更改.txt为yml image: quay.io/coreos/etcd:v3.5.18 图片 environment: 国文档 ETCD_AUTO_COMPACTION_MODE=revision 」音乐 ETCD AUTO COMPACTION RETENTION=1OO 桌面 ETCD_QUOTABACKENDBYTES= 4294967296 三 本地磁盘 (C:) -ETCD_SNAPSHOT_COUNT=50000 、软件(D:) volumes: installer S(DOCKER_VOLUME_DIRECTORY:-.)/volues LaoMaoTao etcd:/etcd milvus-dockel command: etcd -advertise-client urls=http://etcd:2379-listen-client Snipaste urls http://0.0.0.0:2379 --data-dil teacherliproje /etcd hoal+hchorl. 1个项目 选中1个项目2.07KB

配置文件 docker-compose.yml

services:

etcd: container_name: milvus-etcd # 存储元数据 image: quay.io/coreos/etcd:v3.5.18 environment: - ETCD_AUTO_COMPACTION_MODE=revision - ETCD_AUTO_COMPACTION_RETENTION=1000 - ETCD_QUOTA_BACKEND_BYTES=4294967296 - ETCD_SNAPSHOT_COUNT=50000

volumes: - ${DOCKER_VOLUME_DIRECTORY:-.}/volumes/etcd:/etcd command: - etcd - -advertise-client-urls=http://etcd:2379 - -listen-client-urls=http://0.0.0.0:2379 - --data-dir - /etcd

healthcheck: test: ["CMD", "etcdctl", "endpoint", "health"] interval: 30s timeout: 20s retries: 3 networks: - milvus-network

minio: # 对象存储的 container_name: milvus-minio image: minio/minio:RELEASE.2024-05-28T17-19-04Z environment:

<NI

409 3 610)

<!-- page: 5 -->
MINIO_ACCESS_KEY: minioadmin MINIO_SECRET_KEY: minioadmin ports: - "9101:9001" - "9100:9000" volumes: - ${DOCKER_VOLUME_DIRECTORY:-.}/volumes/minio:/minio_data command: - minio - server - /minio_data - --console-address - ":9001" healthcheck: test: ["CMD", "curl", "-f", "http://localhost:9000/minio/health/live"] interval: 30s timeout: 20s retries: 3 networks: - milvus-network standalone: container_name: milvus-standalone image: milvusdb/milvus:v2.6.1 command: - milvus - run - standalone security_opt: - seccomp:unconfined environment: MINIO_REGION: us-east-1 ETCD_ENDPOINTS: etcd:2379 MINIO_ADDRESS: minio:9000 volumes: - ${DOCKER_VOLUME_DIRECTORY:-.}/volumes/milvus:/var/lib/milvus healthcheck: test: ["CMD", "curl", "-f", "http://localhost:9091/healthz"] interval: 30s start_period: 90s timeout: 20s retries: 3 ports: - "19530:19530" - "9091:9091" **depends_on: - etcd - minio** networks: - milvus-network

attu:

<!-- page: 6 -->
image: zilliz/attu:latest container_name: attu restart: always depends_on: - standalone

environment: - MILVUS_ADDRESS=standalone:19530 ports: - "8900:3000" networks: - milvus-network

networks: milvus-network: driver: bridge

name: milvus

## 4.3 在终端切换到 docker-compose.yml 的路径下

进入到 docker 的终端，执行以下命令

##### cd F:\milvus-docker

Loaging...
Extensions
Terminal
Windows_PowerShell Windo..
版权所有（C）MicrosoftCorporation，保留所有权利
尝试新的跨平台Powershellhttps://aka.ms/pscore6
PS C: Userswindows> cd ..
Ps C:\Users> cd -/
Ps c:(Users> cd .. ①点击终端
PS C:↓> cd .. ②cd到你的docerk-compose.yml文件目录
P'S ca> cd DAimLtvus-docker Aterminal directlywithinDocker
ps D:(mitlvus-docker> Desktop
gine running RAM 0.8DGB CPU0.25% Disk: 1.29 GB used (imit 1006.85 GB)  v4.49.0

### 4.3.1 第四步执行命令docker-compose up -d

##### 执行命令 docker-compose up -d

dockerdesktopPERSOML Q Search Ctr+k Sign in
Containers Docker Hub Give feedhack B
Images
Volumes Search resources like “Llama 3* Search
Builds
Docker Hub
Docker Scout Loading...
Extensions
Terminal
PS c:↓> cd D: Imilvus-dockerPS C:↓> cd windo..
Ps D: \miLvus-docker> aC
Ps D: ImiLvus-docker>[aocker-compose up -d
time="2026-@1-19T2e:@3:56+G8:e"LeveL=warning msg="D:1/mtLvus-dockerlldocker-compose.yml: the attribute
will be ignored, please renove it to avoid potential confusion"
[+] Running e/3
- minio Pulling 2.85
2.85
etcd Pulling 2.85
RAM NAN GR FDI16 19% Niek-.1 90 R sread limit 1nn6 85 GR) -/ v4 40 n

等待安装完成

<!-- page: 7 -->

dockerdesktop PERSONAL Q Search Ctrl+K Sign in
Containers
Docker Hub Give feedback G
Images
Volumes Search resources like "Llama 3" Search
Builds
Docker Hub
Docker Scout Loading...
Extensions
Terminal
PS C:↓> cd .. Windo..
Ps c:↓> cd D:[milvus-docker
PS D: [mivus-docker> ^C
Ps D:\milvus-docker> docker-compose up -d
time="2026-01-19T20:e3:56+08:0o"level=warning msg="D:l/milvus-dockerlldocker-compose.yml:the attribute
ts obsotete,ttwttt betgnored,ptease to dvotdpotemttatconfuston
[+] Running 29/32
Vminio Pulled 47.45
-standalone[i.J757.2MB/931NB Pulling 180.0s
Vetcd Pulled 47.1s
Engine running RAM2.15GBCPU8.28% Disk: 2.43GBused (limit 1006.85GB) >v4.49.0

##### 命令执行后说明：

Docker 会自动拉取所需镜像（etcd、minio、milvus），首次启动可能需要几分钟（取决于网络速度）； 启动完成后，执行 docker compose ps 可查看服务状态，所有服务的 State 应为 Up（健康检查可能需要等 1-2 分钟才会显示 healthy）。

## 4.4 查看部署结果

##### 可视化查看：关闭终端窗口，从 Containers 进入查看组件部署情况

Containers @点击Containers ContainersGive feedback
Images
Volumes Container CPU usage O Container memory usage O Show charts
Builds 12.86% /1200% (12 CPUs avilble) 243.49MB/18.7GB
Docker Hub Search Only show running containers
Docker Scout ?查看是否部著完成
Name Container ID Image Port(s) CPU (%) Lastste Actions
Extensions
milyus 13.17% 3 minut
3min①关阴终端窗口
Terminal
'version' is obsolete, it will be ignored, please renove it to avoid potential confusion* windo
e/ 6na [+]
Vninio Pulled 47.4s
V standalone Pulled 1108.05
Vetcd Pulled 47.15
[+] Running 4/4
VNetwork milvus_default Created 0.15
/ Container milvus-etcd Started 2.7s
V Container milvus-ninio Started 2.95
VContainer miLvus-standalone Started 1.35
PS D: )nilvus-docker>

命令查看：docker compose ps

NAME IMAGE COMMAND SERVICE CRE ATED STATUS PORTS milvus-etcd quay.io/coreos/etcd:v3.5.18 "etcd-advertise-cli." etcd 8 mi nutes ago minutes(healthy) 2379-2380/tcp milvus-minio minio/minio:RELEASE.2024-05-28T17-19-04Z "/usr/bin/docker-ent.." minio 8 mi Up83minutes(unhealthy) 0.0.0.0:9100->9000/tcp，[::]:9100->9000/tcP,0.0.0.0:9101->9001/tc P,[::]:9101->9001/tcp milvus-standalone milvusdb/milvus:v2.6.1 "/tini -- milvus run.." standalone 8mi nutes agoUp 8minutes (healthy) 0.0.0.0:9091->9091/tcp，[::]:9091->9091/tcp,0.0.0.0:19530->19530/ tcp，[::]:19530->19530/tcp PSD:\milvus-docker>

## 4.5 查看 minioWebUI

http://localhost:9101/

账号密码：minioadmin

<!-- page: 8 -->

MinIO Console
localhost:9101/login +++
MINIO
OBJECTSTORE
AGPL3 LICENSE
High-PerformanceObjectStore
minioadmin
privateoredgeclouds.Primary
SaaS applications-and fast backun
AGPLv3 and commerciall Login
Other Authentication Methods
Documentation |GitHub|Support |Download

standalone:19530 - Attu
localhost:8900/#/connect
Attu
连接Milvus服务器
版本：2.6.4
Mivus 地址 高级选项
pnopZ standalone:19530 口启用SSL
☆给我一颗小星星 Milvus股据库(可选) 检查健康状态
default
WebUIAPI地址(可选）
认证(可选)
Discord O token 用户名/密码 可选的WebU API总址。如累不提供，将自动以 Mivus地址推导，
苗联系专家
用户名
密码
连接
23:06:22

- milvus-etcd

- milvus-minio

- milvus-standalone

- attu

## 4.6 进入 Milvus 的控制台管理界面

浏览器访问：

http://你的服务器 IP:8900

http://localhost:8900

<!-- page: 9 -->

Createadmin account
Create the first Attu administrator for this deployment.
Passwordmustbe8-128charactersandincludeat
leastthreeofuppercaseletters,lowercaseletters,
numbers, and symbols.
Username or email
mbz
Password
Mbz-12345
Passwordmustbe8-128charactersandincludeatleast
threeofuppercaseletters,lowercaseletters,numbers,and
symbols.
Create admin
Publicregistration isdisabledafterthefirstadminis
created.

## 4.7 之后进入了管理界面

localhost:8900/clusters/1/overview
Attu standalone:19530
standalone:19530
standalone:19530 v2.6.1
Overview Monitoring Resources AccessControl Diagnostics System
品 Cluster
Explorer C Version 吕 Deploy Mode 目 Databases ≤Collections # Total Entities
Agent 2.6.1 Standalone
6 nodes O loaded
</> HTTP API
Backups
Connection Details Connection Guide
Tasks Open in Explorer
Use these details to connect to your Milvus
instance.
Audit Logs Python Node.js RESTfulAPI
吕EndpointPRIMARY
standalone:19530 #Install:pipinstalzpymilvus
from pymilvus import connections
Credentials No auth #Connect to Milvus
connections.connect(
No credentials are configured for this connection. alias"default",
uri-"standalone:19530",
db_name-"default"
鸟 Agent

## 4.8 创建连接

<!-- page: 10 -->

localhost:8900/clusters/1/overview
Attu standalone:19530
standalone:19530
AddConnection
ImportConnections Overview Monitoring Resources AccessControl Diagnostics System
Explorer
Version 吕 Deploy Mode Databases
Agent 2.6.1 Standalone
6 nodes
</> HTTP API
Backups
ConnectionDetails Connection Guide
Tasks Open in Explorer
UsethesedetailstoconnecttoyourMilvus
instance.
Audit Logs Python
吕Endpoint PRIMARY
standalone:19530 #Install:pip
from pymilvus
Credentials No auth # Connect to M
connections.co
atias="def
No credentials are configured for this connection.
uri-"stand
db_name="d
Add Connection
Connectiondetails AdvancedSettings
Name WebUIURL
My Milvus http://standalone:9091
Address Milvus WebUl address for viewing configurations.
Defaultstoaddress:9091.
standalone:19530
PrometheusURL
http://standalone:9090
Authentication
Choose one credential type for this connection. Optional.Prometheus endpointforclustermetrics.
Metric label Label value
8 Password P Token 收 None
app_kubernetes_io. my-cluster
Username Password
root Optional.Filters metricsfor sharedPrometheus setups,
forexampleapp_kubernetes_io_instance=my-cluster.
SSL/TLS
EnablesecuregRPCconnection
Connected-v2.6.1 Cancel Add Connection

##### 账号是root 密码默认是 Milvus

<!-- page: 11 -->
## 4.9 连接成功之后会看到如下界面

Attu My Milvus
standalone:19530
MyMilvusv2.6.1
Overview Monitoring Resources AccessControl Diagnostics System
品 Cluster
Explorer
Version 吕 Deploy Mode 目 Databases
Agent 2.6.1 Standalone
6 nodes O loac
</> HTTP API
Backups
ConnectionDetails Connection Guide
Tasks Open in Explorer
Usethesedetailsto connectto yourMilvus
instance.
Audit Logs Python  Node.js
Endpoint PRIMARY
standalone:195...v2.6.1
Cluster standalone:19530 #Install:pipin
from pymilvus imp
Explorer
8 Credentials Password #Connect to Miiv
Agent connections.conne
Username Password alias-"defaul
</> HTTP API uri-"standalo
root Milvus
db_name="defa
Backups user="root",
password="<yo
Agent
菌Milvus Office Hour
localhost:8900/clusters/2/explorer/default/collections
Attu DataExplorerstandalone:19530
MyMilvus v2.6.1 Databases default
Cluster
default Collections Users Settings
Explorer Nocollections
默认就一个default数据库
Agent
<> HTTP API
Rarkiinc

<!-- page: 12 -->
## 4.10 创建数据库

DataExplorerstandalone:19530
Databases
test
default Collections Users Settings
Nocollections
目test
Nocollections
CreateDatabase
DatabaseName
e.g.,my_database
Must start with a letter or underscore. Only letters, numbers, and
underscoresallowed.
Timezone
UTC+8 - Beijing, Shanghai, Singapore, Manila, Taipei, Ho... nsinthisda
ction to get
Default timezone for timestamp fields in this database.
Create
Cancel CreateDatabase

## 4.11 创建数据表

DataExplorerstandalone:19530
Databases
test
default Collections Users Settings
No collections
test
ManagedCollection
Milvus-managed storage
v2.6.1

<!-- page: 13 -->

Attu DataExplorerstandalone:19530
CreateCollection·test
course_info Description
v  Fields (2) Add Field Field Properties
FloatVector
id PK
?vector
Field Name*
vFunctions(0) Add Function vector
Nofunctionsdefined Dimension *
384 768 1024 1536 3072
128 or custom
Metric Type
COSINE
Consistency Bounded
Level Distancemetricforsimilarity search
Shards
Nullable
Timezone UTC - London, Dublin, Lis... Allow null values. Supported for scalar fields and vector fields in newer Milvus versions.

##### 但是我们不在上面去创建 connections 而是通过代码去实现

## 4.12 优化 1：限制内存（防止把机器撑爆）

在 standalone 里加：

deploy: resources: limits: memory: 4G

防止：

- Milvus 把服务器吃满

- 导致系统卡死

# 5. 你的docker 出问题

·可能是硬件，使用虚拟机的方式在 Linux 中使用 docker

·直接使用远程服务器

- ·使用同桌的 ip 地址 可以在他的服务器上创建自己的数据库。

<!-- page: 14 -->
# 6. 代码操作数据

## 6.1 创建集合

01_create_collection.py

创建数集合

from pymilvus import MilvusClient, DataType # ============================== # 1. 连接 Milvus # ============================== client = MilvusClient( uri="http://localhost:19530", token="root:Milvus", db_name="default" # ← 在这里指定 ) collection_name = "course_knowledge" # ============================== # 2. 如果 Collection 已存在，先删除 # ============================== if client.has_collection(collection_name): client.drop_collection(collection_name) # ============================== # 3. 创建 Schema # ============================== # 所有字段自己操作 schema 约束列 schema = client.create_schema(auto_id=False, enable_dynamic_field=False) # ============================== # 4. 添加字段 # ============================== # 主键 schema.add_field(field_name="id", datatype=DataType.INT64, is_primary=True) # 知识内容 schema.add_field(field_name="content", datatype=DataType.VARCHAR, max_length=1000) # 知识分类 schema.add_field(field_name="category", datatype=DataType.VARCHAR, max_length=100) # 向量 schema.add_field(field_name="vector", datatype=DataType.FLOAT_VECTOR, dim=4)

============================== # 5. 创建 Collection # ==============================

client.create_collection(collection_name=collection_name, schema=schema)

============================== # 6. 输出结果 # ============================== print("Collection 创建成功！") print("Collection 名称：", collection_name) (myenv）Ps D:\projects\项目阶段\Milvus>python .lo1_create_collection.py Collection 创建成功! Collection 名称：course_knowledge o（myenv）Ps D：\projects\项目阶段\Milvus> ~~老师X ：~~ ~~136409 3~~ 610)

<!-- page: 15 -->
## 6.2 插入数据

02_insert_data.py

from pymilvus import MilvusClient, DataType

============================== # 1. 连接 Milvus # ============================== client = MilvusClient( uri="http://localhost:19530", token="root:Milvus", db_name="default" # ← 在这里指定 ) collection_name = "course_insert_demo" # ============================== # 2. 创建 Collection # ============================== if client.has_collection(collection_name): client.drop_collection(collection_name) schema = client.create_schema(auto_id=False, enable_dynamic_field=False) schema.add_field(field_name="id", datatype=DataType.INT64, is_primary=True) schema.add_field(field_name="content", datatype=DataType.VARCHAR, max_length=1000) schema.add_field(field_name="category", datatype=DataType.VARCHAR, max_length=100) schema.add_field(field_name="vector", datatype=DataType.FLOAT_VECTOR, dim=4) client.create_collection(collection_name=collection_name, schema=schema) # ============================== # 3. 准备数据 # ============================== data = [ { "id": 1, "content": "RAG 是检索增强生成技术。", "category": "RAG", "vector": [0.1, 0.2, 0.3, 0.4], }, { "id": 2, "content": "Milvus 是一个向量数据库。", "category": "Milvus", "vector": [0.2, 0.3, 0.4, 0.5], }, { "id": 3, "content": "Embedding 可以将文本转换成向量。", "category": "Embedding", "vector": [0.3, 0.4, 0.5, 0.6], }, ] # ============================== # 4. 插入数据 # ============================== result = client.insert(collection_name=collection_name, data=data) # ============================== # 5. 输出结果 # ============================== print("数据插入成功！") print("插入数量：", result["insert_count"])

<!-- page: 16 -->
print("插入 ID：", result["ids"])

(myenv）Ps D:\projects\项目阶段\Milvus> python .l02_insert_data.py 数据插入成功！ 插入数量：3 插入 ID:[1，2，3]

## 6.3 查询数据

03_query_data.py

查询数据

from pymilvus import MilvusClient, DataType

============================== # 1. 连接 Milvus # ============================== client = MilvusClient( uri="http://localhost:19530", token="root:Milvus", db_name="default", )

collection_name = "course_query_demo"

============================== # 2. 创建 Collection # ============================== if client.has_collection(collection_name): client.drop_collection(collection_name)

schema = client.create_schema(auto_id=False, enable_dynamic_field=False)

schema.add_field(field_name="id", datatype=DataType.INT64, is_primary=True) schema.add_field(field_name="content", datatype=DataType.VARCHAR, max_length=1000) schema.add_field(field_name="category", datatype=DataType.VARCHAR, max_length=100) schema.add_field(field_name="vector", datatype=DataType.FLOAT_VECTOR, dim=4)

client.create_collection(collection_name=collection_name, schema=schema)

============================== # 3. 插入测试数据 # ============================== data = [ { "id": 1, "content": "RAG 是检索增强生成技术。", "category": "RAG", "vector": [0.1, 0.2, 0.3, 0.4], }, { "id": 2, "content": "Milvus 是一个向量数据库。", "category": "Milvus", "vector": [0.2, 0.3, 0.4, 0.5], }, { "id": 3, "content": "HNSW 是一种向量索引算法。", "category": "Milvus", "vector": [0.3, 0.4, 0.5, 0.6],

3 610)

<!-- page: 17 -->
}, ] client.insert(collection_name=collection_name, data=data)

============================== # 4. 创建向量索引（关键步骤） # ============================== """" A = [1, 2, 3, 4] B = [2, 3, 4, 5] """ # 准备索引的参数 index_params = client.prepare_index_params() index_params.add_index( field_name="vector", index_type="AUTOINDEX", # 推荐用 AUTOINDEX，Milvus 自动选择最优索引 比如 HNSW、IVF 等 metric_type="L2", # 度量类型：指定计算向量距离的数学公式。L2 代表欧氏距离你的向量是 4 维小向量，用 L2 或 COSINE 均可 ) # 创建索引 client.create_index(collection_name=collection_name, index_params=index_params) # ============================== # 5. 加载 Collection 到内存 # ============================== client.load_collection(collection_name=collection_name) # ============================== # 6. 查询数据 # ============================== result = client.query( collection_name=collection_name, filter="id >= 0", # 过滤条件 id>=0 output_fields=["id", "content", "category"], ) print("查询结果：") for item in result: print("--------------------") print("ID：", item["id"]) print("内容：", item["content"]) print("分类：", item["category"])

A = [1, 2, 3, 4] B=[2, 3,4, 5]

L2距离就是：

V(1 - 2)2 + (2 - 3)2 + (3 - 4)2 +(4 - 5)2 = 2

## 6.4 条件查询数据

04_filter_query.py

条件查询

40933610)

from pymilvus import MilvusClient, DataType

============================== # 1. 连接 Milvus # ==============================

<!-- page: 18 -->
client = MilvusClient( uri="http://localhost:19530", token="root:Milvus", db_name="default", )

collection_name = "course_filter_demo"

============================== # 2. 创建 Collection # ============================== if client.has_collection(collection_name): client.drop_collection(collection_name)

schema = client.create_schema(auto_id=False, enable_dynamic_field=False)

schema.add_field(field_name="id", datatype=DataType.INT64, is_primary=True) schema.add_field(field_name="content", datatype=DataType.VARCHAR, max_length=1000) schema.add_field(field_name="category", datatype=DataType.VARCHAR, max_length=100) schema.add_field(field_name="vector", datatype=DataType.FLOAT_VECTOR, dim=4)

client.create_collection(collection_name=collection_name, schema=schema)

============================== # 3. 插入测试数据 # ============================== data = [ { "id": 1, "content": "RAG 是检索增强生成技术。", "category": "RAG", "vector": [0.1, 0.2, 0.3, 0.4], }, { "id": 2, "content": "Milvus 是一个向量数据库。", "category": "Milvus", "vector": [0.2, 0.3, 0.4, 0.5], }, { "id": 3, "content": "HNSW 是一种向量索引算法。", "category": "Milvus", "vector": [0.3, 0.4, 0.5, 0.6], }, { "id": 4, "content": "Embedding 可以将文本转换成向量。", "category": "Embedding", "vector": [0.4, 0.5, 0.6, 0.7], }, ]

client.insert(collection_name=collection_name, data=data)

============================== # 4. 创建索引 + 加载 Collection（关键补充） # ============================== index_params = client.prepare_index_params() index_params.add_index( field_name="vector", index_type="AUTOINDEX", metric_type="L2", )

<!-- page: 19 -->
client.create_index(collection_name=collection_name, index_params=index_params) client.load_collection(collection_name=collection_name)

============================== # 5. 条件查询 # ============================== result = client.query( collection_name=collection_name, filter='category == "Milvus"', # 课后的作业实现多添加查询 output_fields=["id", "content", "category"], )

============================== # 6. 输出结果 # ============================== print("Milvus 分类的数据：") for item in result: print("--------------------") print("ID：", item["id"]) print("内容：", item["content"]) print("分类：", item["category"])

## 6.5 相似度搜索

05_vector_search.py

##### 向量数据库的核心作用就是要做相似度搜索

from pymilvus import MilvusClient, DataType

============================== # 1. 连接 Milvus # ============================== client = MilvusClient( uri="http://localhost:19530", token="root:Milvus", db_name="default", ) collection_name = "course_search_demo" # ============================== # 2. 创建 Collection # ============================== if client.has_collection(collection_name): client.drop_collection(collection_name) schema = client.create_schema(auto_id=False,.create_schema(auto_id=False,create_schema(auto_id=False,(auto_id=False,auto_id=False,=False,False,, enable_dynamic_field=False) schema.add_field(field_name="id",.add_field(field_name="id",add_field(field_name="id",(field_name="id",field_name="id",="id","id",, datatype=DataType.INT64,=DataType.INT64,DataType.INT64,.INT64,INT64,, schema.add_field(field_name="content",.add_field(field_name="content",add_field(field_name="content",(field_name="content",field_name="content",="content","content",, datatype=DataType.VARCHAR=DataType.VARCHARDataType.VARCHAR.VARCHARVARCHAR, schema.add_field(field_name="category",.add_field(field_name="category",add_field(field_name="category",(field_name="category",field_name="category",="category","category",, datatype=DataType.=DataType.DataType..VARCHAR, schema.add_field(field_name="vector",.add_field(field_name="vector",add_field(field_name="vector",(field_name="vector",field_name="vector",="vector","vector",, datatype=DataType.=DataType.DataType..FLOAT_VECTOR, # 索引参数：创建 Collection 时一并传入，Milvus 会自动建索引并加载 index_params = client.prepare_index_params() index_params.add_index( field_name="vector", index_type="AUTOINDEX", # 让 Milvus 自动选择最优索引 metric_type="L2", # 与后续搜索的 metric_type 保持一致 )

schema = client.create_schema(auto_id=False,.create_schema(auto_id=False,create_schema(auto_id=False,(auto_id=False,auto_id=False,=False,False,, enable_dynamic_field=False)

schema.add_field(field_name="id",.add_field(field_name="id",add_field(field_name="id",(field_name="id",field_name="id",="id","id",, datatype=DataType.INT64,=DataType.INT64,DataType.INT64,.INT64,INT64,, is_primary=True) schema.add_field(field_name="content",.add_field(field_name="content",add_field(field_name="content",(field_name="content",field_name="content",="content","content",, datatype=DataType.VARCHAR=DataType.VARCHARDataType.VARCHAR.VARCHARVARCHAR, max_length=1000) schema.add_field(field_name="category",.add_field(field_name="category",add_field(field_name="category",(field_name="category",field_name="category",="category","category",, datatype=DataType.=DataType.DataType..VARCHAR, max_length=100) schema.add_field(field_name="vector",.add_field(field_name="vector",add_field(field_name="vector",(field_name="vector",field_name="vector",="vector","vector",, datatype=DataType.=DataType.DataType..FLOAT_VECTOR, dim=4)

client.create_collection(

<!-- page: 20 -->
collection_name=collection_name, schema=schema, index_params=index_params, # ← 关键：带上索引 ) # ============================== # 3. 插入数据 # ============================== data = [ { "id": 1, "content": "RAG 是检索增强生成技术。", "category": "RAG", "vector": [0.10, 0.20, 0.30, 0.40], }, { "id": 2, "content": "Milvus 是一个向量数据库。", "category": "Milvus", "vector": [0.20, 0.30, 0.40, 0.50], }, { "id": 3, "content": "HNSW 是一种向量索引算法。", "category": "Milvus", "vector": [0.30, 0.40, 0.50, 0.60], }, { "id": 4, "content": "Embedding 可以将文本转换成向量。", "category": "Embedding", "vector": [0.40, 0.50, 0.60, 0.70], }, ] client.insert(collection_name=collection_name, data=data) # ============================== # 4. 加载 Collection（保险起见再显式加载一次） # ============================== # 用 create_collection 带 index_params 的方式通常已自动加载， # 但显式调用 load_collection 是幂等的，不会报错，可以确保万无一失。 client.load_collection(collection_name=collection_name) # ============================== # 5. 准备查询向量 # ============================== query_vector = [0.21, 0.31, 0.41, 0.51] # ============================== # 6. 执行向量搜索 # ============================== result = client.search( collection_name=collection_name, data=[query_vector], limit=3, output_fields=["id", "content", "category"], # 显式指定搜索参数，与索引的 metric_type 对应 search_params={"metric_type": "L2"}, ) # ============================== # 7. 输出搜索结果 # ============================== print("向量搜索结果：") print(f"查询向量：{query_vector}\n") # 为什么是两层循环?

<!-- page: 21 -->
- # 因为：data=[query_vector], 这里的 data,是一个列表，里面可以有多组查询向量

- # 每组查询向量又会召回自己的多个搜索结果向量 所以用了两层循环

- # 所以代码可以改为 for rank, hit in enumerate(result[0], start=1):

for hits in result: for rank, hit in enumerate(hits[0], start=1): print(f"--- 第 {rank} 名 ---") print("ID：", hit["id"]) print("距离：", hit["distance"]) print("内容：", hit["entity"]["content"]) print("分类：", hit["entity"]["category"]) print()

向量搜索结果： 查询向量：[0.21，0.31，0.41，0.51] 第1名--. ID:2 距离： 0.0003999992331955582 内容： Milvus是一个向量数据库。 分类： Milvus 第2名 ID:3 距离： 0.03240000829100609 内容: HNSW 是一种向量索引算法。 分类: Milvus 第3名 ID:1 距离： 0.048399992287158966 内容: RAG 是检索增强生成技术。 分类: RAG

(myenv）Ps D:\projects\项目阶段\Milvus>

## 6.6 更新数据

06_upsert_data.py

from pymilvus import MilvusClient, DataType

============================== # 1. 连接 Milvus # ============================== client = MilvusClient( uri="http://localhost:19530", token="root:Milvus", db_name="default", ) collection_name = "course_upsert_demo" # ============================== # 2. 创建 Collection # ============================== if client.has_collection(collection_name): client.drop_collection(collection_name)

schema = client.create_schema(auto_id=False, enable_dynamic_field=False)

3 610)

<!-- page: 22 -->
schema.add_field(field_name="id", datatype=DataType.INT64, is_primary=True) schema.add_field(field_name="content", datatype=DataType.VARCHAR, max_length=1000) schema.add_field(field_name="category", datatype=DataType.VARCHAR, max_length=100) schema.add_field(field_name="vector", datatype=DataType.FLOAT_VECTOR, dim=4) # 索引参数：创建时一并传入，Milvus 自动建索引并加载 index_params = client.prepare_index_params() index_params.add_index( field_name="vector", index_type="AUTOINDEX", metric_type="L2", ) client.create_collection( collection_name=collection_name, schema=schema, index_params=index_params, # ← 关键 ) # ============================== # 3. 插入原始数据 # ============================== data = [ { "id": 1, "content": "RAG 是一种 AI 技术。", "category": "RAG", "vector": [0.1, 0.2, 0.3, 0.4], } ] client.insert(collection_name=collection_name, data=data) # 确保已加载（幂等操作，安全） client.load_collection(collection_name=collection_name) # ============================== # 4. 查询原始数据 # ============================== result = client.query( collection_name=collection_name, filter="id == 1", output_fields=["id", "content", "category"], consistency_level="Strong", ) print("更新前：") for item in result: print(f" ID={item['id']} | 内容={item['content']} | 分类={item['category']}") # ============================== # 5. 使用 upsert 更新数据 # ============================== new_data = [ { "id": 1, "content": "RAG 是检索增强生成技术，可以结合外部知识增强大模型回答。", "category": "RAG", "vector": [0.11, 0.21, 0.31, 0.41], } ] client.upsert(collection_name=collection_name, data=new_data) client.load_collection(collection_name=collection_name)

============================== # 6. 再次查询 # ==============================

<!-- page: 23 -->
result = client.query( collection_name=collection_name, filter="id == 1", output_fields=["id", "content", "category"], consistency_level="Strong", ) print("\n 更新后：") for item in result: print(f" ID={item['id']} | 内容={item['content']} | 分类={item['category']}")

## 6.7 删除数据

07_delete_data.py

from pymilvus import MilvusClient, DataType

============================== # 1. 连接 Milvus # ============================== client = MilvusClient( uri="http://localhost:19530", token="root:Milvus", db_name="default", )

collection_name = "course_delete_demo"

============================== # 2. 创建 Collection # ============================== if client.has_collection(collection_name): client.drop_collection(collection_name)

schema = client.create_schema(auto_id=False, enable_dynamic_field=False)

schema.add_field(field_name="id", datatype=DataType.INT64, is_primary=True) schema.add_field(field_name="content", datatype=DataType.VARCHAR, max_length=1000) schema.add_field(field_name="category", datatype=DataType.VARCHAR, max_length=100) schema.add_field(field_name="vector", datatype=DataType.FLOAT_VECTOR, dim=4) # 索引参数：创建时一并传入 index_params = client.prepare_index_params() index_params.add_index( field_name="vector", index_type="AUTOINDEX", metric_type="L2", ) client.create_collection( collection_name=collection_name, schema=schema, index_params=index_params, # ← 关键 ) # ============================== # 3. 插入数据 # ============================== data = [ { "id": 1, "content": "RAG 是检索增强生成技术。", "category": "RAG",

<!-- page: 24 -->
"vector": [0.1, 0.2, 0.3, 0.4], }, { "id": 2, "content": "Milvus 是一个向量数据库。", "category": "Milvus", "vector": [0.2, 0.3, 0.4, 0.5], }, { "id": 3, "content": "Embedding 可以将文本转换成向量。", "category": "Embedding", "vector": [0.3, 0.4, 0.5, 0.6], }, ] client.insert(collection_name=collection_name, data=data) # 确保已加载（幂等） client.load_collection(collection_name=collection_name) # ============================== # 4. 查询删除前的数据 # ============================== result = client.query( collection_name=collection_name, filter="id >= 0", output_fields=["id", "content", "category"], consistency_level="Strong", ) print("删除前：") for item in result: print(f" ID={item['id']} | 内容={item['content']} | 分类={item['category']}") # ============================== # 5. 删除 ID = 2 的数据 # ============================== client.delete(collection_name=collection_name, filter="id == 2") # 删除后强制刷盘，确保立即可见（分布式 Milvus 需要） client.flush(collection_name=collection_name) # ============================== # 6. 查询删除后的数据 # ============================== result = client.query( collection_name=collection_name, filter="id >= 0", output_fields=["id", "content", "category"], ) print("\n 删除后：") for item in result: print(f" ID={item['id']} | 内容={item['content']} | 分类={item['category']}")

7. 索引

<!-- page: 25 -->
索引主要用于提升检索的速度，这一点和其他数据库也是一样的，而且索引有很多种。 通过代码感受使用索引之前和之后的查询速度

import time import numpy as np from pymilvus import MilvusClient, DataType # ============================================================ # 1. Milvus 连接 # ============================================================ client = MilvusClient( uri="http://localhost:19530", token="root:Milvus", db_name="default", ) # ============================================================ # 2. 实验参数 # ============================================================ NUM_VECTORS = 100_000 DIMENSION = 128 TOP_K = 10 TEST_ROUNDS = 100 # 测试的轮数 BATCH_SIZE = 5_000 # 每次插入的向量数量 COLLECTION_NAME = "benchmark_vector" # HNSW 参数 HNSW_M = 16 # 每个节点最大的连接数 HNSW_EF_CONSTRUCTION = 200 # 创建索引的时候候选节点的数量 HNSW_EF = 100 # HNSW 查询的时候，最多让算法“认真考虑”大约 100 个候选节点。 # ============================================================ # 3. 生成 10 万个向量 # ============================================================ print("=" * 70) print("1. 生成 10 万个向量") print("=" * 70) np.random.seed(42) vectors = np.random.random((NUM_VECTORS, DIMENSION)).astype(np.float32) ids = np.arange(NUM_VECTORS, dtype=np.int64) print(f"向量数量：{NUM_VECTORS:,}") print(f"向量维度：{DIMENSION}") print(f"数据大小：" f"{vectors.nbytes / 1024 / 1024:.2f} MB") # ============================================================ # 4. 固定 Query # # 两次实验必须使用完全相同的 Query # ============================================================ query_vector = np.random.random(DIMENSION).astype(np.float32) print("Query 已生成")

============================================================ # 5. 创建 Schema # ============================================================ def create_schema(): schema = client.create_schema( auto_id=False, enable_dynamic_field=False, ) schema.add_field( field_name="id", datatype=DataType.INT64, is_primary=True, ) schema.add_field( field_name="vector", datatype=DataType.FLOAT_VECTOR, dim=DIMENSION,

<!-- page: 26 -->
)

return schema

============================================================ # 6. 批量插入数据 # ============================================================ def insert_vectors(collection_name): print() print(f"开始向 {collection_name} 插入数据...") insert_start = time.perf_counter() # 获取当前时间 for start in range(0, NUM_VECTORS, BATCH_SIZE): end = min(start + BATCH_SIZE, NUM_VECTORS) batch_data = [ {"id": int(i), "vector": vectors[i].tolist()} for i in range(start, end) ] client.insert(collection_name=collection_name, data=batch_data) print(f"已插入：" f"{end:,}/{NUM_VECTORS:,}") insert_end = time.perf_counter() insert_time = insert_end - insert_start print(f"插入耗时：" f"{insert_time:.3f} 秒")

============================================================ # 7. 普通的搜索 # ============================================================ def flat_search(): return client.search( collection_name=COLLECTION_NAME, data=[query_vector.tolist()], limit=TOP_K, anns_field="vector", search_params={"metric_type": "L2", "params": {}}, ) # ============================================================ # 8. HNSW 搜索 # ============================================================ def hnsw_search(): return client.search( collection_name=COLLECTION_NAME, data=[query_vector.tolist()], limit=TOP_K, anns_field="vector", search_params={"metric_type": "L2", "params": {"ef": HNSW_EF}}, ) # ============================================================ # 9. 测试搜索耗时 # ============================================================ def benchmark_search(search_function): # -------------------------# 预热 # -------------------------print("开始预热...") for _ in range(10): search_function() print("预热完成") # -------------------------# 正式测试 # -------------------------times = [] print(f"开始正式测试 " f"{TEST_ROUNDS} 次...") for i in range(TEST_ROUNDS): start = time.perf_counter()

<!-- page: 27 -->
search_function() end = time.perf_counter() elapsed_ms = (end - start) * 1000 times.append(elapsed_ms) # -------------------------# 统计 # -------------------------avg = np.mean(times) p50 = np.percentile(times, 50) p95 = np.percentile(times, 95) p99 = np.percentile(times, 99) minimum = np.min(times) maximum = np.max(times) return { "avg": avg, "p50": p50, "p95": p95, "p99": p99, "min": minimum, "max": maximum, }

============================================================ # 10. 第一阶段：FLAT # ============================================================ print() print() print("=" * 70) print("第一阶段：FLAT 暴力搜索") print("=" * 70) # 如果之前存在，先删除 if client.has_collection(COLLECTION_NAME): print(f"发现旧 Collection，删除：" f"{COLLECTION_NAME}") client.drop_collection(COLLECTION_NAME) # -------------------------# 创建 FLAT Collection # -------------------------schema = create_schema() index_params = client.prepare_index_params() index_params.add_index( field_name="vector", index_type="FLAT", metric_type="L2", params={} ) client.create_collection( collection_name=COLLECTION_NAME, schema=schema, index_params=index_params ) print("FLAT Collection 创建完成") # -------------------------# 插入 10 万向量 # -------------------------insert_vectors(COLLECTION_NAME) # -------------------------# Flush # -------------------------print("Flush 数据...") client.flush(collection_name=COLLECTION_NAME) # -------------------------# Load # -------------------------print("加载 FLAT Collection...") client.load_collection(collection_name=COLLECTION_NAME) print("FLAT Collection 加载完成") # -------------------------# FLAT 搜索 # -------------------------print() print("开始 FLAT 搜索测试...")

<!-- page: 28 -->
flat_result = benchmark_search(flat_search) print() print("FLAT 测试完成") print(f"平均：{flat_result['avg']:.3f} ms") print(f"P50 ：{flat_result['p50']:.3f} ms") print(f"P95 ：{flat_result['p95']:.3f} ms") print(f"P99 ：{flat_result['p99']:.3f} ms") print(f"最小：{flat_result['min']:.3f} ms") print(f"最大：{flat_result['max']:.3f} ms") # ============================================================ # 11. 删除 FLAT Collection # ============================================================ print() print("=" * 70) print("删除 FLAT Collection") print("=" * 70) # 释放 Collection client.release_collection(collection_name=COLLECTION_NAME) # 删除 client.drop_collection(collection_name=COLLECTION_NAME) print("FLAT Collection 已删除") # ============================================================ # 12. 第二阶段：HNSW # ============================================================ print() print() print("=" * 70) print("第二阶段：HNSW") print("=" * 70) # -------------------------# 创建 HNSW Schema # -------------------------schema = create_schema() # -------------------------# 创建 HNSW Index # -------------------------index_params = client.prepare_index_params() index_params.add_index( field_name="vector", index_type="HNSW", metric_type="L2", params={"M": HNSW_M, "efConstruction": HNSW_EF_CONSTRUCTION}, ) client.create_collection( collection_name=COLLECTION_NAME, schema=schema, index_params=index_params ) print("HNSW Collection 创建完成") # -------------------------# 插入完全相同的 10 万向量 # -------------------------insert_vectors(COLLECTION_NAME) # -------------------------# Flush # -------------------------print() print("Flush 数据...") client.flush(collection_name=COLLECTION_NAME) # -------------------------# Load # -------------------------print("加载 HNSW Collection...") client.load_collection(collection_name=COLLECTION_NAME) print("HNSW Collection 加载完成") # -------------------------# HNSW 搜索 # -------------------------- print()

<!-- page: 29 -->
print("开始 HNSW 搜索测试...") hnsw_result = benchmark_search(hnsw_search) print() print("HNSW 测试完成") print(f"平均：{hnsw_result['avg']:.3f} ms") print(f"P50 ：{hnsw_result['p50']:.3f} ms") print(f"P95 ：{hnsw_result['p95']:.3f} ms") print(f"P99 ：{hnsw_result['p99']:.3f} ms") print(f"最小：{hnsw_result['min']:.3f} ms") print(f"最大：{hnsw_result['max']:.3f} ms") # ============================================================ # 13. 最终对比 # ============================================================ print() print() print("=" * 70) print("最终对比") print("=" * 70) print() print(f"数据量：" f"{NUM_VECTORS:,}") print(f"向量维度：" f"{DIMENSION}") print(f"Top K：" f"{TOP_K}") print(f"测试次数：" f"{TEST_ROUNDS}") print() print("-" * 70) print(f"{'指标':<15}" f"{'FLAT':>15}" f"{'HNSW':>15}") print("-" * 70) print( f"{'平均':<15}" f"{flat_result['avg']:>12.3f} ms" f"{hnsw_result['avg']:>12.3f} ms" ) print( f"{'P50':<15}" f"{flat_result['p50']:>12.3f} ms" f"{hnsw_result['p50']:>12.3f} ms" ) print( f"{'P95':<15}" f"{flat_result['p95']:>12.3f} ms" f"{hnsw_result['p95']:>12.3f} ms" ) print( f"{'P99':<15}" f"{flat_result['p99']:>12.3f} ms" f"{hnsw_result['p99']:>12.3f} ms" ) print( f"{'最小':<15}" f"{flat_result['min']:>12.3f} ms" f"{hnsw_result['min']:>12.3f} ms" ) print( f"{'最大':<15}" f"{flat_result['max']:>12.3f} ms" f"{hnsw_result['max']:>12.3f} ms" ) print("-" * 70) # ============================================================ # 14. 计算加速倍数 # ============================================================ speedup = flat_result["avg"] / hnsw_result["avg"] print() print(f"平均搜索耗时加速：" f"{speedup:.2f} 倍") print() print("=" * 70) print("实验完成") print("=" * 70)

======================================================================

1. 生成 10 万个向量

====================================================================== 向量数量：100,000

向量维度：128

<!-- page: 30 -->
数据大小：48.83 MB Query 已生成

====================================================================== 第一阶段：FLAT 暴力搜索 ====================================================================== FLAT Collection 创建完成 开始向 benchmark_vector 插入数据... 已插入：5,000/100,000 已插入：10,000/100,000 已插入：15,000/100,000 已插入：20,000/100,000 已插入：25,000/100,000 已插入：30,000/100,000 已插入：35,000/100,000 已插入：40,000/100,000 已插入：45,000/100,000 已插入：50,000/100,000 已插入：55,000/100,000 已插入：60,000/100,000 已插入：65,000/100,000 已插入：70,000/100,000 已插入：75,000/100,000 已插入：80,000/100,000 已插入：85,000/100,000 已插入：90,000/100,000 已插入：95,000/100,000 已插入：100,000/100,000 插入耗时：2.711 秒 Flush 数据... 加载 FLAT Collection... FLAT Collection 加载完成

开始 FLAT 搜索测试...

<!-- page: 31 -->
开始预热... 预热完成 开始正式测试 100 次... FLAT 测试完成 平均：60.418 ms P50 ：59.286 ms P95 ：76.125 ms P99 ：82.676 ms 最小：47.510 ms 最大：86.257 ms

====================================================================== 删除 FLAT Collection ====================================================================== FLAT Collection 已删除

====================================================================== 第二阶段：HNSW ======================================================================

HNSW Collection 创建完成

开始向 benchmark_vector 插入数据...

已插入：5,000/100,000 已插入：10,000/100,000 已插入：15,000/100,000 已插入：20,000/100,000 已插入：25,000/100,000 已插入：30,000/100,000 已插入：35,000/100,000 已插入：40,000/100,000 已插入：45,000/100,000 已插入：50,000/100,000 已插入：55,000/100,000 已插入：60,000/100,000 已插入：65,000/100,000 已插入：70,000/100,000

<!-- page: 32 -->
已插入：75,000/100,000 已插入：80,000/100,000 已插入：85,000/100,000 已插入：90,000/100,000 已插入：95,000/100,000 已插入：100,000/100,000 插入耗时：2.390 秒 Flush 数据... 加载 HNSW Collection... HNSW Collection 加载完成

开始 HNSW 搜索测试... 开始预热... 预热完成 开始正式测试 100 次...

HNSW 测试完成 平均：2.395 ms P50 ：2.273 ms P95 ：3.293 ms P99 ：4.140 ms 最小：1.689 ms 最大：4.187 ms ====================================================================== 最终对比 ====================================================================== 数据量：100,000 向量维度：128 Top K：10 测试次数：100 ---------------------------------------------------------------------指标 FLAT HNSW ---------------------------------------------------------------------平均 60.418 ms 2.395 ms

<!-- page: 33 -->
|P50|59.286 ms|2.273 ms|
|---|---|---|
|P95|76.125 ms|3.293 ms|
|P99|82.676 ms|4.140 ms|
|最小|47.510 ms|1.689 ms|
|最大|86.257 ms|4.187 ms|

平均搜索耗时加速：25.22 倍

======================================================================

实验完成

======================================================================

发现了有索引的时候的查询速度是普通查询的 30 倍。

## 7.1 HNSW 索引的原理（了解）

接下来是创建索引的过程

假设现在有 **5 个向量** ：

A B C D E 它们本质上都是一些数字，比如： A = [1, 1] B = [2, 1] C = [2, 2] D = [8, 8] E = [9, 8]

①第一个向量进来

先来了：A

没什么可比较的

②B 进来

现在：A 和 B

HNSW 会计算：距离(A, B)

假设结果：A ←→B = 1

于是认为它们比较近，就连起来：A ───B

**这就是建图。**

<!-- page: 34 -->
③C 进来

现在有：

A ─── B C C 来了以后，需要找到： “谁和C 比较近？”

于是计算：

C → A C → B 假设： C → A = 1.4 C → B = 1

那么 C 和 B 比较近。

于是：A ───B ───C

现在图变成这样。

④D 进来

D = [8,8]

现在它需要寻找自己的邻居。

于是计算：

D → A D → B D → C 假设： D → A = 10 D → B = 9 D → C = 8

发现 C 最近。

于是： A ───B ───C ───D

⑤E 进来

E = [9,8]

同样：

<!-- page: 35 -->
E → A E → B E → C E → D

发现：

E → D = 1 于是：A ───B ───C ───D ───E

## 7.2 现在应该开始看到一个规律了

**HNSW 建索引，本质上就是：** 一个向量一个向量地加入图中，然后给它寻找合适的邻居，建立连接。

最终：A ───B ───C ───D ───E

这就是一张图。

## 7.3 但是真正的 HNSW 没这么简单

如果只有：A ───B ───C ───D ───E

有 100 万个向量的时候，可能效率还是不好。

所以 HNSW 加了一个非常重要的东西：

## 7.4 “随机分层”

例如：

第 2 层：A ───────── D 第 1 层： A ─── C ─── D ─── E 第 0 层： A ─ B ─ C ─ D ─ E ─ F ─ G ─ H

注意： **不是每个节点都出现在每一层。**

有些节点只有：第 0 层

## 7.5 为什么一个节点会出现在多层？

你可以简单理解为： 给每个向量随机抽一个“等级”。

<!-- page: 36 -->
例如：

A →等级 2 B →等级 0 C →等级 1 D →等级 2 E →等级 0 F →等级 0 G →等级 1 H →等级 0

于是：

### 7.5.1 第0 层

所有节点都有：A B C D E F G H

### 7.5.2 第1 层

只有等级 ≥1 的：A C D G

### 7.5.3 第2 层

只有等级 ≥2 的：A D

于是：

Level 2： A ───────── D

Level 1： A ── C ───── D ── G

Level 0：A-B-C-D-E-F-G-H

这就是 HNSW 的“分层”。

## 7.6 然后每一层内部也要建立连接

比如：Level 0：A B C D E F G H

根据向量之间的距离建立邻居关系。

可能变成：

A ─ B ─ C ─ D │ │ │ E ─ F ─ G ─ H

Level 1：A ───C ───D ───G

<!-- page: 37 -->
Level 2：A ─────────────D

于是完整的 HNSW：

Level 2：

A ───────────── D │ │ │ │ Level 1： A ─── C ─── D ─── G │ │ │ │ │ │ │ │ Level 0： A ─ B ─ C ─ D ─ E ─ F ─ G ─ H

- **7.7 现在可以把“建立 HNSW 索引”理解成 3 件事**

- 7.7.1 第一件事：把向量一个个放进来

A B C D E ... 100 万个

- 7.7.2 第二件事：给每个向量找邻居

例如：

C │ ├── B ├── D └── E

这些连接就是 **Edge（边）** 。

### 7.7.3 第三件事：把一些节点放到更高层

Level 2：少量节点 Level 1：较多节点 Level 0：全部节点

最终得到： 一张多层的、节点之间有连接关系的图。

<!-- page: 38 -->
## 7.8 这时候再看 M 就非常容易理解了

比如：M = 16

可以先粗略理解成： 一个节点最多保留大约16 个邻居连接。

例如：

B │ C ───A─── D │ E

A 不可能把所有 100 万个节点都连起来。

而是：

A │ ├── B ├── C ├── D └── E

只保留有限数量的邻居。

这样图才不会变成一团乱麻。

## 7.9 现在终于可以把整个过程串起来了

### 7.9.1 建索引：

100 万个向量 ↓ 一个一个加入 ↓ 寻找附近的向量 ↓ 建立连接（边） ↓ 部分节点进入更高层 ↓ 形成多层图 ↓ HNSW

### 7.9.2 查询：

Q ↓ 进入最高层 ↓ 沿着图寻找更近的节点 ↓ 下降一层 ↓ 继续寻找

<!-- page: 39 -->
↓ 下降到第 0 层 ↓ 得到 Top K

###### 还有一个非常关键的地方我刚才故意没展开：

实际 HNSW **不是“新节点来了，就把它和所有 100 万个向量都计算距离，然后选最近的 M 个”** 。

如果这么干，建索引也会非常慢。

它实际上会利用 **已经建立好的 HNSW 图来寻找新节点的邻居** 。

也就是说：

新向量 ↓ 利用已有的图找到“可能的邻居” ↓ 从候选邻居中选择合适的节点 ↓ 建立连接

###### 这一步才是 HNSW 建图真正精妙的地方

## 7.10 总结：

**Hierarchical Navigable Small World** 就是：一种 分层的 、 可导航的 、基于 小世界网络 特性的图索引结构。它通过多层图

实现“先粗后细”的搜索策略，在高维向量检索中兼顾了速度和召回率。

索引建立完毕之后后续搜索 一个向量要去数据库中查找与他最相似的 ·从最高层开始比较 找到一个离他最近的比如 B 节点。

·降层搜索，以 B 为入口，继续找离他最近的 比如 H

·降层

·0 层的时候要多个候选 ef 的值，之后再从 ef 中返回 top-k

·最终提高了检索的速度。

还有其他索引，比如倒排索引。

简历技巧：熟悉使用 Milvus , 比如理解 HNSW 索引的原理。

# 8. Embedding+Milvus

我们之前的操作是向量是使用 python 随机生成的，但是实际的场景需要用到 Embedding 模型对数据进行向量化之后再存 入到数据。

把词嵌入模型生成的模型存入到向量数据库

##### 11_Embadding_milvus .py

"""

## 5.2 Embedding + Milvus 案例（适配本地模型 + 远程 Milvus 服务）

<!-- page: 40 -->
依赖： pip install pymilvus sentence-transformers torch """

import os

from pymilvus import MilvusClient, DataType from sentence_transformers import SentenceTransformer

================================================== # 0. 全局配置 # ================================================== COLLECTION_NAME = "embedding_demo"

你本地的模型路径（HuggingFace 缓存格式的目录） MODEL_PATH = r"D:\projects\项目阶段 \rag\models\models--sentence-transformers--paraphrase-multilingual-MiniLM-L12-v2\snapshots\e8f8c211226b894fcb81acc 59f3b34ba3efd5f42"

准备一些语义相近的文本 # 最后被转换成向量存入到 Milvus 的向量数据库中 DOCUMENTS = [ "Milvus 是一个开源的向量数据库，专为 AI 应用设计。", "向量数据库用于存储和检索高维向量嵌入。", "人工智能正在改变各行各业。", "机器学习模型需要大量数据进行训练。", "Python 是数据科学中最流行的编程语言之一。", "深度学习是机器学习的一个分支，使用多层神经网络。", "自然语言处理让计算机理解和生成人类语言。", "检索增强生成结合了检索和生成模型，提高回答准确性。", ]

================================================== # 1. 加载本地嵌入模型 # ================================================== # 说明：给出的路径是 HuggingFace 的缓存目录格式 # models--sentence-transformers--paraphrase-multilingual-MiniLM-L12-v2 # 它的真实模型文件在 snapshots/<hash>/ 子目录里 # # 两种情况： # A. 如果你用 sentence-transformers 直接加载，传"模型名"即可，它会自动找缓存 # B. 如果要指定本地目录，需要指向 snapshots/<hash> 这一级 # 方案 A（推荐）：直接用模型名，sentence-transformers 会去 HF 缓存目录找 # 前提：已设置 HF_HOME 或默认缓存路径 ~/.cache/huggingface # 原始 Transformer 模型输出的通常不是“一个句子的最终向量”，而是一堆 Token 的向量； # 等价于之前 embedding_model = SentenceTransformer(MODEL_PATH, device="cpu") # 有 GPU 改 "cuda" # 确认维度 sample = embedding_model.encode(["测试文本"], normalize_embeddings=True) # 打印的维度是 384 维 这个维度就是模型本身就是这个参数 DIM = sample.shape[1] print("========== 嵌入模型初始化 ==========") print(f"向量维度: {DIM}") # ================================================== # 2. 连接 Milvus（你的服务端配置） # ================================================== client = MilvusClient( uri="http://localhost:19530", token="root:Milvus", db_name="default", ) print("\n========== 已连接 Milvus ==========")

<!-- page: 41 -->
================================================== # 3. 创建 Collection # ================================================== if client.has_collection(COLLECTION_NAME): client.drop_collection(COLLECTION_NAME)

schema = client.create_schema(auto_id=False, enable_dynamic_field=False) schema.add_field(field_name="id", datatype=DataType.INT64, is_primary=True) schema.add_field(field_name="text", datatype=DataType.VARCHAR, max_length=500) schema.add_field(field_name="vector", datatype=DataType.FLOAT_VECTOR, dim=DIM)

client.create_collection(collection_name=COLLECTION_NAME, schema=schema) print("\n========== Collection 创建成功 ==========")

================================================== # 4. 创建索引 # ================================================== index_params = client.prepare_index_params() index_params.add_index( field_name="vector", index_type="HNSW", metric_type="COSINE", params={"M": 16, "efConstruction": 200}, ) client.create_index( collection_name=COLLECTION_NAME, index_params=index_params, ) print("========== 索引创建成功（HNSW / COSINE）==========") # ================================================== # 5. 生成嵌入 + 插入 # ================================================== # normalize_embeddings=True 让向量归一化，配合 COSINE 效果更好 embeddings = embedding_model.encode(DOCUMENTS, normalize_embeddings=True)

print(f"\n========== 嵌入生成示例 ==========") print(f"原文: {DOCUMENTS[0]}") print(f"向量维度: {embeddings.shape[1]}") print(f"前 5 个值: {embeddings[0][:5]}") data = [ { "id": i, "text": DOCUMENTS[i], "vector": embeddings[i].tolist(), } for i in range(len(DOCUMENTS)) ]

client.insert(collection_name=COLLECTION_NAME, data=data) client.load_collection(collection_name=COLLECTION_NAME) print(f"\n========== 插入 {len(DOCUMENTS)} 条数据成功 ==========")

================================================== # 6. 语义搜索 # ================================================== query = "什么工具可以用来存储 AI 的向量表示？" query_embedding = embedding_model.encode([query], normalize_embeddings=True) # 搜索 result = client.search(

<!-- page: 42 -->
collection_name=COLLECTION_NAME, data=query_embedding.tolist(), limit=3, output_fields=["text"], search_params={"metric_type": "COSINE", "params": {"ef": 64}}, )

print(f"\n========== 语义搜索 ==========") print(f"查询: {query}\n") for rank, hit in enumerate(result[0], start=1): print(f" 第{rank}名 | 相似度={hit['distance']:.4f} | {hit['entity']['text']}")

================================================== # 7. 更多查询 # ================================================== print("\n========== 更多查询示例 ==========") for q in ["开源向量数据库有哪些？", "怎么让 AI 回答更准确？", "神经网络是什么？"]: q_emb = embedding_model.encode([q], normalize_embeddings=True) res = client.search( collection_name=COLLECTION_NAME, data=q_emb.tolist(), limit=2, output_fields=["text"], search_params={"metric_type": "COSINE", "params": {"ef": 64}}, ) print(f"\n 查询: {q}") for rank, hit in enumerate(res[0], start=1): print(f" 第{rank}名 | 相似度={hit['distance']:.4f} | {hit['entity']['text']}") client.close() print("\n========== 执行完成 ==========")

# 9. LangChain+Milvus

前面对 Milvus 的操作都是 python 代码实现，现在要使用 LangChain 来辅助实现数据库的操作。

前面手写了 create_collection 、 create_index 、 load_collection 、 insert 、 search ， LangChain 一行 Milvus.from_documents() 全干 完了。这里要讲的核心不是 API，而是：

LangChain 替你做了哪些事 （建表、建索引、加载、批量插入）

它 没替你做什么 （分块策略、embedding 选择、filter 设计） 什么时候该用封装、什么时候该回到 pymilvus 手写

"""

## 5.3 LangChain + Milvus 案例

依赖： pip install langchain-milvus sentence-transformers """

import os

这里的 Milvus 和前面的有区别，langchain 对其进行了封装，提供了接口，方便使用 from langchain_milvus import Milvus from langchain_core.documents import Document

<!-- page: 43 -->
from sentence_transformers import SentenceTransformer

================================================== # 0. 全局配置 # ==================================================

COLLECTION_NAME = "langchain_demo"

MODEL_PATH = r"D:\projects\项目阶段

\rag\models\models--sentence-transformers--paraphrase-multilingual-MiniLM-L12-v2\snapshots\e8f8c211226b894fcb81acc 59f3b34ba3efd5f42"

DOCUMENTS = [

"Milvus 是一个开源的向量数据库，专为 AI 应用设计。", "向量数据库用于存储和检索高维向量嵌入。", "人工智能正在改变各行各业。", "机器学习模型需要大量数据进行训练。", "Python 是数据科学中最流行的编程语言之一。", "深度学习是机器学习的一个分支，使用多层神经网络。", "自然语言处理让计算机理解和生成人类语言。",

"检索增强生成结合了检索和生成模型，提高回答准确性。", ]

================================================== # 1. 加载本地嵌入模型

==================================================

base_model = SentenceTransformer(MODEL_PATH, device="cpu") DIM = base_model.get_sentence_embedding_dimension()

print(f"========== 模型加载完成 ==========") print(f"维度: {DIM}")

================================================== # 2. 包装成 LangChain 的 Embeddings 接口 # ================================================== # LangChain 需要的是 Embeddings 接口，不是原生 SentenceTransformer # 自己包一下，避免额外依赖 # Embeddings 抽象基类有接口 from langchain_core.embeddings import Embeddings

适配器模式 # 在原始模型外面套了一层： # ┌──────────────────────────────┐ # │ LocalEmbeddings │←LangChain 接口适配层 # │ │ # │ ┌──────────────────────┐ │ # │ │SentenceTransformer │ ←------- 真正的模型 # │ │ base_model │ │ # │ └──────────────────────┘ │ # LocalEmbeddings 继承了 LangChain 的 Embeddings 抽象基类。

LocalEmbeddings 继承了 Embeddings class LocalEmbeddings(Embeddings): def __init__(self, model): self.model = model

def embed_documents(self, texts): # 把字符串转为向量 return self.model.encode(texts, normalize_embeddings=True).tolist()

def embed_query(self, text): # 把字符串转为向量 return self.model.encode([text], normalize_embeddings=True)[0].tolist()

<!-- page: 44 -->
embeddings = LocalEmbeddings(base_model)

================================================== # 3. 准备 Document 对象 # ================================================== # LangChain 的核心数据单元是 Document，不是裸字符串 # page_content 存正文，metadata 存可过滤的元数据 # 默认会给 3 个字段 text 存的文本 vector 存的向量 pk 是主键 docs = [ Document( page_content=text, # 给这段文档附加一些“标签/属性信息”，用于后续过滤、追踪、展示，而不是用于语义向量本身。 metadata={ "source": "demo", "index": i, }, ) for i, text in enumerate(DOCUMENTS) ] print(f"\n========== 准备 {len(docs)} 条 Document ==========") # ================================================== # 4. 一行完成：建表 + 建索引 + 加载 + 插入 # ================================================== print("\n========== 调用 from_documents ==========") # 把 Documents → 向量化 → 存进 Milvus → 创建一个可以继续操作 Milvus 的对象，然后把这个对象返回给你 # 返回的这个 vector_store 对象本身就是 LangChain 提供的对象。 vector_store = Milvus.from_documents( documents=docs, embedding=embeddings, collection_name=COLLECTION_NAME, connection_args={ "uri": "http://localhost:19530", "token": "root:Milvus", "db_name": "default", }, index_params={ "index_type": "HNSW", "metric_type": "COSINE", "params": {"M": 16, "efConstruction": 200}, }, drop_old=True, # 如果已存在则删除重建 consistency_level="Strong", # 要求强一致性 ) print("========== 完成 ==========") print("from_documents 内部执行了：") print(" 1. 连接 Milvus") print(" 2. 检查/创建 Collection（自动推断 schema）") print(" 3. 创建 HNSW 索引") print(" 4. load_collection 到内存") print(" 5. 批量插入向量和文本") # ================================================== # 5. 语义搜索 # ================================================== query = "什么工具可以用来存储 AI 的向量表示？" results = vector_store.similarity_search_with_score(query, k=3) print(f"\n========== 语义搜索 ==========")

<!-- page: 45 -->
print(f"查询: {query}\n")

for rank, (doc, score) in enumerate(results, start=1): print(f" 第{rank}名 | 相似度={score:.4f} | {doc.page_content}") print(f" metadata={doc.metadata}") # ================================================== # 6. 带过滤条件的搜索 # ================================================== # 这是手写 pymilvus 时最容易被忽略的部分： # LangChain 把 metadata 自动映射为 Milvus 的 filter 表达式 results_filtered = vector_store.similarity_search_with_score( query, k=3, expr="source == 'demo' AND index < 5", # Milvus 原生表达式语法 ) print(f"\n========== 带过滤的搜索 ==========") print(f"过滤条件: source='demo' AND index < 5\n") for rank, (doc, score) in enumerate(results_filtered, start=1): print(f" 第{rank}名 | 相似度={score:.4f} | {doc.page_content}") print(f" index={doc.metadata['index']}") # ================================================== # 7. 转成 Retriever（对接 LangChain 链） # ================================================== retriever = vector_store.as_retriever( search_type="similarity", search_kwargs={"k": 2, "expr": "source == 'demo'"}, ) retrieved = retriever.invoke("AI 是怎么工作的？") print(f"\n========== Retriever 输出 ==========") for i, doc in enumerate(retrieved, start=1): print(f" {i}. {doc.page_content}") # ================================================== # 8. 收尾 # ================================================== print("\n========== 执行完成 ==========") print(""" LangChain 替你做了什么： ✅ 连接 Milvus ✅ 自动创建 Collection（根据 Document 和 embedding 推断 schema） ✅ 自动创建 HNSW 索引（metric_type 可在 index_params 中指定） ✅ 自动 load_collection ✅ 批量插入（含向量生成和文本存储） ✅ metadata 自动映射为可过滤字段 ✅ 提供 Retriever 接口对接 LangChain 链 LangChain 没替你做什么： ❌ 分块策略（chunk_size / overlap）—— 仍需自己调 ❌ Embedding 模型选择 —— 仍需自己选 ❌ Filter 表达式设计 —— 仍需自己写 expr ❌ ef 搜索参数调优 —— 仍需理解 HNSW """) DIM = base_model.get_sentence_embedding_dimension() ========== 模型加载完成 ========== 维度: 384 ========== 准备 8 条 Document ==========

<!-- page: 46 -->
========== 调用 from_documents ========== ========== 完成 ========== from_documents 内部执行了： 1. 连接 Milvus 2. 检查/创建 Collection（自动推断 schema） 3. 创建 HNSW 索引 4. load_collection 到内存 5. 批量插入向量和文本 ========== 语义搜索 ========== 查询: 什么工具可以用来存储 AI 的向量表示？ 第 1 名 | 相似度=0.5504 | 人工智能正在改变各行各业。 metadata={'source': 'demo', 'index': 2, 'pk': 469407269154857409} 第 2 名 | 相似度=0.4815 | Milvus 是一个开源的向量数据库，专为 AI 应用设计。 metadata={'source': 'demo', 'index': 0, 'pk': 469407269154857407} 第 3 名 | 相似度=0.4544 | 向量数据库用于存储和检索高维向量嵌入。 metadata={'source': 'demo', 'index': 1, 'pk': 469407269154857408} ========== 带过滤的搜索 ========== 过滤条件: source='demo' AND index < 5 第 1 名 | 相似度=0.5504 | 人工智能正在改变各行各业。 index=2 第 2 名 | 相似度=0.4815 | Milvus 是一个开源的向量数据库，专为 AI 应用设计。 index=0 第 3 名 | 相似度=0.4544 | 向量数据库用于存储和检索高维向量嵌入。 index=1 ========== Retriever 输出 ========== 1. 人工智能正在改变各行各业。 2. Milvus 是一个开源的向量数据库，专为 AI 应用设计。 ========== 执行完成 ========== LangChain 替你做了什么： ✅ 连接 Milvus ✅ 自动创建 Collection（根据 Document 和 embedding 推断 schema） ✅ 自动创建 HNSW 索引（metric_type 可在 index_params 中指定） ✅ 自动 load_collection ✅ 批量插入（含向量生成和文本存储） ✅ metadata 自动映射为可过滤字段 ✅ 提供 Retriever 接口对接 LangChain 链 LangChain 没替你做什么： ❌ 分块策略（chunk_size / overlap）—— 仍需自己调 ❌ Embedding 模型选择 —— 仍需自己选 ❌ Filter 表达式设计 —— 仍需自己写 expr ❌ ef 搜索参数调优 —— 仍需理解 HNSW ❌ 数据生命周期管理 —— 仍需自己规划

作业：

- 课堂中的所有案例效果要实现

- 代码基本流程逻辑要理解

- 思维导图

10. 混合检索与进阶能力

<!-- page: 47 -->
## 10.1 为什么需要混合检索

纯向量检索可能不擅长：

- 精确产品型号

- 人名

- API 名称

- 错误码

- 法条编号

纯关键词检索可能不擅长：

- 同义表达

- 口语问题

- 语义改写

因此可以组合：

Plaintext Dense Vector Search + Sparse/BM25 Search ↓ Weighted Rank 或 RRF ↓ 统一候选结果

## 10.2 BM25 全文检索

Milvus 支持基于 BM25 的全文检索能力。其基本过程是：

Plaintext 原始文本 ↓Analyzer 词项 ↓BM25 Function 稀疏向量 ↓ 稀疏索引与检索

适合：

- 专有名词

- 精确术语

- 错误码

- 课程中的技术名称

<!-- page: 48 -->
## 10.3 Hybrid Search

混合检索可以同时发起多个 ANN 搜索请求，再使用排序器融合结果。

常见融合策略：

- Weighted Rank

- RRF，Reciprocal Rank Fusion

工程上需要评估：

- 向量召回权重

- 关键词召回权重

- 各自 TopK

- 融合后 TopK

- 是否继续使用 Reranker

## 10.4 多向量字段

一条数据可以根据业务保存多个向量字段，例如：

Plaintext title_embedding content_embedding image_embedding

使用场景：

- 标题和正文分别检索

- 文本与图片跨模态检索

- 多种 Embedding 模型组合

多向量会增加存储、索引、写入和调优复杂度，不应为了“技术高级”而使用。

# 11. 面试高频题

# 1. 什么是向量数据库？

参考回答：

向量数据库是专门用于保存、索引和检索高维向量的数据系统。它通过相似度度量和 _ANN_ 索引，从大量向量中快速找到与查询向量最接 近的数据，常用于 _RAG_ 、语义搜索、推荐和多模态检索。

# 2. Milvus 在 RAG 中处于什么位置？

参考回答：

_Milvus_ 位于 _RAG_ 的检索层。离线阶段保存文档 _Chunk_ 的向量和元数据；在线阶段接收问题向量，结合权限与业务过滤召回相关知识。 召回结果通常还会经过重排，再提供给 _LLM_ 生成答案。

<!-- page: 49 -->
# 3. Milvus 与 MySQL 有什么区别？

###### 参考回答：

_MySQL_ 擅长结构化数据、精确条件查询和事务； _Milvus_ 擅长高维向量的相似度搜索。真实项目中两者通常配合使用： _MySQL_ 保存业务 事实和文档状态， _Milvus_ 保存 _Chunk_ 向量和检索元数据。

# 4. Milvus 与 Elasticsearch 有什么区别？

###### 参考回答：

_Elasticsearch_ 传统优势是倒排索引和关键词检索， _Milvus_ 的核心优势是大规模向量检索。现代系统都在扩展混合能力，因此选型不能只 看是否支持向量，还要比较规模、延迟、运维、过滤、全文检索和团队经验。 _RAG_ 中也可以组合关键词与向量检索。

# 5. COSINE、L2 和 IP 如何选择？

###### 参考回答：

我会优先遵循 _Embedding_ 模型的官方建议。文本语义检索常用 _COSINE_ ； _L2_ 衡量欧氏距离； _IP_ 同时受方向和模长影响，归一化后可能 与 _Cosine_ 排序等价。不能只凭习惯选择，还需要通过真实评估集验证。

# 6. 为什么向量维度必须一致？

###### 参考回答：

向量距离只能在相同维度、兼容向量空间中计算。 _Milvus Collection_ 的向量字段会固定维度，写入和查询向量必须匹配。即使维度相同， 不同 _Embedding_ 模型产生的向量空间也不一定兼容。

# 7. 什么是 ANN？

###### 参考回答：

_ANN_ 是近似最近邻搜索。它不与全部向量逐个精确比较，而是通过索引快速定位候选，用少量精度损失换取显著的查询性能，适合大规模 向量搜索。

# 8. HNSW 有哪些核心参数？

###### 参考回答：

_HNSW_ 常见参数有 _M_ 、 _efConstruction_ 和 _ef_ 。 _M_ 控制图连接密度； _efConstruction_ 控制建图时的候选范围； _ef_ 控制查询时的搜索宽度。 参数增大通常有利于召回，但会增加内存、构建时间或查询延迟，需要通过评估集调优。

# 9. Collection 和 Partition 有什么区别？

###### 参考回答：

_Collection_ 定义一类数据的 _Schema_ 和索引，是主要的数据组织单位； _Partition_ 是 _Collection_ 内部的数据划分方式，可以帮助管理或缩 小搜索范围。是否使用 _Partition_ 应根据数据规模、隔离和查询模式决定。

<!-- page: 50 -->
# 10. Search 和 Query 有什么区别？

###### 参考回答：

_Search_ 根据查询向量执行相似度检索； _Query_ 根据主键或标量条件获取数据，不进行向量相似度计算。

# 11. 为什么需要元数据过滤？

###### 参考回答：

语义相似不代表业务上允许访问。元数据过滤用于限制租户、权限、课程、时间、文档状态和数据来源，既能提高结果相关性，也能避免 跨用户或跨业务的数据泄露。

# 12. 文档更新后如何处理向量？

###### 参考回答：

文本变化后需要重新切分并生成向量。系统应通过 _document_id_ 、 _chunk_id_ 和版本号定位旧数据，执行删除、失效或版本切换，再写入 新数据，并验证数量和检索效果。大型系统还需要任务幂等和失败重试。

# 13. RAG 检索效果差如何排查？

###### 参考回答：

我会按数据、解析、切分、 _Embedding_ 、索引与 _Metric_ 、过滤、 _TopK_ 、混合检索、重排的顺序排查。先确认正确知识是否进入候选集，再 检查排序和生成。不能一看到结果差就只调向量数据库参数。

# 14. 为什么需要 Reranker？

###### 参考回答：

向量数据库负责高效召回，目标是尽量不要漏掉相关内容； _Reranker_ 对较小候选集进行更精细的相关性判断。常见流程是 _Milvus_ 召回 _20_ 条，重排后保留 _5_ 条给 _LLM_ ，从而平衡速度和精度。

# 15. Milvus Lite 能直接用于生产吗？

###### 参考回答：

_Milvus Lite_ 适合本地学习、原型和小型嵌入式场景。生产选型需要根据数据规模、并发、可用性、备份、监控和扩展要求评估 _Standalone_ 、 _Distributed_ 或托管服务，不能仅因为本地 _Demo_ 能运行就直接上线。

# 16. 如何设计多租户知识库？

###### 参考回答：

我会先评估数据规模、隔离级别和查询模式，再选择数据库、 _Collection_ 、 _Partition_ 、分区键或 _tenant_id_ 过滤。无论采用哪种方式，权限 条件都应由服务端根据认证身份生成，同时建立隔离测试，避免只依赖前端传参。

<!-- page: 51 -->
