<!-- page: 1 -->
# 1. 【熟悉】docker 产生的背景

Docker 是这几年比较热门的话题（现在还有 k8s **Kubernetes** ），Docker 也是一种 **云开发** 的技术。

在进一步分析 Docker 用法之前首先来思考一个问题:

- |-如果要想进行项目的生产环境部署，传统的做法可能是这样进行处理的:

- |-开发者自己的电脑上有一套完整的运行环境配置，包括:JDK、开发工具、Tomcat、MySQL 等;

- |-项目如果要进行上线部署，那么会由开发者自己将程序打成一个 war 或者是 jar 文件包，而后将这个项

目的文件交给运维，运维将项目部署上线。

###### 实际的项目开发与发布环节

Tomcat 8.0 JDK1.7 MySQL5.0 重新配置 Tomcat9 JDK1.8 Tomcat9 MySQL5.6 JDK1.8 MySQL5.6 Tomcat8.0 JDK1.7 MySQL5.0 Java

# 2. 云开发技术相关概念（扩展）

**云开发技术** 就是我们经常听到的 **云计算技术** ，docker 容器化技术属于云计算领域的一部分，提到云计

算会看到几个概念 **IAAS PAAS SAAS IAAS（infra structure as a service）:**

提供基础设施、包括虚拟化的计算资源、存储和网络

用户需要自行管理操作系统、应用程序以及数据

举例：阿里云的 ECS 就是属于一种基础设施提供硬件但是不提供软件 **PASS（platform as a service）** :除了基础设施之外 提供了开发和部署应用程序的环境，包括开发工具

(jdk)、数据库管理系统（mysql）、运行时环境等等

举例：华为云提供的 Cloud foundry,可以让开发人员轻松构建部署应用程序，而不需要担心基础设 施和运行是需要的一些其他服务。 **SAAS (software as a service)** :提供了在线应用程序，用户直接通过互联网就可以访问使用，用户不需要 安装维护或者管理软件 这里说的不需要安装强调的是后端服务作为用户不用管，但是用户要使用的话要 安装客户端。 **举例** ：企业微信、和人微信、百度云网盘

<!-- page: 2 -->
有一些公司开发一套程序部署出来，提供给多个商家去用，有一些外卖平台。

# 3. 【熟悉】Docker 简介

Docker 的思想来自于集装箱，集装箱解决了什么问题？在一艘大船上，可以把货物规整的摆放起来。并 且各种各样的货物被集装箱标准化了，集装箱和集装箱之间不会互相影响。

那么我就不需要专门 运送水果的船 和 专门运送化学品的船了。只要这些货物在集装箱里封装的好 好的，就可以用一艘大船把他们都运走。docker 就是类似的理念，现在都是云计算时代了，云计算就好比大 货轮，docker 就是集装箱。

## 3.1 不同的应用程序可能会有不同的应用环境

比如.net 开发的网站和 php 开发的网站依赖的软件就不一样，如果把他们依赖的软件都安装在一个服务 器上就要调试很久，而且很麻烦，还会造成一些冲突，这个时候你就要隔离.net 开发的网站和 php 开发的网 站。常规来讲，我们可以在服务器上创建不同的虚拟机在不同的虚拟机上放置不同的应用，但是虚拟机开销 比较高。docker 可以替代虚拟机隔离应用环境的功能，并且开销比虚拟机小，小就意味着省钱了。

## 3.2 你开发软件的时候用的是 Ubuntu

但是运维管理的都是 centos，运维在把你的软件从开发环境转移到生产环境的时候就会遇到一些 Ubuntu 转 centos 的问题，比如：有个特殊版本的数据库，只有 Ubuntu 支持，centos 不支持，在转移的过程当中运 维就得想办法解决这样的问题。这时候要是有 docker 你就可以把开发环境直接封装转移给运维，运维直接部 署你给他的 docker 就可以了。而且部署速度快。

## 3.3 在服务器负载方面

Docker 官网：https://www.docker.com/

如果你单独开一个虚拟机，那么虚拟机会占用空闲内存的，docker 部署的话，这些内存就会利用起来。总 之 docker 就是集装箱原理。

# docker

4. 【掌握】docker 的安装

- **4.1 docker 官网**

官网 http://www.docker.com

