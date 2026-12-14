<!-- page: 1 -->
- 1、本阶段的课程是你们技术的分水岭。

- 2、后续的所有的技术都离不开大模型的基座的一些原理（模型的参数是如何更新的）

- 3、模型是如何回答你的问题（deepseek）

模型生成--->模型是训练出来--->训练数据集---->所有的人类积累到现在的所有知识（只要能在往上记录 的）--->比如说百度百科维基百科 --->训练数据集的单位以 1000T 为单位计算 G --->从 0 开始训练一个模型 （预训练模型）---->成本非常高（算力 GPU +电力）---->普通的企业承担不了---->微调（在别人预训练好的模 型上进行改进） ----> 微调必须要掌握的技术 ----> 要掌握微调需要学习一个框架 pytorch----> 深度学习 ---->Transformer 架构（基本的架构代码要手写出来+图形结构要能画出来）--->模型的微调（lora 为主）。

- 五天的基本课程完毕之后--->会给大家额外资料--->一周时间准备--->周六考核（前面知识点占比 20%）

- 4、今年的全国 2 卷的数学的压轴题就有点 AI 领域的梯度更新的影子在里面

# 1. 课前准备

后续的课程涉及代码，在代码开发之前要准备的开发工具和环境。

## 1.1 开发环境和开发工具

Linux 优先：在企业里面都基本上都是在 Linux 上开发。

- 开发 IDE

Vim（优先）：在 Linux 中的一个编辑工具。

VSCode（优先）：代码开发工具，轻量级。

下载官网：https://code.visualstudio.com/

使用教程：https://www.runoob.com/vscode/vscode-windows-install.html

在跟着官方教程安装的时候 如果是 windows 系统则如下步骤暂时不管：

###### VSCode的code命令

启用VsCode的code命令非常简单，先打开命令面板：

macOs系统快捷键：↑p

Windows/Linux快捷键：Ctrl+Shift+P

搜索安装>shell command：

>shell

Shell命令：从PATH中卸载"code"命令 ShellCommand:Uninstall'code'commandfromPATH Shell命令：在PATH中安装"code"命令 Shell Command:Install'code'commandinPATH

Shell命令：在PATH中安装"code"命令 Shell Command:Install'code'commandinPATH 这个步骤不用管在 windows 下不用管设置这个得目的是在 Linux 环境下没有图标启动 vscode 此时就 要用命令这时候才设置这里不用管他 老师(VX：1364U933610)

<!-- page: 2 -->
### 1.1.1 Vscode 代码格式化

###### 第一步：在扩展入口安装 Black Formatter

EXTENSIONS:MARKETPLACE cnn.py utils.py Settings 0 settingsjson Extension:BlackFormatter X
Black Formatter
Black Formatter Preview
Black Formatter 26ms
Microsoftmicrosoft.com co6,459,900 ★★★了☆(52)
Formatting supportforPython files using theBlackformatter.
Microsoft Formatting support for Python files using the Black formatter.
DEPRECATED:Black-Pythoncodeformatter CO21K Switchto Pre-Release Version Disable Uninstall /AutoUpdate
VSCodeformatterplugin forambv/black
JosephLarson Install
DETAILS FEATURES CHANGELOG DEPENDENCIES
RSMLFormatter Co57
FormatterforRSMLfiles

###### 第二步骤：

File → Preferences → Settings →右上角 Open Settings(JSON)

lal Help Q projects ... cnn.py e utils.py Settings settingsjson × Extension:BlackFormatter C:>Users>sungu>AppData>Roaming>Code>User>(} settingsjson>.. "workbench.colorTheme":"Default Light+", "terminal.integrated.fontsize": 18, "terminal.integrated.enableMultiLinePastewarning":"never" "editor.fontsize": 16, "terminal.integrated.stickyscroll.enabled": false, "explorer.confirmDelete": false, "editor.formatonSave": true, "[python]":{ 10 "editor.defaultFormatter": "ms-python.black-formatter" 11 12

{ "editor.formatOnSave": true, "[python]": { "editor.defaultFormatter": "ms-python.black-formatter" } } 配置好之后 ctrl+s 就会自动格式化了 PyCharm（不建议）：重量级 Jupyter Notebook（校园工具），在学习里面用得比较多。 Cursor:好，但是有限制，而且可能要付费 软件版本

Anaconda ：可以创建不同的虚拟环境，包管理。Anaconda 自带 python 环境了 Pytorch 2.4 2.5 2.6 版本 transformers 2.6, 3.6, 4.32 ：推荐 4.51~4.54

<!-- page: 3 -->
## 1.2 Anaconda 的下载与安装

Anaconda 主要解决了 Python 生态系统中常见的痛点，特别是数据科学、机器学习和科学计算领域的开 发挑战。Python 包众多、依赖复杂（依赖的复杂度不亚于 Java），容易导致版本冲突或环境混乱。Anaconda 通过 Conda 工具和预配置环境，提供了一个“开箱即用”的解决方案。下面我列出它解决的主要问题。在功能 上和 docker 有相似之处。

###### 依赖管理和版本冲突

- **问题** ：Python 使用 pip 安装包时，同一个包的不同版本或依赖（如 NumPy 和 SciPy）可能冲突，导致 项目崩溃。

- **Anaconda 如何解决** ：Conda 作为跨语言包管理器，能自动解析依赖，并在隔离环境中安装，确保兼容 性。支持二进制包，避免编译麻烦。（比如可以一个项目单独创建自己独有的虚拟环境）

###### 环境隔离和可重复性

- **问题** ：不同项目需要不同 Python 版本或包组合，切换时容易“污染”全局环境，代码在别人机器上运行 不一致（比如开发工程师的环境可能和生产环境不一致）。

- **Anaconda 如何解决** ：轻松创建虚拟环境（conda create -n myenv python=3.9），导出环境文件（conda env export）分享给团队，实现“一次配置，到处运行”。

- 1.2.1 进入官网https://www.anaconda.com/

- 1.2.2 选择免费下载：

anaconda.com
DANACONDA. Products Solutions Resources Partners Company Free Download Sign Up Signin
The Operating System for Al
Theworld'smosttrusted openecosystemfor
Create Account

### 1.2.3 选择跳过注册

<!-- page: 4 -->
ANACONDA. Products Solutions Resources Partners Company

##### Distribution

###### Free Download*

Registertogeteverythingyouneedtogetstarted onyour
workstation includingCloud Notebooks,Navigator,Al
Assistant, Learning and more.
Easilysearchand installthousandsofdata science,machine learning,
and Alpackages
Managepackagesandenvironmentsfromadesktopapplicationor
workfromthecommand line
Deployacrosshardwareandsoftwareplatforms
Distribution installationonWindows,Macos,orLinux
Business orEnterprise license.See Pricing

FreeDownload Sign Up sign
ProvideemailtodownloadDistribution
Email Address:
Agree toreceive commur cation from Anaconda regarding relevant content,
products,and services.Inderstand thatIcan revoke this consent here at
any time.
By continuing, Iagree to Anaconda' Privacy Policy and Terms of Service.
Submit
Skip registration

### 1.2.4 选择自己需要的版本

不要选择高版本，高版本可能存在兼容性或者不稳定问题（任何开发者应该知道），是共识。

ANACONDA Products Solutions v Resourcesv Company 业Free Downioad Sign In Download Anaconda Distribution or Miniconda by choosingtheproperinstallerforyourmachine.Learnthe differencefrom our Documentation.

Distribution Installers Miniconda Installers
Download Download
For installationassistance,refertotroubleshooting. Forinstallationassistance,refertotroubleshooting
Windows windows
Python3.13 Python3.13
64-BitGraphical Installer(914M) 64-Bit Graphical Installer
Mac Mac
Linux Linux

## 1.3 安装

### 1.3.1 双击安装包

前面一直点击下一步，直到如图：

<!-- page: 5 -->

Miniconda3py312_25.1.1-0(64-bit)Setup
Select Installation Type
ANACONDA. Please select the type ofinstallation you would like to perform for
Miniconda3py312_25.1.1-0 (64-bit).
Install for:
JustMe (recommended)
AllUsers (requiresadminprivileges)
Anaconda, Inc.
Next> Cancel
选择所有用户
### 1.3.2 选择安装盘符
Miniconda3 py312_25.1.1-0 (64-bit) Setup
ChooseInstall Location
ANACONDA.
Choosethefolder in whichto install Miniconda3py312_25.1,1-0
(64-bit).
Setup willinstall Miniconda3 py312_25.1.1-0 (64bit) in the following folder.To install in a
different folder, click Browse and select another folder.Click Next to continue.
Destination Folder
D:Iminiconda3 Browse...
Spacerequired:460.3MB
Spaceavailable:285.7GB
naconda,Inc,
Next > Cancel

你要记住你安装的盘符，因为后面要配置环境变量。

接下来点击下一步，之后选择第一个和第二个框（打勾），然后点击 install--->等半个小时以上

### 1.3.3 安装完成

<!-- page: 6 -->

Anaconda3 2025.06-0 (64-bit) Setup
Advanced Installation Options
ANACONDA.
CustomizehowAnaconda3integrateswithWindows
?Createshortcuts (supported packages only)
RegisterAnaconda3asthesystemPython3.13
Recommended.Allowsotherprograms,suchasvsCode,PyCharm,etc.to
automatcallydetectAnaconda3astheprimaryPython3.13onthesystem.
Clear thepackagecacheupon completion
Recommended.Recovers somedisk spacewithoutharming functionality.
Anaconda, Inc.
<Back install Cancel

傻瓜式的安装，很简单。

### 1.3.4 使用说明

https://docs.conda.io/projects/conda/en/latest/user-guide/getting-started.html

### 1.3.5 配置环境变量

D:\miniconda3

D:\miniconda3\Scripts

D:\miniconda3\Library\bin

把上面的三个路径配置到环境变量中。

C:ProgramFiles(x86)/VMwarelvMwareWorkstation)bin)
C:\Program Files(Common Files)OracleJavaljavapath
C:(Windows)system32
C:Windows
C:/Windows/System32)Wbem
C:/Windows/System32)WindowsPowerShell/v1.0)
C:\Windows)System32\OpenSSH)
C:)ProgramFiles(x86)/NVIDiACorporation/PhysXiCommon
C:ProgramFiles\NVIDIACorporation/NVIDIANvDLISR
D:/Program Files Javajdk-11.0.8)bin
D:AProgram Files)Giticmd
D:ProgramFiles/Tencent微信web开发者工具\dll
D:ProgramFiles/nodejs)
C:AProgram Files\TortoiseGit)bin
D:/Python38)Scripts)
D:Pvthon38
D:Iminiconda3
D:/miniconda3)Scripts
D:/miniconda3/Library/bin