- **4.2 安装前说明**

### 4.2.1 CentOS Docker 安装

Docker 支持以下的 CentOS 版本：CentOS 7 (64-bit)

<!-- page: 3 -->
### 4.2.2 前提条件

CentOS 发行版本中的内核支持 Docker。

Docker 运行在 CentOS 7 上，要求系统为 64 位、系统内核版本为 3.10 或以上。[我们基于 7 以上的版 本来讲的哦]

### 4.2.3 查看自己的内核

uname 命令用于打印当前系统相关信息（内核版本号、硬件架构、主机名称和操作系统类型等）。

###### uname -r

版本 OK 木有问题

### 4.2.4 卸载旧版本

###### yum remove docker \

**docker-client \** **docker-client-latest \** **docker-common \** **docker-latest \** **docker-latest-logrotate \** **docker-logrotate \** **docker-engine**

## 4.3 ✅ 步骤

### 4.3.1 卸载旧版本

yum remove -y docker \ docker-client \ docker-client-latest \ docker-common \ docker-latest \ docker-latest-logrotate \ docker-logrotate \ docker-engine

### 4.3.2 安装依赖

<!-- page: 4 -->
yum install -y yum-utils device-mapper-persistent-data lvm2

### 4.3.3 添加Docker 官方仓库（用阿里云镜像）

yum-config-manager \

--add-repo \

https://mirrors.aliyun.com/docker-ce/linux/centos/docker-ce.repo

### 4.3.4 安装Docker CE

yum install -y docker-ce docker-ce-cli containerd.io

### 4.3.5 启动Docker

systemctl start docker

systemctl enable docker

### 4.3.6 验证

docker version

##### � 正常你会看到：

Version: 24.x 或更高

## 4.4 ✅ （强烈建议）配置镜像加速

不然拉镜像会很慢：

tee /etc/docker/daemon.json <<-'EOF'

EOF

{ "registry-mirrors": [ "https://docker.m.daocloud.io",

"https://registry.cn-hangzhou.aliyuncs.com"

] }

<!-- page: 5 -->
systemctl restart docker 验证中 :libxml2-python-2.9.1-6.e17_9.6.x86_64 验证中 :python-ipaddress-1.0.16-2.el7.noarch 验证中 : PyYAML-3.10-11.e17.x86_64 验证中 :usermode-1.111-6.e17.x86_64 验证中 : 1ibcgroup-0.41-21.el7.x86 64 验证中 :1ibxm12-2.9.1-6.e17.5.x86 64 已安装： docker.x86_64 2:1.13.1-209.git7d71120.e17.centos

### 4.4.1 启动docker

systemctl start docker systemctl enable docker** 一旦虚拟开启之后就自动启动 **docker

### 4.4.2 查看版本

###### docker version

### 4.4.3 测试运行nginx

我们接下来使用 docker 来部署一个 nginx 服务（你回忆一下之前我们安装部署安装 nginx 的步骤很复杂） **docker run --name nginx -p 81:80 -d nginx**

**docker run ：表示要在 docker 容器中启动一个服务 --name: 要启动的服务的名字 -p:指定端口映射关系 81:80：访问 81 端口会映射到 docker 内部服务的 80 端口**

**-d nginx: 表示要使用的镜像,运行一个实例需要一个镜像.**

<!-- page: 6 -->

Actor
虚拟机（是docker容器的宿主机）
docker容器
172....3306
172....80
80
nginx
mysql 3306
1腾讯会议
Welcometonginx!
A不安全192.168.80.128:81

Welcome to nginx!

If you see this page, the nginx web server is successfully installed and working. Further configuration is required.

For online documentation and support please refer to nginx.org. Commercial support is available at nginx.com.

Thank you for using nginx.

###### 1sun-teacher ×

[root@192 ~]#docker run --name nginx -p 81:80 -d nginx
Unable tofind image 'nginx:latest' locally
Trying ito pull repository docker.io/library/nginx ...
latest:Pulling fromdocker.io/library/nginx
461246efe0a7: Pul1 complete
060bfa6be22e:Pull complete
b34d5ba6fa9e:Pull complete
8128ac56c745:Pull complete
44d36245a8c9: Pul1 complete
ebcc2cc821e6:Pull complete
Digest: sha256:bd06dfe1f8f7758debd49d3876023992d41842fd8921565aed315a678a309982
Status: Downloaded newen imagefor docker.io/nginx:latest
a27a4285da2ce17ed872f5edab519636a8801760c804937efa1b9e9cc64bce6b
[root@192 ~]#

5610)

docker ps ：可以查看所有在 docker 启动的容器（就是我们启动的那些服务）信息

<!-- page: 7 -->
[root@192 ~]# docker ps CONTAINER ID IMAGE COMMAND CREATED STATUS PORTS NAMES a27a4285da2c nginx "/docker-entrypoin..." 2 minutes ago Up 2 minutes 0.0.0.0:81->80/tcp nginx a192

**docker start/stop 容器名称 【表示启动或者关闭容器】 Docker images 【查看镜像的命令】** [root@192 ~]# docker images REPOSITORY TAG IMAGE ID CREATED SIZE docker.io/nginx latest 670dcc86b69d 10 days ago 142 MB [root@192 ~]#

什么是镜像？我们之前在虚拟机软件中安装 Linux 系统的时候需要一个镜像文件，这个镜像文件可以装 多少个系统呢？一个镜像文件可以安装任意多个系统出来。

###### 那么 docker 中的镜像也是一样的概念，一个镜像可以启动多个服务（实例）

docker中拉取下来的
centos的镜像文件 镜像
服务2 服务3
服务1
操作系统1 操作系统2 操作系统3

http://192.168.80.128:80/

Welcome to nginx! 全192.168.139.148:81

Welcome to nginx!

If you see this page, the nginx web server is successfully installed and working. Further configuration is required. For ohline documentation and support pleaserefer to nginx.org. Commercial support is availableat nginx.com. Thank you for using nginx.

###### ~~4.4.4 卸载 docker~~

**systemctl stop docker yum -y** **remove docker rm -rf** **/var/lib/docker**

<!-- page: 8 -->
tee /etc/docker/daemon.json <<-'EOF'

{ "registry-mirrors": ["https://e9y5h123.mirror.aliyuncs.com"] } EOF root 2424 10月 24 15:58 key.json root@localhostdockerl# tee /etc/docker/daemon.json <<-'EoF "registry-mirrors":["https://e9y5hl23.mirror.aliyuncs.com"] EOF registry-mirrors":/Thttps://egy5h123.mirror.aliyuncs.com" [root@locaihost docker]#

###### 加载生成的新配置文件然后重启：

[root@localhost docker]# systemctl daemon-reload [root@localhost docker]# systemctl restart docker

# 5. 【掌握】docker 加速配置

阿里云镜像加速

https://account.aliyun.com/login/login.htm?oauth_callback=https%3A%2F%2Fcr.console.aliyun.com%2Fcn-hang zhou%2Finstances%2Fmirrors&lang=en

因为直接从 dockerhub 上下载镜像很慢

## 5.1 说明

**Docker 运行容器前需要本地存在对应的镜像，如果镜像不存在本地，Docker 会从镜像仓库下载（默认 是 Docker Hub 公共注册服务器中的仓库）。**

## 5.2 拉取 tocmat9 镜像体验速度

docker pull mysql:5.7 【拉取镜像】 docker pull tomcat:9

.Z:Puulingfromiibrary/mysql b380bbd43752:Already exists f23cbf2ecc5d:Puil complete 30cfc6c29c0a: Pull complete b38609286cbe:Pull complete 8211d9e66cd6: Pulicomplete 2313f9eeca4a: Pull complete 7eb487d00da0: Pull complete a71aacf913e7: Pull complete 393153c555df: Pull complete 06628e2290d7: Pull complete ff2ab8dac9ac: Pull complete Digest:sha256:2db8bfd2656b51ded5d938abcded8d32ec6181a9eae8dfc7ddf87a656ef97e97 Status: Downloaded newer image for mysql:5.7 注意：docker 中的 tomcat 默认没有 root 文件夹，所以直接访问会是看不到首页的。 **5.3 相关命令** 5.3.1 列出所有镜像 **docker images 【查看所有的镜像的信息】**

<!-- page: 9 -->
### 5.3.2 根据镜像id 删除镜像

**docker rmi 镜像 id 【删除指定 id 的镜像，如果你的镜像被用来创建服务了，无法删除】 docker rmi -f 镜像 id 【强制删除镜像】**