### 1.3.6 检查是否安装成功

<!-- page: 7 -->
C:/Windows)system32/cmd.exe Microsoft Windows［版本10.0.19045.5371 (c）Microsoft Corporation。保留所有权利。

C:(Users/ALIENWARE>conda --version conda 25. 1. 1 C:(Users(ALIENWARE)

### 1.3.7 进入Anaconda 自带的python 环境

项目
最近添加 高效工作
Anaconda PowerShell Prompt
我们支持Gmail
Anaconda Prompt
M365
Python 3.8Module Docs (64-bit) Microse 邮件
展开
3D查看器 Microsoft Edge 照片
Alienware Command Center
Alienware Digital Delivery
Alienware MobileConnect 3.3 Microsoft Store
Alienware OnScreen Display Alienware
Alienware Update
Anaconda (miniconda3)
最近添加 接打电话
百度网盘
百度网盘
CA
管理员：AnacondaPowerShellPrompt

(base) Ps C:UsersAdministrator (base) Ps C:UsersAdministrator

进入此终端可以看到如上界面，base 环境是它的全局环境。

## 1.4 更改镜像源

后期我们在虚拟环境中需要下载各种工具包（使用 pip install xxxx 方式下载），默认下载的源是国外的， 可能会下载失败，我们需要更改为国内的。

### 1.4.1 Windows 用户

## 环境）

###### 要进入系统环境，切记，更改镜像源需要在系统环境（就是刚刚的 base 环境）

#### 1.4.1.1 删除旧的 free 源

先删除：conda config --remove-key channels

<!-- page: 8 -->
如果不确定有哪些源，可以先看：conda config --show channels

#### 1.4.1.2 添加阿里云镜像源

执行：

conda config --add channels https://mirrors.aliyun.com/anaconda/pkgs/main conda config --add channels https://mirrors.aliyun.com/anaconda/pkgs/r conda config --add channels https://mirrors.aliyun.com/anaconda/pkgs/msys2 conda config --set show_channel_urls yes

#### 1.4.1.3 刷新索引

conda clean -i

#### 1.4.1.4 更新 conda

conda update -n base -c defaults conda

#### 1.4.1.5 检查是否成功

conda config --show channels

如果看到：

channels:

- https://mirrors.aliyun.com/anaconda/pkgs/main

- https://mirrors.aliyun.com/anaconda/pkgs/r

- https://mirrors.aliyun.com/anaconda/pkgs/msys2

C:(Windows/system32/cmd.exe crosoftWindows［版本10.0.19045.5371] Microsoft Corporation。保留所有权利。 (Users/ALIENARE>conda config.--add channels https://mirrors.tuna.tsinghua.edu.cn/anaconda/pkgs/main/ (Users/ALIENIARE>conda config.--add channels https://mirrors. tuna.tsinghua.edu. cn/anaconda/pkgs/free/ (Users(ALIENIARE>conda config --set show_channel_urls yes Users\ALIENWARE>

### 1.4.2 macOS 和Linux 用户

打开终端 编辑 ~/.condarc 配置文件（如果文件不存在，则会自动创建）。

 执行以下命令 复制编辑 conda config --add channels https://mirrors.tuna.tsinghua.edu.cn/anaconda/pkgs/main/ conda config --add channels https://mirrors.tuna.tsinghua.edu.cn/anaconda/pkgs/free/ conda config --set show_channel_urls yes

<!-- page: 9 -->
管理员：AnacondaPowerShellPrompt

(base) PS C:(Users(Administrator) conda config --add channels https://mirrors.tuna.tsinghua.edu.cn/anaconda/pkgs/main/ (base) PS C:lUserslAdministrator>conda config--add channelshttps://mirrors.tuna.tsinghua.edu.cn/anaconda/pkgs/free/ (base)PS C:(Users(Administrator>

(base) PSC:lUserslAdministrator><sup>conda config</sup> --set show_channel_urls yes (base) PS C:(UserslAdministrator> (base) PS C:(Users(Administrator)

## 1.5 直接创建和激活 Anaconda 环境

使用 Anaconda 创建虚拟环境。

conda create -n myenv python=3.10

- myenv：你要创建的环境名字，可以自定义。

- python=3.10：指定 Python 版本（可省略，会默认最新兼容版本）。

最近添加 高效工作
Spyder
AnacondaPowerShellPrompt
M365
JupyterNotebook Microsoft365
展开
推荐
访问网络
MicrosoftEdge 照片
获取Edge搜索栏
浏览
3D查看器
Microsoft Store
Adobe

打开箭头所指的图标输入 conda create -n myenv python=3.10 创建虚拟环境成功后会看到下图

adone # To activate this environment, use $ conda activate myenv To deactivate an active environment,use $ conda deactivate (base) PS C:(UserslAdministrator

之后执行：& "E:\anaconda3\Scripts\conda.exe" init powershell E:\anaconda3\Scripts：实际根据你的安装目录定

创建好之后，激活环境：

conda activate myenv

此时命令行前面会出现 (myenv)，表示环境已激活。

<!-- page: 10 -->
(base) PS C:lUserslAdministrator>conda activate myend EnvironmentNameNotFound: Could not find conda environment: myend Inyoke-Expression：无法将参数绑定到参数“Command” 因为该参数为空字符串。 所在位置D:1anaconda3she11/condabinConda.psml：76字符：36 Invoke-Expression -Command SactiyateCommand. +CategoryInfo :InvalidData:)[Invoke-Expressionl,ParameterBindingValidationException +FullyQualifiedErrorId :ParameterArgumentValidationErrorEmptyStringNotAllowed, Microsoft.PowerShell.Commands.Invo keExpressioncommand (base) PS C:lUserslAdministrator)condaactivate myenv (myenv)PSC:(UserslAdministrator>

如果想退出当前环境，回到 base 环境：

conda deactivate [code-->编码 decode-->解码]

常用命令补充

查看已有环境：

conda env list

删除某个环境： conda remove -n myenv --all

【此命令删除的是myenv 目录下的其他缓存以及依赖等内容，后续还需要手工删除这个文件夹， 才算彻底删除了当前虚拟环境。】

在环境里安装包：

conda install numpy pandas pip install numpy pandas

## 1.6 下载依赖的两种方式的区别？

我们需要虚拟环境中下载各种依赖包或者工具，下载的方式有两种：

● conda install numpy ● pip install numpy pip 是 python 官方自带工具 使用 conda install 方式： □优点 1：会同时解决 python 包依赖 C/C++ ，比如 numpy 、pytorch 、opencvopencv 会考虑到你当前下载的包还需要底层的其他的一些依赖（如果没有它会帮你解决）

、opencvopencv

□优点 2：安装速度快，失败率低 □缺点 1:你下载的包可能没那么新

<!-- page: 11 -->
□缺点 2：不是所有的包都有对应的 conda 版本

使用 pip install 方式：

□优点 1：包更新快，几乎所有的 python 相关的库都能找到

□缺点 1:不处理底层的依赖，某些科学计算库（比如 pandas,torch）容易因为确实依赖而报错。

□缺点 2：可能和 conda 的包产生冲突。

推荐方案：优先使用 conda install ，如果 conda install 不成功的时候再去使用 pip install

- **1.7 在 vscode 中使用 Anaconda 环境**

在 vscode 中结合虚拟环境实现代码的开发和运行。

### 1.7.1 Vscode 字体大小调整

输入： Ctrl + Shift + P

settings json

打开配置后添加："editor.fontSize": 18

例如：

{ "editor.fontSize": 18 }

- 1.7.2 在VS Code 左侧扩展市场里搜索 Python，安装Microsoft 官方的扩展。

以此为案例学会使用安装插件，本质上 Python 可以不用在这里安装，因为虚拟环境中已经自带 python。

File Edit Selection View Go Run Terminal Help
EXTENSIONS
Search Extensions in Marketplace
VINSTALLED
VPOPULAR
Python ?184.4M
Python language supportwithexte.
Microsoft Install V
Pylance 152.3M★3
A performant, feature-rich languag...
中Microsoft Install
RECOMMENDED
WSL 36.2M★5
Open any folder in the Windows Su...
办Microsoft Install
SQLTools O5.6M★3.5
Connecting users to many of the m...
Matheus Teixeira Install

### 1.7.3 可以继承idea 快捷键

<!-- page: 12 -->
针对原来搞 java 开发的伙伴可以选择继承 idea 的快捷键。

EXTENSIONS cnn.py eidcnn_crf.py KeyboardShortcuts B Extension: Intellij IDEA Keybindings X
Search Extensions in Marketplace
VINSTALLED IntelliJ IDEA Keybindings
KeisukeKato 2,274,345 ★★★★★（98) ponsor
IntelliJ IDEAKeybindings
Port of IntellijJ IDEA Keybindings, inc.. Port of Intellij IDEA Keybindings, including for WebStorm, Pytharm, PHP Storm, etc.
Keisuke Kato
Disable Uninstallv Auto Update
Lingma -Alibaba Clou... ?107ms
Type Less, Code More DETAILS FEATURES CHANGELOG
Alibaba-Cloud
Pylance
A performant, feature-rich languag... IntelliJ IDEAKey Bindings for Visual Studio Code
Microsoft
Python SEELG licenseMIT Visual Studio Marketplacev1.7.7 installs2.27M
Python language support with exte...
Microsoft Port of Intellij IDEA key bindings for VS Code. Includes keymaps for popular JetBrains products like IntelljJ Ultimate, WebStc
Python Debugger SWZEG Editing
Python Debugger extension using d...
Microsoft Linux, Windows macos Feature
Python Environments ctrl+space ctrl+space Basic code completion (the name of any class, method or
Provides a unified python environm...
Microsoft Smart code completion (filters the list of methods and val
ctrl+shift+space ctrl+shift+space
expected type)

### 1.7.4 选择Python 解释器

###### 我们运行代码的时候需要用到解释器（Java 要运行需要 jdk 的 jre 环境）

Selection View Run Terminal Help
Python:Select Interpreter recently used
PROJECTS Accounts: Manage Extension Account Preferences othercomma
-code d:lcourse-code Accounts:Manage Trusted Extensions ForAccount
Accounts:ManageTrustedMCPServersForAccount
Add Data Breakpoint at Address
Add Function Breakpoint
AddXHR/fetchBreakpoint
Authentication:Remove DynamicAuthentication Providers
Calls:Show Call Hierarchy Shift+Alt +
Calls: Show Incoming Calls
Calls:Show Outgoing Calls
Change End of Line Sequence
Change File Encoding
Change Language Mode Gtr
ChatAddrilataChnt
Select Interpreter
SelectedInterpreter..lvenv/python.exe
+ Create Virtual Environment..
Enter interpreter path...
UsePython frompython.defaultinterpreterPathsetting c/Python310\python.exe
Python3.10.18.lvenvpython.exe Recommended
Python 3.10 (64-bit) C:/Python310)python.exe Global

官方推荐使用虚拟下的 python 解释，前提是你已经创建好了虚拟环境。 这个操作的本质就是要找到解释运行代码的 python.exe 文件。

<!-- page: 13 -->
###### Edit Selection View Go Run Terminal Help

PLORER demo-01.py 2 ×
LOJECT-DIR part-01>demo-01.py>
.vscode import torch
part-01 import numpy as np
venv import random
#1.根据已有数据创建张量 也可以通过这里找到虚拟环境中的python解释器selectlnterpreter
def testoi(): SelectedInterpreter.lvenv/python.exe
#1.创建张量标量 +Create Virtual Environment..
data =torch.tensor(1e) Enter interpreter path....
10 print(data) Python3.10,18.lvenv/python.exe Recomi
#2.numpy数组，由于data为 Python3.10(64-bit)C:/Python310/python.exe
PROBLEMS OUTPUT DEBUGCONSOLE TERMINAL PORTS

### 1.7.5 打开项目文件夹

File EditSelection View Go Run Terminal Help EXPLORER demo-01.pyX OJECT-DIR part-01 > demo-01.py> .scode def test01(): 10 #2.numpy数组 Vpat-01 edeno-01.py 11 data=np.rand 12 data = torch.t Ypart-02 13 >venv print(data) 14 #3.列表，下 15 data = [[10., 16 data =torch.t 17 print(data)

###### 打开终端的快捷键：（ctr+ `）或者 ALT+F12

之后就可以在 vscode 的终端输入 pip install torch==2.5.0 安装 pytoch 的依赖。

PROBLEMS OUTPUT DEBUGCONSOLE TERMINAL PORTS 国powershell十四画 Found existing installation: sympy 1.14.0 Uninstalling sympy-1.14.0: Successfully uninstalled sympy-1.14.0 Attempting uninstall: torch Found existing installation: torch 2.7.1 Uninstalling torch-2.7.1:

Successfully uninstalled torch-2.7.1

ERRoR:pip's dependency resolver does not currently takeinto account all the packages that are installed.Thisbehaviou risthe sourceof thefollowingdependency conflicts. torchvision 0.22.1 requires torch==2.7.1, but youhave torch 2.5.o which is incompatible. Successfully installed sympy-1.13.1 torch-2.5.0

###### 上面错误的原因

###### 你遇到的这个报错，其实是pip的依赖冲突提示，意思是：

你当前安装了torch==2.5.0

但torchaudio==2.7.1和torchvision==0.22.1都要求torch==2.7.1

所以它们不兼容，pip提醒你依赖关系不一致。

###### 方法3：如果只是要用torch，不需要audio/vision

那你可以卸掉多余的库：

bash

pip uninstalltorchvision torchaudio

只保留torch，就不会有冲突了。

复制代码

<!-- page: 14 -->
## 1.8 在 vscode 终端将虚拟环境切换到项目的对应的虚拟环境

在终端切换到项目的根目录（alt+f12）---->conda activate ./venv---->切换进代码目录（cd part-01）--->

python demo-01.py

import **torch** import **numpy** as **np** _# 1._ 根据已有数据创建张量 def **test01** (): _# 1._ 创建张量标量 data = **torch** . **tensor** (10) **print** (data) _# 2. numpy_ 数组 _,_ 由于 _data_ 为 _float64,_ 下面代码也使用该类型 data = **np** . **random** .randn(2, 3) data = **torch** . **tensor** (data) **print** (data) _# 3._ 列表 _,_ 下面代码使用默认元素类型 _float32_ data = [[10.0, 20.0, 30.0], [40.0, 50.0, 60.0]] data = **torch** . **tensor** (data) **print** (data) _# 2._ 创建指定形状的张量 def **test02** (): _# 1._ 创建 _2_ 行 _3_ 列的张量 _,_ 默认 _dtype_ 为 _float32_ data = **torch** . **Tensor** (2, 3) **print** (data) _# 2._ 注意 _:_ 如果传递列表 _,_ 则创建包含指定元素的张量 data = **torch** . **Tensor** ([10]) **print** (data) data = **torch** . **Tensor** ([10, 20]) **print** (data) _# 3._ 使用具体类型的张量 def **test03** (): _# 1._ 创建 _2_ 行 _3_ 列 _, dtype_ 为 _int32_ 的张量 data = **torch** . **IntTensor** (2, 3) **print** (data) _# 2._ 注意 _:_ 如果传递的元素类型不正确 _,_ 则会进行类型转换 data = **torch** . **IntTensor** ([2.5, 3.3]) **print** (data) _# 3._ 其他的类型 data = **torch** . **ShortTensor** () _# int16_ data = **torch** . **LongTensor** () _# int64_ data = **torch** . **FloatTensor** () _# float32_ data = **torch** . **DoubleTensor** () _# float64_ if __name__ == "__main__": **test02** ()

(base)Ps D:Aproject-dirlpart-ei>cd (base)PsD:project-dir>condaactivate./venv (D:Iproject-dirlvenv)PsD:Iproject-dir>cdpart-01 (D:lproject-dirlvenv)Ps D:project-dirpart-01>Python demo-01. (D:Iproject-dir(venv)PsD:lproject-dir/part-01>pythondemo-01. tensor([[o., o., e.], [0., 0., o.]]] tensor([10.]) tensor([10., 20.]) o (D:Iproject-dirlvenv) Ps D:project-dir)part-01>

# 2. 注意事项

·虚拟环境需要切换到你使用的环境

·软件工具如果原生是英文的，就不要使用中文的,会出现很多 bug

<!-- page: 15 -->
# 3. 错误解决

UnavailablelnvalidChannel: HTTP 403FORBIDDEN for channel anaconda/pkgs/msys2

<https://mirrors.ustc.edu.cn/anaconda /pkg>

这个错误是因为 清华镜像里的 anaconda/pkgs/free 这个旧仓库已经被废弃了 ，所以conda 访问时返回 403 FORBIDDEN 。

## 3.1 初始化错误

ModuleNotFoundError: No modulenamed torch PsD：(e42o迎浪\学习资料\项自阶段的课程\6.8\新建文件夹>conda activate myenv CondaError: Run "conda init' before'conda activate' PsD:le420迎浪|学习资料\项目阶段的课程\6.8\新建文件夹>conda activate myenv CondaError:Run conda init' before 'condaactivate PSD：e420迎浪\学习资料\项自阶段的课程\6.8\新建文件夹> PSD:0420迎浪\学习资料\项目阶段的课程\6.8\新建文件夹>

分享连接：https://chat.deepseek.com/share/t1082ar1abitdak83w

尝试新的跨平台PowerShellhttps://aka.ms/pscore6 法训载 因为在此系统上禁正运行脚本。有关详细信息，请 C:UsersWindowsDocuments/WindowsPowershell/profile.Rs! CategoryInfo SecurityError:(:),PSSecurityException PS C:NWindows\system32) Set-ExecutionPolicy RemoteSigned -Force PS C:Windowslsystem32>Get-ExecutionPolicy Remotesigned Ps c:Windows\system32>

3.1.1 1. 以管理员身份运行PowerShell

全部 应用 文档 Web 设置 文件夹 照片
最佳匹配
WindowsPowerShell
应用
文档30+ WindowsPowerShell
应用
103_portion_pool.xlsx
101_all_pool.xlsx 打开
以管理员身份运行
100_stock_p0ol.xlsx06_08_2003中的-
以管理员身份运行ISE
100_stock_pool.xlsx06_08_2150中的-
Windows PowerShell ISE
100_stock_pool.xlsx06_08_1207中的-
应用 4
PowerPoint
AnacondaPowerShell Prompt

右键点击PowerShell，选择"以管理员身份运行"

2.在管理员PowerShell 中运行：

Set-ExecutionPolicy RemoteSigned -Force

33 610) 老师 (VX：1 364 、

<!-- page: 16 -->
四管理员：WindowsPowerShell

Windows PowerShell 版权所有（C）Microsoft Corporation。保留所有权利 安装最新的PowerShell，了解新功能和改进！https://aka.ms/PSwindows 加载个人及系统配置文件用了1629毫秒。 (base) PS C:\windows\system32> Set-ExecutionPolicy RemoteSigned -Force,

3. 确认修改

Get-ExecutionPolicy

base)PS C:Iwindowslsystem32> Get-ExecutionPolicy RemoteSigned (base)Ps C:|windowslsystem32)

# 4. 重新初始化Conda

关闭当前 PowerShell，打开新的 PowerShell（普通权限即可），然后运行：

conda init powershell

Windows PowerShell WindowsPowerShell 版权所有（C）MicrosoftCorporation。保留所有权利。 安装最新的PowerShell，了解新功能和改进！https：//aka.ms/PSwindows 加载个人及系统配置文件用了1557毫秒。 (base)PsC:lwindowslSystem32>conda init powershelu

# 5.重启vscode 工具

conda activate myenv

基本能搞定

## 3.2 运行时候错误

###### 如果在运行 py 代码的时候出现如下错误

D:\anaconda3\shell\condabin\conda-hook.ps1 : 无法加载文件 D:\anaconda3\shell\condabin\conda-hook.ps1，因为在此系统上禁止运行脚本。 有关详细信息，请参阅 https:/go.microsoft.com/fwlink/?LinkID=135170 中的 about_E xecution_Policies。

解决方案：到 Anaconde 终端去执行 Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser 命 令，如下图：

<!-- page: 17 -->
管理员；AnacondaPowerShell Prompt

Collecting numpy Downloadinghttps://pypi.tuna.tsinghua.edu.cn/packages/a3/dd/4b822569d6b96c39d1215dbae0582fd99954dcbcf0clal3c61783feac a3f/numpy-2.2.6-cp310-cp310-win_amd64.whl(12.9MB) 12.9/12.9MB2.5MB/s0:00:05 Installing collected packages: numpy Successfullyinstalled numpy-2.2.6 (myenv) PsD:Icourse-code>Set-ExecutionPolicy-ExecutionPolicy RemoteSigned -Scope CurrentUser 执行策略更改 执行策略可帮助你防止执行不信任的脚本。更改执行策略可能会产生安全风险，如https:/go.microsoft.com/fwlink/?LinkID=135170 中的about_Execution_Policies帮助主题所述。是否要更改执行策略？ ［Y]是（Y）［A】全是（A）［[N】否（N）［L]全否（L）［S】暂停（S）［?】帮助（默认值为“N”Y Set-ExecutionPolicy：windows PowerShell已成功更新你的执行策略，但在更具体的作业域中定义的策略覆盖了该设置。由于发生覆 盖，你的外壳程序将保留其当前的有效执行策略Bypass。请键入“Get-ExecutionPolicy-List”以查看你的执行策略设置。有关详细 信息，请参阅“Get-HelpSet-ExecutionPolicy 所在位置行：1字符：1 Set-ExecutionPolicx.-ExecutionPolicy RemoteSigned.-Scope.Currentuser + CategoryInfo :PermissionDenied:(:)[Set-ExecutionPolicyJ,SecurityException +FullyQualifiedErrorId:ExecutionPolicyOverride,Microsoft.PowerShell.Commands.SetExecutionPolicyCommand (myenv)PsD:Icourse-code)

# 4. 免费算力获取

## 4.1 免费算力资源

新用户会有代金券或者免费试用小时赠送。

魔搭: GPU 100 小时免费学习（作业）

https://modelscope.cn/

AutoDL: GPU

https://www.autodl.com/

趋动云: GPU

https://www.virtaicloud.com/

青云 :

https://www.qingcloud.com/

https://www.coreshub.cn/

恒源云 :

https://gpushare.com/

如果免费的都用完了，那后续的可以用收费的 1 块钱一个小时左右。

注意：使用免费的时候如果不用就关闭服务器，否则几百个小时可能很快就耗光了，所以省着点用。

# 5. Pytorch

就封装了，直接使用一个函

深度学习和算法必须要使用到 Pytorch,是一个框架工具，不是一门语言。

常见语言：c c plus plus(c++)，c#，java ， go ,javascript

把一些复杂的算法步骤封装，用户可以直接开箱即用，比如很复杂 **反向传播**

数你就可以实现。

<!-- page: 18 -->
官网：https://pytorch.org/

即梦AIioDraw讯飞智文日draw.io ?白日梦AI-领先的AI. GGrok主页-扣子腾讯文档通义飞书云文档mbz_999-工作流登录iKuuuVPN  YouTube 字母P送
JoinusatPyTorchConferenceinSanFrancisco,October22-23.Registernow!
Learn Community Projects Docs Blog&News About JOIN
O PyTorch
Get Started
ChooseYourPath:Install PyTorch Locallyor Launch Instantly onSupported
Cloud Platforms
Get started

## 5.1 框架介绍与安装

本章节主要带领大家学习使用深度学习框架 PyTorch:

**他是一个开发框架（深度学习的开发框架），是神经网络深度学习的开发框架，将对应的一些复杂的算 法过程等操作封装（面相对象特征之一），可以开箱即用（比如反向传播的算法【高数：偏导数+链式法则（复 合函数求导）】是 PyTorch 已经封装好了）。**

软件领域的所有框架都是对原生代码进行封装，目的简化开发流程，让开发者把更多的精力放到业务分析。

### 5.1.1 PyTorch 介绍

# PyTorch

在 2017 年 1月 , **Facebook** (meta)的人工智能研究院 (FAIR) 向世界推出了 PyTorch. 这个基于 Torch 的框架, 以 其 Python 语言作为基础, 同时为深度学习研究者和开发者提供了两大核心优势:

**一是强大的 GPU(显卡) ，NPU（华为的昇腾）** 加速张量计算能力 , 其并行计算能力在当时与 NumPy

相媲美.

二是内置的自动微分系统（自动反向传播）, 使得构建深度神经网络变得更加直观和高效.

0.3 0.2
0.3 0.2 1.1 0.090.04
0.2
-0.2 0.1 5.2 0.04
1.1
6.5
6.5 42.25
2.9 2.9 7.5
2.9 7.4 5.3 2.9 7.5 8.4156.25

6.5 42.25 2.9 2.9 7.5 2.9 7.4 5.3 2.9 7.5 8.4156.25 PyTorchprovidesTensorsthatcanliveeitherontheCPUortheGPUandacceleratesthecomputationbya huge amount. 2018 年 10月 , 在 NeurIPS 2018 会议上, Facebook 宣布了 PyTorch 1.0 的发布. 这个版本的推出, 标志着 在商业化进程中取得了重要进展.. Pytorch/ Tonsor Flow (Tonsor:张量)张量))

PyTorchprovidesTensorsthatcanliveeitherontheCPUortheGPUandacceleratesthecomputationbya huge amount.

PyTorch 在商业化进程中取得了重要进展..

Pytorch/ Tonsor Flow (Tonsor:张量)张量))

<!-- page: 19 -->
在 2019 年前, **TensorFlow** （这是另外一个深度学习的开发框架）一直作为深度学习系统中的领头存在, 而 以 2019 年为分界线, **Pytorch** 异军突起, 逐渐成为了开发者和研究人员最为喜爱的框架. 随着 Pytorch 的不断普 及和完善, 其生态也越发蓬勃.

在 AI 领域, huggingface（微调的时候会在上面下载一些依赖）社区的开源的 transformers 库使用 pytorch 实现了市面上绝大多数开源的预训练模型.

微软的分布式训练框架 deepspeed 也支持 Pytorch, 由于 Pytorch 备受研究人员的青睐, 近年来绝大多数开 源神经网络架构都采用 Pytorch 实现.

###### 学长面试遇到的问题

||基本信息|易用性|部署|社区与生态|
|---|---|---|---|---|
|TensorFlow|Google 开发，|学习曲线陡，API复|部署的工具齐全|社区还是很活跃，毕竟是老大哥，|
||2015年发布|杂|大厂生产环境常用|尤其是在工业界|
|PyTorch|Meta
开发，|学习成本低，调试体|部署能力越来越强|在学术界更占主导，大多数的新|
||2016年|验好|在移动端和浏览器生|的论文和开源模型都用它|
||||态弱于Tensorflow||

### 5.1.2 PyTorch 安装

###### 需要先安装虚拟环境就是 conda 环境

### PyTorch

安装:

安装：pip install 依赖的名字==版本号

conda install torch==2.5.0

**pip install torch==2.5.0**

(通过 AI 可以解决 90%的问题)，

Torch 的版本与硬件的关系很大， AI 匹配一个版本出来即可。

·下载依赖要注意

|-以后在开发中任何软件或者工具的版本不要用最高的（不稳定，可能还是测试版）

|-一个项目中会同时使用到多个依赖，依赖之间会有版本的匹配问题

<!-- page: 20 -->
|-另外的 10% 还是靠我们自己（AI 可以取代初级工程师），

- 比如你要训练一个机器臂抓取目标物体（这种任务不是对与错的任务），该任务会用到强化学习+马尔可

- 夫决策，这个时候靠 AI 就很难。

- PyTorch 是—个 Python 深度学习框架（使用 python 为基础开发出来的一个工具），它将数据封装成 **张量**

- （Tensor）来进行运算。 PyTorch 中的张量就是： **元素为同—种数据类型** 的多维矩阵。之前的 **向量** 就是张量一 种特殊形式。

向量 : [0.23,3324,235346,34645] ，是一个一维度张量（后续会详细分析） 向量就是一种特殊的张量, 张量的维度多（可能有 3 维 4 维或者更高）

- 标量：0.23

### 5.1.3 张量的概念

要训练模型需要将数据转换成张量。

张量就是 AI 里用来表示所有数据（如图片、文字、视频）的多维数组， **它是一种模型训练和推理的“通用**

**货币”** ，让计算机能高效地进行复杂的数学计算和模型训练。

·模型训练：本质是找出神经网络的最优权重的过程（了解）

- ·模型的推理：使用训练模型得出结论，

比如我们使用 ChatGpt 生成内容的过程就是推理，因果模型（内容是逐字生成的）

- 张量的核心是“多维数组”：它可以是一个数（0 维）、一串数（1 维向量）、一个表格（2 维矩阵），或更

- 高维的数据块（如 3 维的彩色图片）。

- 作用是“模型的通用货币”：AI 模型吃的（输入数据）、记的（模型参数）、吐的（预测结果）都是张量，所

- 有计算都围绕它进行。

后面会学习向量数据库：将数据转换成张量（向量）再存入到数据库

关键是“高效”： **这种统一的格式便于计算机进行大规模的并行计算，这是深度学习能成功的关键。**

### 5.1.4 张量的基本创建方式

如果现在没有安装 conda 暂时就直接在当前 python 环境安装（pip install ）

Docker 解决了环境隔离，可以实现每个项目有独立的环境，Anoconda 和 docker 有相似之处。

1. torch.tensor(数字)：根据指定数据创建张量

2. torch.Tensor 根据形状创建张量（比如 2 行 3 列）, 其也可用来创建指定数据的张量

3. torch.IntTensor 、torch.FloatTensor 、torch.DoubleTensor 创建指定类型的张量

conda activate 名称

import **torch** """

1.由任意同类型元素组成的数组对象

<!-- page: 21 -->
2.针对数组能快速的进行数学运算 3.线性代数、傅里叶变换、随机数生成 """ import **numpy** as **np** _# as np_ 是指定别名 方便后续使用 _# 1._ 根据已有数据创建张量 def **test01** (): _# 1._ 创建张量标量（只有一个元素） data = **torch** . **tensor** (10) **print** (data) **print** ("-" * 50) _# 2. numpy_ 数组 _,_ 由于 _data_ 为 _float64,_ 下面代码也使用该类型 _#_ 生成 _2_ 行 _3_ 列的数组 data = **np** . **random** .randn(2, 3) _#_ 将二维数组转换成张量 data = **torch** . **tensor** (data) **print** (data) **print** ("-" * 50) _# 3._ 列表（二维数组） _,_ 下面代码使用默认元素类型 _float32_ data = [[10.0, 20.0, 30.0], [40.0, 50.0, 60.0]] _#_ 这种形式创建的张量中的元素的数据类型默认就是 _float32_ data = **torch** . **tensor** (data) **print** (data) _# 2._ 创建指定形状的张量 def **test02** (): _# 1._ 创建 _2_ 行 _3_ 列的张量 _,_ 默认 _dtype_ 为 _float32 # 1.2822e-42 : 1.2822*10^(-42)_ data = **torch** . **Tensor** (2, 3) **print** (data) _# 2._ 注意 _:_ 如果传递列表 _,_ 则创建包含指定元素的张量 data = **torch** . **Tensor** ([10]) **print** (data) data = **torch** . **Tensor** ([10, 20]) **print** (data) _# 3._ 使用具体类型的张量 def **test03** (): _# 1._ 创建 _2_ 行 _3_ 列 _, dtype_ 为 _int32_ 的张量 data = **torch** . **IntTensor** (2, 3) **print** (data) _# 2._ 注意 _:_ 如果传递的元素类型不正确 _,_ 则会进行类型转换（丢弃小数点后面的数） data = **torch** . **IntTensor** ([2.5, 3.3]) **print** (data) _# 3._ 其他的类型 data = **torch** . **ShortTensor** () _# int16_ data = **torch** . **LongTensor** () _# int64_ data = **torch** . **FloatTensor** () _# float32_ data = **torch** . **DoubleTensor** () _# float64_ if __name__ == "__main__": **test03** () **程序输出结果:**

tensor(10) tensor([[ 0.1345, 0.1149, 0.2435], [ 0.8026, -0.6744, -1.0918]], dtype=torch.float64) tensor([[10., 20., 30.], [40., 50., 60.]]) tensor([[0.0000e+00, 3.6893e+19, 2.2018e+05], [4.6577e-10, 2.4158e-12, 1.1625e+33]]) tensor([10.]) tensor([10., 20.]) tensor([[ 0, 1610612736, 1213662609], [ 805308409, 156041223, 1]], dtype=torch.int32) tensor([2, 3], dtype=torch.int32)

<!-- page: 22 -->
### 5.1.5 创建线性和随机张量

1. torch.arange 和 torch.linspace 创建线性张量

2. torch.random.init_seed 和 torch.random.manual_seed 随机种子设置

在计算机领域中的随机数种子

# 3. torch.randn 创建随机张量

import **torch** _# 1._ 创建线性空间的张量 def **test01** (): _# 1._ 在指定区间按照步长生成元素 _[start, end, step) [0 2 4 6 8 ]_ data = **torch** . **arange** (0, 10, 2) **print** (data) _# 2._ 在指定区间按照元素个数生成 _(0~10_ 等分 _10_ 份 _)_ data = **torch** . **linspace** (0, 11, 10) **print** (data) _# 2._ 创建随机张量 def **test02** (): **torch** . **manual_seed** (100) _# 1._ 创建随机张量 data = **torch** . **randn** (2, 3) _#_ 创建 _2_ 行 _3_ 列的随机张量 **print** (data) **torch** . **manual_seed** (100) data = **torch** . **randn** (2, 3) _#_ 创建 _2_ 行 _3_ 列的随机张量 **print** (data) _# 2._ 随机数种子设置 _# initial_seed()_ ：取得默认的随机数种子（在没有手工指定之前） **print** ("随机数种子 :", **torch** . **random** . **initial_seed** ()) _#_ 手工指定随机数种子 **torch** . **random** . **manual_seed** (100) **print** ("随机数种子 :", **torch** . **random** . **initial_seed** ()) if __name__ == "__main__": **test02** ()

**程序输出结果:**

tensor([[ 0.3607, -0.2859, -0.3938], [ 0.2429, -1.3833, -2.3134]]) tensor([[ 0.3607, -0.2859, -0.3938], [ 0.2429, -1.3833, -2.3134]]) 随机数种子 : 100 随机数种子 : 100

import torch # 1. 创建线性空间的张量 def test01(): # 1. 在指定区间按照步长生成元素 [start, end, step) [0 2 4 6 8] # 不包括 end data = torch.arange(0, 10, 2) print(data) # 2. 在指定区间按照元素个数生成 (0~11 等分 10 份) data = torch.linspace(0, 11, 2) print(data) # 2. 创建随机张量 def test02(): # 指定随机种子 torch.manual_seed(42)

<!-- page: 23 -->
# 1. 创建随机张量 data = torch.randn(2, 3) # 创建 2 行 3 列的随机张量 print(data) # 指定随机种子 torch.manual_seed(100) data = torch.randn(2, 3) # 创建 2 行 3 列的随机张量 print(data) # 2. 随机数种子设置 # initial_seed() ：取得默认的随机数种子（在没有手工指定之前） # print("随机数种子 :", torch.random.initial_seed()) # 3. 创建全 0、全 1、单位张量 def test03(): # 创建全为 0 的张量 形状是（2,3） data = torch.zeros(2, 3) print("全 0 张量:\n", data) # 创建全部为 1 的张量 data = torch.ones(2, 3) print("全 1 张量:\n", data) # 创建对角线为 1 的张量 3 表示 3 行 3 列 # 创建掩码矩阵的时候可能用到 data = torch.eye(3) # 3x3 的单位矩阵 print("单位张量:\n", data) # 4. 张量的基本属性重要 # 比如后续的 Transformer 架构中就会用到形状 维度 def test04(): data = torch.randn(2, 3) print("张量:", data) print("-" * 50) # data.shape ：取得张量的形状 print("形状 shape:", data.shape) # data.dtype :张量的数据类型 print("数据类型 dtype:", data.dtype) # data.device : 存储设备（cpu 、gpu） print("设备 device:", data.device) # data.ndim :取得维度信息 当前张天亮是多少维度 print("维度 ndim:", data.ndim) print("元素个数 numel:", data.numel()) # size（函数取得信息和 shape 是一样的） print("大小 size:", data.size()) # 5. 改变张量形状 # 重要概念： Transformer 架构中涉及到多头注意力的时候就需要对张量进行形状的改变 def test05():

创建张量 data = torch.arange(12) print("原始张量:", data) # 1. reshape - 返回新张量 # 将原来的张量 是一行，现在改变为 3 行 4 列 # data_reshaped = data.reshape(3, 4) # print("reshape(3,4):\n", data_reshaped) # 2. view - 返回新视图（共享内存）将改变后的张量放到新的存储空间，不对原来的张量的形状改变 # view 改变张量的形状 data_view = data.view(3, 3)

<!-- page: 24 -->
print("原张量", data.shape) print("view(2,6):\n", data_view) print("新张量", data_view.shape)

# 3. 展平张量 # 三位张量 3 行 4 列的张量 有两个组合到一起变成了 3 维张量 data_reshaped = torch.randn(2, 3, 4) print("原始内容:", data_reshaped) print("原始形状:", data_reshaped.shape) data_flatten = data_reshaped.flatten() print("展平后形状:", data_flatten.shape) print("展平后内容:", data_flatten) # 4. 使用-1 自动推断维度 # data_auto = data.view(-1, 5) # print("自动推断(-1,4):\n", data_auto) if __name__ == "__main__":

print("=" * 50) # print("test01 - 随机张量") # print("=" * 50) # test01() # print("=" * 50) # print("test02 - 随机张量") # print("=" * 50) # test02() # print("\n" + "=" * 50) # print("test03 - 全 0/全 1/单位张量") # print("=" * 50) # test03() # print("\n" + "=" * 50) # print("test04 - 张量属性") # print("=" * 50) # test04() print("\n" + "=" * 50) print("test05 - 改变形状") print("=" * 50) test05()

### 5.1.6 创建0 和1 张量（自己去完成）

1. torch.ones 和 torch.ones_like ：创建全 1 张量

2. torch.zeros 和 torch.zeros_like ：创建全 0 张量

3.torch.full 和 torch.full_like ：创建全为指定值张量

import **torch** _# 1._ 创建全 _0_ 张量 def **test01** (): _# 1._ 创建指定形状全 _0_ 张量 data = **torch** . **zeros** (2, 3) **print** (data)

<!-- page: 25 -->
_# 2._ 根据张量形状创建全 _0_ 张量 data = **torch** . **Tensor** ([[1, 2, 3, 4], [1, 2, 3, 4]]) _# zeros_like:_ 只是继承了原来的张量的形状 data = **torch** . **zeros_like** (data) **print** (data) _# 2._ 创建全 _1_ 张量 def **test02** (): _# 1._ 创建指定形状全 _1_ 张量 data = **torch** . **ones** (2, 3) **print** (data) _# 2._ 根据张量形状创建全 _1_ 张量 data = **torch** . **ones_like** (data) **print** (data) _# 3._ 创建全为指定值的张量 def **test03** (): _# 1._ 创建指定形状指定值的张量 data = **torch** . **full** ([2, 3], 10) **print** (data) _# 2._ 根据张量形状创建指定值的张量 data = **torch** . **full_like** (data, 20) **print** (data) if __name__ == "__main__": **test03** ()

###### 程序输出结果:

tensor([[0., 0., 0.], [0., 0., 0.]]) tensor([[0., 0., 0.], [0., 0., 0.]]) tensor([[1., 1., 1.], [1., 1., 1.]]) tensor([[1., 1., 1.], [1., 1., 1.]]) tensor([[10, 10, 10], [10, 10, 10]]) tensor([[20, 20, 20], [20, 20, 20]])

### 5.1.7 张量元素类型转换（自己去完成）

1. tensor.type(torch.DoubleTensor) ：目标类型作为函数的参数传递

2. torch.double() ：函数的名称就是要转换的目标类型

import **torch** def **test** (): data = **torch** . **full** ([2, 3], 10) **print** (data.dtype) _#_ 将 _data_ 元素类型转换为 _float64_ 类型 _# 1._ 第 _—_ 种方法 data = data. **type** ( **torch** . **DoubleTensor** ) **print** (data.dtype) _#_ 转换为其他类型 _# data = data.type(torch.ShortTensor) # data = data.type(torch.IntTensor) # data = data.type(torch.LongTensor) # data = data.type(torch.FloatTensor)_

<!-- page: 26 -->
_# 2._ 第二种方法 data = data.double() **print** (data.dtype) _#_ 转换为其他类型 _# data = data.short() # data = data.int() # data = data.long() # data = data.float()_ if __name__ == "__main__ ": **test** ()

###### 程序输出结果:

torch.int64 torch.float64 torch.float64

### 5.1.8 指定运算设备

PyTorch 默认会将张量创建在 CPU 控制的内存中, 即: 默认的运算设备为 CPU。我们也可以将张量创建 在 GPU 上,在 GPU 上可以加快模型的训练。将张量（张量是模型训练或者推理的通用数据货币） **移动** 到 GPU 上有两种方法:

1. 使用 cuda()方法（函数），可以指定 GPU 卡数（cuda:0）

2. 直接在 GPU 上创建张量，创建张量的时候直接指定设备

3. 使用 to 函数可以将在 A 设备（CPU）的张量移动到 B 设备

import torch # 1. 使用 cuda 方法 def test01(): # 现在的 CPU 上 data = torch.tensor([10, 20, 30]) print("存储设备:", data.device)

如果安装的不是 gpu 版本的 PyTorch # 或电脑本身没有 NVIDIA 卡的计算环境 data = data.cuda() print("存储设备:", data.device) # 使用 cpu 函数将张量移动到 cpu 上 data = data.cpu() print("存储设备:", data.device) # 输出结果 : # 存储设备 : cpu # 存储设备 : cuda:0 # 存储设备 : cpu # 2. 直接将张量创建在 GPU 上 def test02(): # 创建了一维张量 # 判断张量的维度：① 看括号 ②size() 和 shape data = torch.tensor([10, 20, 30], device="cuda:0") print("存储设备:", data.device) # 使用 cpu 函数将张量移动到 cpu 上 data = data.cpu() print("存储设备:", data.device) # 输出结果 : # 存储设备 : cuda:0 # 存储设备 : cpu

<!-- page: 27 -->
# 3. 使用 to 方法 def test03(): data = torch.tensor([10, 20, 30]) print("存储设备:", data.device) # 将张量转移到 GPOU 上 data = data.to("cuda:0") print("存储设备:", data.device) # 输出结果 : # 存储设备 : cpu # 存储设备 : cuda:0 # 4. 存储在不同设备的张量不能运算 def test04(): # 在 GPU 上 data1 = torch.tensor([10, 20, 30], device="cuda:0") # cpu 上 data2 = torch.tensor([10, 20, 30]) print(data1.device, data2.device) # RuntimeError: Expected all tensors to be on the same device, # but found at least two devices, cuda:0 and cpu! data2 = data2.to("cuda:0") data = data1 + data2 print(data) if __name__ == "__main__": test04() # 存储设备 : cuda:0 # 存储设备 : cpu

###### 程序输出结果:

存储设备 : cpu 存储设备 : cuda:0 存储设备 : cpu 存储设备 : cuda:0 存储设备 : cpu 存储设备 : cpu 存储设备 : cuda:0 cuda:0 cpu

模型训练的时候一般是 GPU 上，国产硬件是 NPU(昇腾) ，此时就会涉及到模型的转移。

# 6. 张量形状操作（重点）

Transformer 中的源码中就会使用到张量形状的转换（比如多头注意力计算的时候）

上节课解过：reshape() 和 view()

要求：原张量的元素个数要和转换后的张量的元素的个数要相同，要掌握，否则后面 Transformer 的底层架 构没法理解

###### 学习目标

掌握 reshape, **transpose** , **permute** , view, **contigous** , **squeeze** , **unsqueeze** 等函数使用

在我们后面搭建网络模型时，数据都是基于张量形式的表示，网络层与层之间很多都是以不同的 shape 的

<!-- page: 28 -->
方式进行表现和运算，我们需要掌握对张量形状的操作，以便能够更好处理网络各层之间的数据连接。

### 6.1.1 reshape 函数的用法

reshape 函数可以在保证张量数据不变的前提下改变数据的维度，将其转换成指定的形状，在后面的神经 网络学习时，会经常使用该函数来调节数据的形状，以适配不同网络层之间的数据传递。

import **torch** import **numpy** as **np** _# reshape_ 变换张量的形状 def **test** (): _#_ 创建了一个 _2_ 维张量 data = **torch** . **tensor** ([[10, 20, 30], [40, 50, 60]]) _# 1._ 使用 _shape_ 属性或者 _size_ 方法都可以获得张量的形状 **print** (data.shape, data.shape[0], data.shape[1]) **print** (data. **size** (), data. **size** (0), data. **size** (1)) **print** (data) **print** ("- " * 50) _# 2._ 使用 _reshape_ 函数修改张量形状 new_data = data. **reshape** (1, 6) **print** (new_data.shape) **print** (new_data) data[0, 0] = 1000 _# data_ 和 _new_data_ 指向同一块内存空间 **print** (new_data) **print** (data) if __name__ == "__main__": **test** () torch.Size([2, 3]) 2 3 torch.Size([2, 3]) 2 3 tensor([[10, 20, 30], [40, 50, 60]]) - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - torch.Size([1, 6]) tensor([[10, 20, 30, 40, 50, 60]]) tensor([[1000, 20, 30, 40, 50, 60]]) tensor([[1000, 20, 30], [ 40, 50, 60]])

Reshape 函数转换的参数的乘积要等于原始数据你的元素数量。

### 6.1.2 transpose 和permute 函数的使用

transpose 函数可以实现 **交换张量** 形状的指定维度 , 例如 : 一个张量的形状为 (2, 3, 4) 可以通过 transpose 函数把 3 和 4 进行交换, 将张量的形状变为 (2, 4, 3)， **一次可以交换两个维度**

permute 函数可以一次交换更多的维度。

import torch import numpy as np # transpose 和 permute 函数的使用 def test(): # 定义了 3 维张量 # 从 0~ 10 之间取得随机整数 [3, 4, 5] ，表示要创建的张量的形状 data = torch.tensor(np.random.randint(0, 10, [3, 4, 5])) # print("data.shape:", data.size()) # print("data:", data) # 1. 交换原张量（data）的 1 和 2 维度 1 和 2 是维度的索引 # new_data = torch.transpose(data, 1, 2) # print("data.shape:", new_data.size()) # 2. 将 data 的形状修改为 (4, 5, 3) # new_data = torch.transpose(data, 0, 1)

<!-- page: 29 -->
new_data = torch.transpose(new_data, 1, 2) # print("new_data.shape:", new_data.size()) # 3. 使用 permute 函数将形状修改为 (4, 5, 3) # permute 可以同时处理多个维度但是 transpose 只能处理两个维度 # (3, 4, 5) ---> permute--> (4 ,5, 3) # [1, 2, 0] 表示的是维度 # new_data = torch.permute(data, [1, -1, 0]) new_data = torch.permute(data, [1, 2, 0]) print("new_data.shape:", new_data.size())

if __name__ == "__main__": test() data.shape: torch.Size([3, 4, 5]) data.shape: torch.Size([3, 5, 4]) new_data.shape: torch.Size([4, 5, 3]) new_data.shape: torch.Size([4, 5, 3]) transpose :可以处理两个维度 permute ：可以处理多个维度

·transpose 和 permute 处理之后的张量被分散了，不再是保存到连续的内存空间了。

### 6.1.3 view 和contigous 函数的用法

view 函数也可以用于修改张量的形状（和 reshape 相似），但是其用法比较局限，只能用 **于存储在整块 内存中的张量** （张量是保存在连续的内存空间的时候才可以使用）。在 PyTorch 中，有些张量是由不同的数 据块组成的，它们并没有存储在整块的内存中，view 函数无法对这样的张量进行变形处理，例如: 一个张量

经过了 transpose 或者 permute 函数的处理之后，就无法使用 view 函数进行形状操作

import torch import numpy as np def test(): data = torch.tensor([[10, 20, 30], [40, 50, 60]]) print("data shape:", data.size()) # 1. 使用 view 函数修改形状 new_data = data.view(3, 2) print("new_data shape:", new_data.shape) # 2. 判断张量是否使用整块内存 # print("data:", data.is_contiguous()) # True # 3. 使用 transpose 函数修改形状 new_data = torch.transpose(data, 0, 1) # new_data = new_data.view(1, 6) # is_contiguous :判断张量在内存中是否连续 print("new_data:", new_data.is_contiguous()) # False # new_data = new_data.view(2, 3) # RuntimeError # 需要先使用 contiguous 函数转换为整块内存的张量，再使用 view 函数 # contiguous 本质是返回一个新张量，新张量的数据存储和原张量相同，但是新张量使用整块内存 one_data = new_data.contiguous() print(one_data.is_contiguous()) print(new_data.is_contiguous()) new_data = new_data.contiguous().view(2, 3) print("new_data shape:", new_data.shape) if __name__ == "__main__": test() data shape: torch.Size([2, 3]) new_data shape: torch.Size([3, 2]) data: True new_data: False

<!-- page: 30 -->
True False new_data shape: torch.Size([2, 3])

- viwe 函数要求操作的张量保存在连续的内存空间

- contiguous 本质是返回一个新张量，新张量的数据存储和原张量相同，但是新张量使用整块内存

- 总结：

- |-view : 元素的个数要和原始的张量的元素个数要相等，只能操作保存在连续空间的张量

- |-reshape : 元素的个数要和原始的张量的元素个数要相等,可以操作保存在不连续空间的张量

- |- transpose : 一次可以操作两个维度，本质就是让两个维度进行交换，会使张量在存储的时候分散

- |- permute :一次可以操作多个维度，会让张量分散在不同的内存块中

- |- contiguous: 让保存在不同内存块中的张量连续

### 6.1.4 squeeze 和unsqueeze 函数的用法

Squeeze 函数用删除 shape 为 1 的维度，比如说你调用了别人的 API，返回的数据有些维度是多余的， 此时可以使用 squeeze 将多余的维度去掉。

unsqueeze 增加一个维度，比如说你使用的模型需要 4 维的张量，但是当前的数据是 3 维的此时可以 unsqueeze 增加一个维度以匹配模型等场景。

import torch import numpy as np def test(): data = torch.tensor(np.random.randint(0, 10, [2, 3, 10, 5])) print("data shape:", data.size()) # 1. 去掉值为 1 的维度 # new_data = data.squeeze() # # print("new_data shape:", new_data.size()) # torch.Size([3,5]) # 2. 去掉指定位置为 1 的维度，注意: 如果指定位置不是 1 则不删除 # new_data = data.squeeze(2) # print("new_data shape:", new_data.size()) # torch.Size([1,3,5]) # 3. 在最后维度增加一个维度 # new_data = data.unsqueeze(-1) new_data = data.unsqueeze(1) print("new_data shape:", new_data.size()) # torch.Size([1,3,1,5,1])

if __name__ == "__main__": test() data shape: torch.Size([1, 3, 1, 5]) new_data shape: torch.Size([3, 5]) new_data shape: torch.Size([1, 3, 5]) new_data shape: torch.Size([1, 3, 1, 5, 1])

.

### 6.1.5 小节

本小节带着同学们学习了经常使用的关于张量形状的操作，我们用到的主要函数有:

1. reshape 函数可以在保证张量数据不变的前提下改变数据的维度.

2. transpose 函数可以实现交换张量形状的指定维度, permute 可以一次交换更多的维度.

<!-- page: 31 -->
3. view 函数也可以用于修改张量的形状, 但是它要求被转换的张量内存必须连续，所以一般配合

contiguous 函数使用 .

4. squeeze 和 unsqueeze 函数可以用来增加或者减少维度.

补充：

·给定形状如何写出张量

·形状中的 [1, 3, 1, 5] 里面的数字代表什么东西？

� 维度= 中括号层数

� size = 每一层中元素的个数（数据块数量）

[2, 3, 1, 5] 5：表示第4 个维度的尺寸==5（就是这个维度包含的元素的个数）

1: 表示第3 个维度的尺寸==1（就是这个维度包含的元素的个数）

- 3: 表示第2 个维度的尺寸==3（就是这个维度包含的元素的个数）

2:表示第1 个维度的尺寸==2（就是这个维度包含的元素的个数） [ [ # 表示第2 个维度的尺寸==3,里面就有3 个元素 [ [1,2,3,4,5] ], [ [1,2,3,4,5] ], [ [1,2,3,4,5] ] ], [ # 表示第2 个维度的尺寸==3,里面就有3 个元素 [ [1,2,3,4,5] ], [ [1,2,3,4,5] ], [ [1,2,3,4,5] ] ] ]

# 7. 张量的广播机制

当两个张量形状不一样，但又可以“对得上”时，程序会自动把较小的张量“扩展”成较大的形状，再进行运算。

## 7.1 观察代码

import torch if __name__ == "__main__": data_1 = torch.tensor([1, 2, 3]) data_2 = torch.tensor(10) data_3 = data_1 + data_2 print(data_3) print("-" * 20) data_1 = torch.tensor([[1, 2, 3], [1, 2, 3]]) # (2,3) data_2 = torch.tensor([10, 20, 30])

<!-- page: 32 -->
data_3 = data_1 + data_2 print(data_3) print("-" * 20) data_1 = torch.tensor([[1, 2, 4, 5], [1, 2, 4, 5]]) # (2,4) data_2 = torch.tensor([[10], [10], [20]]) # (2,1) data_3 = data_1 + data_2 print(data_3)

## 7.2 最简单：一个数字和一个张量

假设： A = [1, 2, 3] B = 10

执行：A + B 结果是：[1, 2, 3] + [10, 10, 10] == [11, 12, 13]

这里其实并没有真的把 10 复制成 [10,10,10]，而是可以 **理解成** 发生了广播：

[1, 2, 3] [10,10,10] 所以：

[1+10, 2+10, 3+10]= [11,12,13] **7.3 二维张量就更有意思了**

假设：

A = [1, 2, 3] [4, 5, 6]

它的形状是：(2, 3)

然后：B = [10, 20, 30]

B 的形状是：(3)

现在：A + B ，会发生广播。

可以把它想象成：

A B [1, 2, 3] [10, 20, 30]

<!-- page: 33 -->
[4, 5, 6] [10, 20, 30]

于是：

[1+10, 2+20, 3+30] [4+10, 5+20, 6+30] = [11, 22, 33] [14, 25, 36] 这里最关键的是：B 原来只有一行，但它被“广播”到了两行。

所以：

A.shape = (2, 3) B.shape = (3,) 可以进行运算。

## 7.4 为什么 (2,3) 和 (3,) 可以？

这里是广播最重要的规则。

从右往左比较维度。

比如： A: (2, 3) B: (3) 对齐： A: (2, 3) B: ( 3) 看最右边：3 和 3 相同，所以可以。

左边：2 和空

B 没有这一维。 可以理解成 B 自动补成：(1, 3) 然后：

(2, 3) (1, 3)

第一维 2 和 1： 1 可以广播成2

<!-- page: 34 -->
所以最终：(2, 3)

## 7.5 再看一个非常常见的例子

A.shape = (2, 3) B.shape = (2, 1) 比如：

A = [1, 2, 3] [4, 5, 6] B = [10] [20] 执行：

A + B

广播之后相当于：

[1, 2, 3] [10, 10, 10] [4, 5, 6] + [20, 20, 20]

结果：

[11, 12, 13] [24, 25, 26]

所以：

(2,3) (2,1) 可以广播。 因为：

2 和 2 →相同 3 和 1 → 1 可以扩展 **7.6 什么情况下不能广播？**

例如：

A.shape = (2, 3) B.shape = (2, 2)

对齐：

A: (2, 3) B: (2, 2)

<!-- page: 35 -->
最右边：

3 vs 2

既不相同，也没有 1。

###### 所以：❌ 不能广播

import torch def test_broadcast(data_1, data_2, name): print("=" * 50) print(name) print(f"data_1 =\n{data_1}") print(f"data_1.shape = {data_1.shape}") print(f"data_2 =\n{data_2}") print(f"data_2.shape = {data_2.shape}") try: data_3 = data_1 + data_2 print("\n✅ 可以广播") print(f"结果 =\n{data_3}") print(f"结果 shape = {data_3.shape}") except RuntimeError: print("\n❌ 不能广播")

if __name__ == "__main__":

========================================================== # 例子 1：标量 + 一维张量 # ========================================================== data_1 = torch.tensor([1, 2, 3]) # (3,) data_2 = torch.tensor(10) # () test_broadcast(data_1, data_2, "例子 1：标量 + 一维张量")

========================================================== # 例子 2：(2,3) + (3,)

========================================================== # data_1 = torch.tensor([[1, 2, 3], [4, 5, 6]]) # (2,3) # data_2 = torch.tensor([10, 20, 30]) # (3,) # test_broadcast(data_1, data_2, "例子 2：(2,3) + (3,)")

========================================================== # 例子 3：(2,3) + (2,1)

========================================================== # data_1 = torch.tensor([[1, 2, 3], [4, 5, 6]]) # (2,3) # data_2 = torch.tensor([[10], [20]]) # (2,1) # test_broadcast(data_1, data_2, "例子 3：(2,3) + (2,1)")

========================================================== # 例子 4：(2,3) + (1,3)

==========================================================

data_1 = torch.tensor([[1, 2, 3], [4, 5, 6]]) # (2,3) # data_2 = torch.tensor([[10, 20, 30]]) # (1,3) # test_broadcast(data_1, data_2, "例子 4：(2,3) + (1,3)")

========================================================== # 例子 5： # (2,3) + (2,2)

========================================================== # data_1 = torch.tensor([[1, 2, 3], [4, 5, 6]]) # (2,3) # data_2 = torch.tensor([[10, 20], [30, 40]]) # (2,2) # test_broadcast(data_1, data_2, "例子 5：(2,3) + (2,2) —— ")

==========================================================

<!-- page: 36 -->
例子 6： # (2,3) + (4,) # ========================================================== data_1 = torch.tensor([[1, 2, 3], [4, 5, 6]]) # (2,3) data_2 = torch.tensor([10, 20, 30, 40]) # (4,) test_broadcast(data_1, data_2, "例子 6：(2,3) + (4,)")

## 7.7 你可以记住这条规则

两个张量能不能广播：

从最后一个维度开始往前比较，每一维必须满足： ①两个数字相同 ②其中一个是1 ③其中一个张量没有这一维 上面三个条件 只要满足一个即可

例如：

(2, 3, 4) (3, 1)

右边开始：

4 vs 1 →可以 3 vs 3 →可以 2 vs 空→可以

所以可以广播。