[root@192 docker]# docker images REPOSITORY TAG IMAGEID CREATED SIZE docker.io/nginx latest 605c77e624dd 7 months ago 141 MB docker.io/tomcat b8e65a4d736d 7 months ago 680 MB docker.io/mysql 5.7 c20987f18b13 7 months ago 448 MB [root@192 docker]#

## 5.4 为什么下载的 tomcat 镜像很大

其实我们拉取的所有镜像就是一个阉割版本的操作系统的镜像。

tomcat镜像

tomcat
jdk
linux内核

一个镜像就是一个简化版本的操作系统镜像，所以内容很大。

# 6. 【掌握】docker 命令总结

如果你有桌面版本的 docker 则前面可以不用管 从 6 开始！

## 6.1 镜像的命令【重点】

docker pull 镜像的名字:版本 -------拉取镜像 docker images --------查看本地的所有镜像的信息 docker rmi -f 镜像名字:版本或者镜像 id 值 -------- 删除镜像

## 6.2 通用命令

docker version --- 查看 docker 版本 docker info --- 查看 docker 的具体信息 docker help --- docker 帮助文档

<!-- page: 10 -->
## 6.3 容器的命令【重点】

Docker run -d --name mysql -p 3306:3306 -e 设置密码

docker run -- 运行容器

--name -- 起一个名字（每个容器的名字都是唯一的） -p -- 端口映射 -v -- 文件挂载 可以将容器内部的文件挂载到宿主机上 -it -- 交互式运行 【进入到容器中要使用到该配置】 -e -- 指定环境变量【比如说可以使用该配置来指定 mysql 的用户名和密码】 -d -- 后台运行

**docker ps** -- 查看正在运行的容器

docker ps -a -- 查看所有的容器（包括没有运行的容器）

docker rm -f 容器的名字或者是 ID --- 删除容器

**docker exec -it** 容器的 id bash -- 进入容器内部（容器本身就是一个系统，既然是一个系统就可以进

入）

find / -name 文件名称 -----linux 的命令查找文件的位置 test.js

ctrl + D ------退出容器 不会让容器停止

docker cp 容器的名字:/ **路径/拷贝的内容** 宿主机的 **路径名字** -- 拷贝【可以拷贝容器中的文件等到宿

主机】

**docker start | stop | restart ----启动|停止|重启容器**

**docker inspect 容器 ID|名称 查看容器的详细信息**

docker logs 容器名称 --- 查看日志（如果你的容器启动失败了，可以使用该命令查看失败的日志）

7. 启动mysql 容器

先来回顾 Docker 的理念：

* 将应用与运行的环境打包形成容器运行，运行可以伴随着容器，但是我们对数据的要求希望是持久化的

- 容器之间希望有可能共享数据（将容器中的数据同步到宿主机）

Docker 容器产生数据后，当容器删除后，数据（容器中的数据）自然也就没有了。

比如假设 mysql 是使用 docker 部署的，则如果容器删除了会导致数据库中的内容也被删除，要解决这个 问题就需要使用持久化技术。

<!-- page: 11 -->

宿主机
将容器中的数据实时
通不到宿主机的磁盘
宿主机中的一个磁盘 mysql服务容器
这就是挂载的过程

为了能保存数据在 docker 中持久化，我们需要使用 **挂载** 的方式来实现数据同时备份到宿主机。

## 7.1 持久化 mysql

你回忆一下之前我们传统方式安装 mysql 的时候走了多少步骤，对比现在的方式。

### 7.1.1 创建mysql 容器

docker run --name mysql -p 3307:3306 -e MYSQL_ROOT_PASSWORD=1234 -d mysql:5.7
root(al92docker#
[root@192 docker]# docker run --name mysql -p 3307:3306 -e MYSQL/R00TPASSWORD=1234 -d mysql:5.7
8a0ca71cadd6df2493d3f5428a2855442eb74a68b4545c7f2a269c8869133a0c
[root@192 docker]#
测试连接：
LMySQL-新建连接
常规 高级 SSH HTTP
连接名： docker-mysql
主机名或IP地址： 192.168.80.128
端口： 3307
用户名： root
密码：
连接成功
确定
连接测试 确定 取消
8. docker compose up -d
这个命令非常常用，理解了它，Docker Compose 基本就入门了。
docker compose up -d
老师(vx：1364093361Q)

<!-- page: 12 -->
可以拆成 **3 个部分** ：

docker compose up -d
│ │ │ │
│ │ │ └──后台运行
│ │ └────────启动服务
│ └─────────────────使用 Docker Compose
└──────────────────────────── Docker 命令

## 8.1 docker

docker

就是 Docker 的命令行工具。

例如：

docker ps docker images docker pull nginx docker run nginx

你可以把它理解成： 通过命令行操作Docker。

## 8.2 compose

docker compose

这是 Docker Compose 功能。

Compose 的作用是： 一次管理多个相关的容器。

比如你部署一个网站，可能需要：

网站 ├── Nginx ├── Java ├── MySQL ├── Redis └── RabbitMQ

如果不用 Compose，你可能需要一个个执行：

docker run ... docker run ... docker run ... docker run ... docker run ...

很麻烦。

有了 Compose，可以把这些配置全部写到：

<!-- page: 13 -->
docker-compose.yml

或者：compose.yml 里面。

然后一个命令： docker compose up -d 全部启动。

## 8.3 up

docker compose up

up 的意思就是： 根据Compose 配置，把服务启动起来。

它会读取当前目录下的：compose.yml

或者：docker-compose.yml

然后根据里面的配置创建/启动容器。

###### 例如你的目录：

my-project/ ├── docker-compose.yml ├── backend/ └── frontend/

进入目录：

cd my-project 然后：docker compose up

Docker 就会读取：

docker-compose.yml

###### 假设里面写：

services: mysql: image: mysql:8 redis: image: redis nginx: image: nginx

那么：docker compose up

就会启动：

mysql

<!-- page: 14 -->
redis nginx

三个容器。

## 8.4 -d

这个是非常重要的。

-d

意思是： detached，后台运行。

如果你执行：docker compose up

终端会一直显示容器日志：

mysql | ready for connections redis | Ready to accept connections nginx | ...

你的终端就被占用了。

按：Ctrl + C

通常会停止前台 Compose 进程，相关服务也可能随之停止。

如果执行：docker compose up -d

就是： 启动这些服务，然后让它们在后台运行，把终端还给你。

执行完可能看到：

[+] Running 3/3 ✔ Container mysql Started ✔ Container redis Started ✔ Container nginx Started

然后你又可以继续输入命令。

## 8.5 所以完整理解

docker compose up -d

就是： 读取当前目录下的Compose 配置文件，根据配置创建/启动所有服务，并让它们在后台运行。

<!-- page: 15 -->
## 8.6 它和 docker run 有什么区别？

这是非常值得理解的地方。

### 8.6.1 docker run

一般是启动 **一个容器** ：docker run -d --name redis redis

相当于：

你自己告诉 Docker： ↓ 创建一个 redis 容器 ↓ 启动 8.6.2 **docker compose up -d**

可以同时启动 **一组服务** ：docker compose up -d

例如：

docker-compose.yml │ ├── mysql ├── redis ├── backend └── nginx ↓ 一次全部启动

而且 Compose 还会自动处理：

- 容器之间的网络

- 环境变量

- 端口映射

- Volume

- 容器依赖关系

- 镜像

- 重启策略

所以实际项目部署非常常见。

## 8.7 一个非常典型的例子

假设有：

services:

<!-- page: 16 -->
mysql: image: mysql:8.4 environment: MYSQL_ROOT_PASSWORD: 123456 redis: image: redis:7 app: image: my-java-app:1.0 depends_on: - mysql - redis

只需要：

docker compose up -d

然后 Docker 会按照配置创建：

mysql redis app

并且它们可以通过 Compose 创建的内部网络互相访问。

## 8.8 配套的几个命令一定要记住

启动：docker compose up -d

查看：docker compose ps

查看日志：docker compose logs

实时查看日志：docker compose logs -f

停止并删除 Compose 创建的容器：docker compose down

重新创建并后台启动：docker compose up -d

## 8.9 最后记一个口诀

docker compose up -d
│ │ │
│ │ └──后台
│ └─────启动
└─────────── Compose 管理的一组服务

所以看到：docker compose up -d
