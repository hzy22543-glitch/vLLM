# 从“照着运行”到“自己看懂和修改”：Python 与命令行学习手册

适用对象：已经完成本项目实验，但对命令组成、Python 语法和脚本执行流程还不熟悉的学习者。整理日期：2026-10-31。

本文只选你在 W6–W8 项目中真正需要的基础。学习目标是：**能解释命令、能读懂脚本、能写一个小型结果分析程序、能按报错定位问题。** 暂时不要求独立开发推理引擎。

原理与实验结论请配合 [项目复习手册](study-guide.md)；正式重跑按 [基线/并发步骤](baseline-concurrency.md) 或 [APC 步骤](reproduction.md)。本页的练习默认不启动模型，不覆盖正式实验。

## 学习范围：先学什么

| 层次 | 内容 | 达标要求 |
|---|---|---|
| 必须会用 | 进入目录、激活环境、读日志、运行脚本、查看帮助 | 不靠猜测能完成日常操作 |
| 必须能写 | 变量、列表、字典、判断、循环、函数、读取 JSON | 能写几十行的分析代码 |
| 必须能看懂 | 参数解析、异常、HTTP 请求、子进程、Git 基本流程 | 能解释项目脚本的执行过程 |
| 遇到再查 | 正则表达式、复杂 Shell 展开、生成器、嵌套推导式 | 看懂用途，不必现在默写 |
| 暂时不作为前置 | CUDA 内核、复杂 C++、元类、装饰器原理、异步框架源码 | 不妨碍你掌握当前项目 |

不需要先背完整 Python 教程。先掌握“文件 → 数据 → 校验 → 计算 → 输出”这条路径。

## 目录

1. [先分清在哪里输入什么](#part-01)
2. [目录、文件与路径](#part-02)
3. [拆开读懂命令及特殊符号](#part-03)
4. [Python 环境与项目运行](#part-04)
5. [日志、进程与 HTTP 排错](#part-05)
6. [Python 变量、类型和容器](#part-06)
7. [判断、循环和数据转换](#part-07)
8. [函数、模块与入口](#part-08)
9. [文件、JSON、JSONL 与 CSV](#part-09)
10. [参数、异常与外部命令](#part-10)
11. [逐段读懂自己的项目脚本](#part-11)
12. [动手写一个完整分析程序](#part-12)
13. [Git：从查看修改到提交](#part-13)
14. [常见错误与独立排查顺序](#part-14)
15. [学习安排、自测与速查](#part-15)

<a id="part-01"></a>

## 1. 先分清在哪里输入什么

### 1.1 三个环境不是一种语言

| 看到的环境 | 应输入什么 | 示例 |
|---|---|---|
| Windows PowerShell | Windows/PowerShell 命令 | wsl -d Ubuntu-24.04 |
| WSL Ubuntu 的 Bash 终端 | Linux 命令、程序启动命令 | cd、source、python3 |
| Python 交互环境，常见提示符 >>> | Python 语句 | print(1 + 2) |

先在 PowerShell 执行：

~~~powershell
wsl -d Ubuntu-24.04
~~~

之后本文标记为 bash 的命令都在 Ubuntu 中执行。不要把 Python 的 import json 直接当作 Bash 命令，也不要在 Python 的 >>> 后输入 cd。

项目路径和环境路径是你这台机器的实际安排；换机器需要替换。

### 1.2 提示符不属于命令

你可能看到：

~~~text
(.venv-vllm) administrator@w:~/vllm-lab-1$ python scripts/run_benchmark.py --help
~~~

只复制最后这部分：

~~~bash
python scripts/run_benchmark.py --help
~~~

左边分别提示虚拟环境、用户、主机、当前目录，末尾 $ 表示正在等待命令。它们不是参数。

### 1.3 Python 代码可以怎样执行

第一种：把代码保存成 .py 文件，然后启动：

~~~text
python3 文件名.py
~~~

第二种：一小句代码用 -c：

~~~bash
python3 -c 'print(2 + 3)'
~~~

输出 5。外层单引号让 Bash 把其中内容作为一个参数传给 Python；真正执行 print 的是 Python。

第三种：多行练习用 here-document：

~~~bash
python3 - <<'PY'
name = "vLLM"
print("正在学习", name)
PY
~~~

解释：

- python3 后面的 -：从标准输入读取程序；
- <<'PY'：后面多行作为输入，直到独占一行的 PY；
- PY 只是结束标记，不是 Python 关键字；
- 标记加单引号，避免 Bash 提前展开正文中的变量等内容；
- 结尾 PY 不要缩进，也不要漏掉。

本文的独立 Python 小例子可以放进这种结构运行，也可以保存到练习文件。不要把文中的所有示例拼成一个程序。

<a id="part-02"></a>

## 2. 目录、文件与路径

### 2.1 首先建立“当前目录”的概念

~~~bash
cd /home/administrator/vllm-lab-1
pwd
ls
~~~

逐行含义：

1. cd：切换当前目录。
2. pwd：打印当前目录。
3. ls：列出该目录里的名字。

预期 pwd 输出 /home/administrator/vllm-lab-1，ls 中能看到 README.md、scripts、data、results 等。

**脚本找不到时，第一步看 pwd，不是重新安装软件。**

### 2.2 绝对路径和相对路径

| 写法 | 含义 |
|---|---|
| /home/administrator/vllm-lab-1/data/baseline.jsonl | 从 Linux 根目录开始，绝对路径 |
| data/baseline.jsonl | 从当前目录开始找 |
| . | 当前目录 |
| .. | 上一级目录 |
| ~/vllm-lab-1 | 当前 Linux 用户家目录下的项目 |
| /mnt/d/models/... | WSL 中访问 Windows D 盘下的路径 |

Windows 文件管理器可以通过 WSL 的网络路径访问同一个文件，但不要把 Windows 路径直接塞到 Bash 命令中。

路径有空格就加引号。例如 cd "/mnt/d/My Documents"；没有引号时，空格会把路径拆成多个参数。

Linux 区分大小写。README.md 与 readme.md 不一定是同一个文件。

### 2.3 最常用的查看命令

在仓库根目录执行：

~~~bash
ls -lah
head -n 3 data/baseline.jsonl
tail -n 20 results/baseline/serial_run1/benchmark.log
wc -l data/baseline.jsonl
~~~

| 组成 | 意思 |
|---|---|
| ls -l | 详细显示文件信息 |
| ls -a | 包含以 . 开头的隐藏项 |
| ls -h | 把文件大小显示得容易阅读 |
| head -n 3 | 看开头 3 行 |
| tail -n 20 | 看最后 20 行 |
| wc -l | 统计换行数，用于辅助核对 JSONL 条数 |

head 显示的是行，不是前 3 个字符；一行 JSONL 可能很长。wc -l 严格说统计换行符，最后一行没换行时可能与记录数相差 1，最终条数应由解析程序确认。

### 2.4 搜索文件内容

如果已安装 rg：

~~~bash
rg -n "completed|failed" results/baseline/serial_run1/manifest.json
~~~

-n 显示行号；引号里面的 | 在这个正则表达式中表示“或者”，不是 Shell 管道。

这台 WSL 环境可能没有 rg；不必为完成练习专门安装，可以用：

~~~bash
grep -nE 'completed|failed' results/baseline/serial_run1/manifest.json
~~~

grep 的 -E 启用扩展正则。先掌握查关键词和行号即可，不必马上学习复杂正则。

### 2.5 创建和复制练习文件

~~~bash
mkdir -p runs/programming-practice
cp -n results/baseline/serial_run1/result.json runs/programming-practice/sample-result.json
~~~

mkdir -p 允许父目录已存在；cp -n 避免覆盖已存在的同名目标。目标已存在时，不要假定这次一定复制了新内容。

本手册将练习输出放到 runs/，原始结果在 results/。这是两种不同用途的目录。

目前不需要靠删除文件练习命令。已有实验目录报“已存在”时，先检查内容，再换一个新名字。

<a id="part-03"></a>

## 3. 拆开读懂命令及特殊符号

### 3.1 一条命令通常由三部分组成

~~~text
程序名    选项/参数    输入或目标
~~~

例如：

~~~bash
python3 scripts/run_benchmark.py --dataset data/baseline.jsonl --model /mnt/d/models/Qwen2.5-1.5B-Instruct --output-dir runs/programming-preview --apc off --cache-state cold --dry-run
~~~

| 部分 | 作用 |
|---|---|
| python3 | 启动 Python 解释器 |
| scripts/run_benchmark.py | 让解释器执行哪个脚本 |
| --dataset 后的值 | 指定数据文件 |
| --model 后的值 | 指定模型/tokenizer 路径 |
| --output-dir 后的值 | 指定拟保存位置 |
| --apc off | 要求当前服务的 APC 应为关闭 |
| --cache-state cold | 不做目标前缀预热 |
| --dry-run | 只显示计划调用，不真正压测 |

--dry-run 是开关，不需要跟 true。--dataset 则必须有值。具体有哪些参数，要看这个脚本自己的 --help，不是所有程序都支持相同参数。

这里的系统 python3 仅用来预览；正式推理必须使用已装好依赖的环境。预览成功不证明模型已加载或服务已启动。

### 3.2 长命令为什么分成几行

同一条预览命令也可以写成：

~~~bash
python3 scripts/run_benchmark.py \
  --dataset data/baseline.jsonl \
  --model /mnt/d/models/Qwen2.5-1.5B-Instruct \
  --output-dir runs/programming-preview \
  --apc off \
  --cache-state cold \
  --dry-run
~~~

Bash 中行末的反斜杠表示“下一行仍属于同一条命令”。**反斜杠后不能再留空格或注释。** 最后一行不需要反斜杠。

如果漏掉中间的反斜杠，下一行的 --model 可能被当成新程序，于是出现 command not found。

反斜杠续行是 Bash 写法，不能默认用于 PowerShell。

### 3.3 参数为什么要加引号

~~~bash
model_path="/mnt/d/models/Qwen2.5-1.5B-Instruct"
printf '%s\n' "$model_path"
~~~

'%s\n' 是格式字符串：%s 代表"待填入的字符串"，\n 代表"换行符"

"$model_path" 是参数：会被依次填入 %s 的位置

第一行给 Bash 变量赋值，等号两边没有空格。第二行显示变量内容。

- "$model_path"：取变量的值，并保持为一个参数。
- '$model_path'：普通文字，不展开变量。
- Python 里使用变量不加 $；Bash 里读取变量常加 $。

当前设置只作用于这个终端会话。新开终端需要重新设置。

### 3.4 管道和重定向

| 符号 | 含义 |
|---|---|
| > 文件 | 把标准输出写到文件，默认可能覆盖 |
| >> 文件 | 追加到文件末尾 |
| \| | 左边程序的标准输出交给右边程序 |
| 2>&1 | 把标准错误连接到当前标准输出目标 |
| && | 左边成功返回后才执行右边 |
| # | Shell 注释，通常到本行末尾 |

项目启动脚本中：

~~~text
vllm serve ... 2>&1 | tee "$log_file"
~~~

意思是把服务的普通输出和错误输出一起交给 tee。tee 同时显示在终端并写入日志文件。这里的 ... 表示省略内容，不能原样作为完整启动命令运行。

2>&1 不是“把错误写到名叫 1 的文件”。1、2 分别是标准输出、标准错误的文件描述符编号。顺序也有影响，当前先合流再进入管道。

保护练习文件：

~~~bash
mkdir -p runs/programming-practice
set -o noclobber
printf '%s\n' '这是一行练习日志' > runs/programming-practice/first-note.txt
~~~

第一次会新建文件；再次执行写入行时会拒绝覆盖。若文件已存在，这是预期保护，不是程序损坏。noclobber 只保护当前 Shell 中相应重定向行为，不能替代程序自己的文件检查。

### 3.5 退出码

命令成功通常返回 0，非零表示失败或特殊状态。刚执行完一条命令后，可以在 Bash 输入：

~~~bash
echo $?
~~~

它只代表**紧邻上一条命令**的退出码。中间执行了其他命令，结果就变了。

不是屏幕上没有红字就代表成功。Python 的 subprocess.run(..., check=True) 正是根据子进程返回码决定是否抛异常。

<a id="part-04"></a>

## 4. Python 环境与项目运行

### 4.1 cd 和 source 的作用不同

~~~bash
cd /home/administrator/vllm-lab-1
source /home/administrator/ai-infra/.venv-vllm/bin/activate
which python
python --version
python -m pip --version
~~~

cd 决定相对路径从哪里开始；source 激活环境，让当前终端优先找到该环境中的 Python 与程序。

which python 应指向 ai-infra/.venv-vllm/bin/python。仅看到当前目录里有 .py 文件，并不说明依赖装在正确环境。

激活环境不会启动服务，也不会下载模型。离开虚拟环境可执行 deactivate。

### 4.2 为什么常写 python -m pip

-m 表示让这个 Python 运行指定模块。例如：

~~~bash
python -m pip show vllm
python -m json.tool results/baseline/serial_run1/manifest.json
~~~
1. 为什么要写 python -m pip，而不是直接写 pip？
电脑里经常不止一个 Python（比如系统自带一个，虚拟环境 .venv-vllm 里又有一个）。

直接敲 pip ...：系统可能会不小心调用了外面系统的 pip，结果把包安装到了错误的地方，或者查错了环境。

敲 python -m pip ...：意思是“请用我现在激活的这个 python，去运行它自己肚子里的 pip 模块”。这样能 100% 保证你看的、装的都是当前虚拟环境里的东西。

第一条：python -m pip show vllm
python -m pip：启动当前 Python 的包管理器（pip）。

show vllm：查看 vllm 这个软件包的详细信息（比如装没装上、版本号是多少、装在哪个文件夹里）。

第二条：python -m json.tool results/baseline/serial_run1/manifest.json
json.tool：这是 Python 自带的一个“JSON 美化小工具”模块。

整句作用：有些 .json 文件打开后所有文字挤成一团（甚至只有一整行），人眼很难看清。运行这条命令，Python 就会用自带的

第一条查看当前 Python 对应环境里的 vLLM 包信息；第二条用标准库格式化显示 JSON，不修改文件。

使用 python -m pip，可以减少“pip 装到另一个 Python 里”的混淆。别把 python -m 脚本文件.py 当作任意脚本的通用写法：运行路径用 python 文件.py，运行模块用 python -m 模块名。

### 4.3 哪些操作不需要 GPU

~~~bash
python3 scripts/check_repository.py
python3 scripts/analyze_project.py --output-dir runs/programming-recomputed
python3 -m unittest discover -s tests -v
~~~

依次是检查证据/链接、复算派生报告、运行测试。第二条会写新报告目录；其他两条主要做验证。它们不是模型性能重跑。

-s tests 指定测试起始目录；-v 显示更详细的测试名称。

这些分析代码只需要 Python 标准库。绘图、tokenizer 或实际推理需要相应依赖，不要把所有操作都理解成“必须开 GPU”。

### 4.4 启动服务和启动压测是两个动作

以下会加载模型、占用 GPU；**只在准备正式重跑时执行**，不是本手册的无 GPU 练习：

~~~bash
bash scripts/serve.sh off /mnt/d/models/Qwen2.5-1.5B-Instruct
~~~

bash 执行 Shell 脚本；off 和模型目录是按顺序传入的两个位置参数。服务会保持前台运行，终端不返回提示符属于正常现象。

另一个终端运行压测。每个终端分别进入目录、激活环境。不能在服务还占据前台时继续把压测命令输入给它。

<a id="part-05"></a>

## 5. 日志、进程与 HTTP 排错

### 5.1 普通查看与持续跟踪

~~~bash
tail -n 40 results/baseline/serial_run1/benchmark.log
~~~

显示最后 40 行后退出。

~~~bash
tail -f results/baseline/serial_run1/benchmark.log
~~~

持续等待新增内容；归档日志通常不会再变。按 Ctrl+C 停止 tail，仅结束查看进程，不会因此停止其他终端的服务。

Ctrl+C 的对象是当前终端前台进程。因此在服务终端按下会中断服务，在日志终端按下只会停止日志跟踪。

### 5.2 “没有输出”不一定是卡住

可能是：

- 输出被写入日志；
- 程序正在等待服务响应；
- 正在等待输入；
- 输出被缓冲；
- 进程确实异常。

先看日志与进程，不要重复启动多个压测器。

~~~bash
ps -eo pid,etime,args | grep '[v]llm'
~~~

ps 显示进程；pid 是进程编号；etime 是已运行时长；args 是命令行。grep 的 [v]llm 能匹配 vllm，同时避免简单匹配到搜索命令自身的那段字面文本。

现在只需会查看，别在不确定进程职责时批量结束 Python 进程。

### 5.3 curl 是发 HTTP 请求的程序

服务已启动时，可检查：

~~~bash
curl --noproxy '*' -i http://127.0.0.1:8000/health
~~~

| 部分 | 含义 |
|---|---|
| curl | HTTP 客户端 |
| --noproxy '*' | 此次请求不经过代理；引号避免 * 被 Shell 展开 |
| -i | 同时显示响应头，便于看状态码 |
| 127.0.0.1 | 本机地址 |
| 8000 | 服务端口 |
| /health | 健康检查路由 |

GET 通常读取信息；POST 常提交带正文的操作。Python 项目的 request_json 在 payload 不为空时将 JSON 编成字节并发送正文。

健康检查返回 200 仅说明该路由成功，不保证生成请求参数正确。你遇到的生成 400 就发生在输入与输出预算校验上。

### 5.4 GPU 查看只需先掌握一条

~~~bash
nvidia-smi
~~~

它显示 GPU、进程和资源信息。持续采样命令及各字段见正式复现文档。读得到数值不意味着已经定位瓶颈；本手册主要教操作语法，解释性能仍需对齐实验窗口。

<a id="part-06"></a>

## 6. Python 变量、类型和容器

### 6.1 变量是给值起名字

~~~python
completed = 200
duration = 116.0
model_name = "Qwen2.5-1.5B-Instruct"
apc_enabled = False
error = None

throughput = completed * 64 / duration
print(throughput)
~~~

| 值 | 类型 | 在项目里的用途 |
|---|---|---|
| 200 | int 整数 | 请求数、token 数 |
| 116.0 | float 浮点数 | 秒数、平均值 |
| "..." | str 字符串 | 路径、名字、日志 |
| False | bool 布尔值 | 开关、是否成功 |
| None | 空值 | 未记录或不适用 |

= 是赋值，== 才是比较。False 和 "False" 不一样：后者是非空字符串，在 if 中反而视为真。

变量名区分大小写，建议用 completed_requests 这种下划线写法；不要取名为 list、sum、json 覆盖常用函数或模块。

### 6.2 数字和字符串不能随便混算

~~~python
raw_count = "64"
count = int(raw_count)
seconds = float("0.5")
print(count / seconds)
print(type(raw_count), type(count))
~~~

int 转整数，float 转小数，str 转文字。CSV 中读出来的数字通常仍是字符串，计算前要转换。

"/" 是普通除法；"//" 是向下取整除法；"%" 是余数。项目的 repeats //= 2 表示 repeats = repeats // 2。

### 6.3 列表：有顺序的一组值

~~~python
output_lens = [64, 64, 64]
print(output_lens[0])
print(len(output_lens))
print(sum(output_lens))

output_lens.append(64)
print(output_lens[-1])
~~~

索引从 0 开始；[-1] 是最后一个；append 添加一个元素。长度为 3 的列表有效索引是 0、1、2，访问 [3] 会越界。

~~~python
values = [10, 20, 30, 40]
print(values[1:3])
~~~

切片包含开始位置，不包含结束位置，输出 [20, 30]。项目 ordered[1:] 表示去掉第一项后剩余部分。

### 6.4 字典：按名字取值

~~~python
result = {
    "completed": 200,
    "failed": 0,
    "duration": 116.0,
    "output_lens": [64, 64],
}
print(result["completed"])
print(result.get("error"))
print(result.get("missing", "没有这个字段"))
~~~

字典用大括号，键和值用冒号连接。["completed"] 要求字段存在，缺失会报 KeyError；get 缺失时默认返回 None，也可给默认值。

关键证据缺失时应该报错，不要为了继续跑就把所有字段都 get(..., 0)。缺少延迟不等于延迟为 0。

### 6.5 嵌套结构逐层读

~~~python
manifest = {
    "server_config": {
        "cache_config": {
            "enable_prefix_caching": False,
            "block_size": 16,
        }
    }
}
cache = manifest["server_config"]["cache_config"]
print(cache["block_size"])
~~~

先取 server_config，再取 cache_config，最后取 block_size。把复杂表达式拆成中间变量，更适合当前阶段。

项目里的 records[0]["prompt"] 表示：先取列表第一条记录，再取这条字典里的 prompt。

### 6.6 set：用于去重与检查

~~~python
output_lens = [64, 64, 64]
print(set(output_lens))
print(sorted(set(output_lens)))
~~~

集合去重，不要依赖其迭代顺序；sorted 得到排序后的列表。输出 [64] 说明这里只有一种输出长度，但还必须检查条数，不能只靠这一项宣布实验完整。

### 6.7 f-string：把值放进文字

~~~python
requests = 200
rate = 110.2988
print(f"成功 {requests} 条，输出吞吐 {rate:.2f} tokens/s")
print(f"run{3:02d}")
~~~

字符串前的 f 启用插值；{rate:.2f} 保留两位小数；{3:02d} 补零成 03。显示时四舍五入不意味着应把原始精度也删掉。

<a id="part-07"></a>

## 7. 判断、循环和数据转换

### 7.1 if：满足条件才执行

~~~python
completed = 200
failed = 0

if failed > 0:
    print("本轮有失败，需要检查")
elif completed == 0:
    print("没有完成请求")
else:
    print("继续检查长度和配置")
~~~

冒号后换行、缩进通常使用 4 个空格。缩进决定语句属于哪一块，不能随意对齐。

常用比较：==、!=、<、<=、>、>=。组合条件用 and、or、not，不是自然语言中的“且”“或”。

### 7.2 容器也能作为条件

空列表、空字典、空字符串、0、None 在 if 中都视为假。

~~~python
records = []
if not records:
    print("没有输入记录")
~~~

if args.warmups 在当前参数校验确保非负的前提下，表示预热次数非零。不要把这种简写到处套用，关键条件写清楚更容易读。

### 7.3 for：逐条处理

~~~python
latencies = [0.5, 0.6, 0.7]
total = 0.0
for latency in latencies:
    total += latency
print(total / len(latencies))
~~~

total += latency 等价于 total = total + latency。循环结束后才打印平均值，因此 print 与 for 同级缩进。

### 7.4 range 和 enumerate

~~~python
for i in range(3):
    print("预热编号", i)

names = ["low_rate", "serial"]
for index, name in enumerate(names, start=1):
    print(index, name)
~~~

range(3) 产生 0、1、2；不是 1、2、3。enumerate 在遍历值时同时给出编号。

### 7.5 zip：配对同一条请求的数据

~~~python
latencies = [0.65, 0.75]
ttfts = [0.02, 0.03]
output_lens = [64, 64]

if not (len(latencies) == len(ttfts) == len(output_lens)):
    raise ValueError("逐请求数组长度不一致")

for latency, ttft, tokens in zip(latencies, ttfts, output_lens):
    tpot_ms = (latency - ttft) / (tokens - 1) * 1000
    print(round(tpot_ms, 3))
~~~

三个变量按位置接收一组值。普通 zip 遇到最短序列末尾就停止，所以先校验长度，避免悄悄少算。

不能先分别对三个数组排序；排序后原本属于同一条请求的值可能不再对应。

### 7.6 列表推导式：循环的简写

容易理解的版本：

~~~python
ttfts = [0.02, 0.03]
ttft_ms = []
for value in ttfts:
    ttft_ms.append(value * 1000)
~~~

等价简写：

~~~python
ttfts = [0.02, 0.03]
ttft_ms = [value * 1000 for value in ttfts]
print(ttft_ms)
~~~

含过滤条件时：

~~~python
values = [1, -1, 2]
positive = [x for x in values if x > 0]
print(positive)
~~~

过滤适合明确业务需求，不是让你把慢请求或失败请求删掉使结果更好。当前阶段先能写普通循环，再学简写。

### 7.7 all 和 any

~~~python
output_lens = [64, 64, 64]
print(all(n == 64 for n in output_lens))
print(any(n != 64 for n in output_lens))
~~~

all：是否全部满足；any：是否至少一个满足。注意 all([]) 为 True，所以输入列表是否为空需要单独检查。

### 7.8 while：条件成立就继续

~~~python
repeats = 2000
while repeats > 500:
    repeats //= 2
print(repeats)
~~~

输出 500。项目用类似思路逐步缩短预热文本，但真正退出条件依赖 tokenizer 算出的长度，不是固定“重复 500 次就够”。

写 while 时要确保循环体会改变条件，或者在某条路径 break/return，否则可能无限循环。

<a id="part-08"></a>

## 8. 函数、模块与入口

### 8.1 函数把一件事写成可重复使用的步骤

~~~python
def output_throughput(total_tokens, duration):
    if duration <= 0:
        raise ValueError("duration 必须大于 0")
    return total_tokens / duration

rate = output_throughput(12800, 116)
print(round(rate, 2))
~~~

def 定义函数；括号里是输入参数；return 返回计算结果。定义函数不会立即执行函数体，调用才会执行。

print 是展示给人看；return 是把值交给调用者。只 print 没 return 的函数默认返回 None。

### 8.2 默认参数与关键字参数

~~~python
def format_rate(value, digits=2):
    return f"{value:.{digits}f}"

print(format_rate(110.2988))
print(format_rate(110.2988, digits=3))
~~~

digits=2 是默认值；调用时可以显式覆盖。项目 subprocess.run 的 check=True、timeout=... 都是关键字参数，名字表达用途，不是程序运行前给全局变量赋值。

### 8.3 局部变量

函数内部创建的普通变量主要在函数内部使用。不要依赖“我在另一个函数里设置过 count，这里就自动有”。

最清楚的做法是把必要数据作为参数传入，把结果 return 出来。项目 main 内部的小函数 save 能访问外层 manifest；这种嵌套作用域先理解用途即可，不必立即照搬。

### 8.4 import 和 from ... import ...

~~~python
import json
from pathlib import Path

path = Path("results/baseline/serial_run1/result.json")
result = json.loads(path.read_text(encoding="utf-8"))
print(result["completed"])
~~~

import json 后调用 json.loads；from pathlib import Path 后直接使用 Path。pathlib、json、csv、argparse、subprocess、statistics、hashlib 都属于本手册会用到的 Python 标准库，无需单独 pip 安装。

transformers、torch、vllm 是第三方包，依赖环境安装情况。

### 8.5 为什么最后常有这两行

~~~python
def main():
    print("开始分析")

if __name__ == "__main__":
    main()
~~~

直接运行这个文件时，__name__ 为 "__main__"，于是执行 main。被其他 Python 文件 import 时，不自动执行这里的 main。

它让同一文件既可作为命令行程序，也可以提供函数供测试导入。不是“Python 程序必须这样写才能运行”，而是很常见的组织方式。

<a id="part-09"></a>

## 9. 文件、JSON、JSONL 与 CSV

### 9.1 Path 的 / 是拼接路径

~~~python
from pathlib import Path

root = Path(".")
path = root / "results" / "baseline" / "serial_run1" / "result.json"
print(path)
print(path.exists())
print(path.is_file())
~~~

当左边是 Path 对象时，/ 连接路径；不是数值除法。Path(".") 的起点仍是当前工作目录，不会自动变成代码文件所在目录。

read_text 得到字符串；read_bytes 得到原始字节。JSON 解析一般使用文本，文件指纹一般使用字节。

### 9.2 JSON 文本变成 Python 对象

~~~python
import json

text = '{"completed": 200, "failed": 0, "enabled": false, "error": null}'
data = json.loads(text)
print(data["completed"])
print(data["enabled"], data["error"])
~~~

JSON 的 false/null 转成 Python 的 False/None。

- json.loads：字符串 → Python 对象，s 可以理解为 string；
- json.dumps：Python 对象 → JSON 字符串；
- json.load：从打开的文件对象读取；
- json.dump：向打开的文件对象写入。

JSON 对象键通常用双引号；不要将 Python 字典的单引号表示直接当合法 JSON。解析 JSON 不要用 eval。

### 9.3 安全地写一个新文件

下面只会新建练习文件，重复执行会报已存在：

~~~python
import json
from pathlib import Path

directory = Path("runs/programming-practice")
directory.mkdir(parents=True, exist_ok=True)
path = directory / "example-summary.json"
summary = {"说明": "学习练习", "completed": 200}

with path.open("x", encoding="utf-8") as f:
    json.dump(summary, f, ensure_ascii=False, indent=2)
    f.write("\n")
~~~

with 管理文件关闭；"x" 表示排他新建；"w" 则可能覆盖；"a" 追加。ensure_ascii=False 让中文直接显示，indent=2 让结构按两空格缩进。

Path.write_text 默认也可能覆盖目标，所以对正式证据不能随意使用。

### 9.4 JSONL：逐行解析

~~~python
import json
from pathlib import Path

path = Path("data/baseline.jsonl")
records = []
for line in path.read_text(encoding="utf-8").splitlines():
    if not line.strip():
        continue
    records.append(json.loads(line))

print("条数:", len(records))
print("第一条字段:", sorted(records[0].keys()))
print("输出预算:", records[0]["output_tokens"])
~~~

splitlines 拆成行；strip 检查去掉空白后的内容；continue 跳过本轮，进入下一行。

JSONL 是一行一个对象，不能对整个多对象文件直接 json.loads。对于很大的文件，应该 with open 后逐行遍历，而不是一次读入全部；当前数据规模可以先用这个直观写法。

### 9.5 CSV：表格里的数字需要转换

~~~python
import csv
from pathlib import Path

with Path("reports/concurrency-summary.csv").open(encoding="utf-8", newline="") as f:
    for row in csv.DictReader(f):
        rate = float(row["output_throughput"])
        print(row["group"], round(rate, 2))
~~~

DictReader 用表头作为字典键。字段值通常是字符串，float 转换后才能数值计算。newline="" 交由 csv 模块正确处理换行。

### 9.6 文件哈希不是性能指标

~~~python
import hashlib
from pathlib import Path

path = Path("data/baseline.jsonl")
digest = hashlib.sha256(path.read_bytes()).hexdigest()
print(digest)
~~~

sha256 对文件字节计算摘要；hexdigest 转成十六进制文字。用途是比对文件是否变化，不证明数据设计合理或模型性能好。

### 9.7 相似写法之间的区别

| 写法 | 含义 |
|---|---|
| len(records) | 记录条数 |
| len(records[0]) | 第一条字典有几个键，不是 token 数 |
| len(records[0]["prompt"]) | Python 字符串长度，不是模型 token 数 |
| result["input_lens"][0] | 保存的第一条请求实际输入 token 长度 |
| list.sort() | 原地排序，返回 None |
| sorted(values) | 返回新的排序列表 |
| mapping.copy() | 浅拷贝；嵌套对象仍可能共享 |
| a = b | 绑定到同一对象，不自动深拷贝 |

这几项尤其容易让“程序没报错，但结果算错”。

<a id="part-10"></a>

## 10. 参数、异常与外部命令

### 10.1 argparse 把命令行变成变量

下面是独立教学脚本，保存为 runs/programming-practice/args_demo.py 后运行：

~~~python
import argparse

parser = argparse.ArgumentParser(description="学习命令行参数")
parser.add_argument("--concurrency", type=int, default=1)
parser.add_argument("--apc", choices=["off", "on"], required=True)
parser.add_argument("--dry-run", action="store_true")
args = parser.parse_args()

print(args.concurrency)
print(args.apc)
print(args.dry_run)
~~~

~~~bash
python3 runs/programming-practice/args_demo.py --concurrency 32 --apc off --dry-run
~~~

预期依次输出 32、off、True。

| 代码 | 含义 |
|---|---|
| type=int | 将参数文本转换为整数 |
| default=1 | 没传时用 1 |
| choices=[...] | 只允许列出的值 |
| required=True | 用户必须提供 |
| action="store_true" | 出现开关时为 True，未出现时为 False |
| parse_args() | 读取并解析实际命令行 |
| args.concurrency | 获取解析后的值 |

命令行 --output-dir 通常对应 Python 的 args.output_dir：参数中的短横线转为属性名下划线。

学习方式：先运行 --help，再故意把并发写成 abc，观察类型报错；把 --apc off 去掉，观察必填参数报错。它们是教学失败，不会启动 GPU。

### 10.2 如何读 traceback

~~~text
File ".../run_benchmark.py", line ..., in main
    ...
ValueError: ...
~~~

建议先读**最后一行**：异常类型和原因；再向上找自己代码中的文件、行号和调用位置。

| 异常 | 常见意义 |
|---|---|
| FileNotFoundError | 路径不存在或当前目录错误 |
| FileExistsError | 排他新建时目标已存在 |
| KeyError | 字典缺少字段 |
| IndexError | 列表索引越界 |
| TypeError | 类型不匹配，例如字符串和数字相加 |
| ValueError | 类型可以理解，但具体值不合法 |
| JSONDecodeError | 文件不是合法 JSON 或内容未完整写完 |
| ModuleNotFoundError | 当前 Python 找不到模块 |
| SyntaxError / IndentationError | 代码语法或缩进不合法 |

不能只截图最上面几行；真正有用的原因往往在末尾。

### 10.3 raise、try、except、finally

~~~python
def divide_tokens(tokens, seconds):
    if seconds <= 0:
        raise ValueError("测量时间必须大于 0")
    return tokens / seconds

try:
    value = divide_tokens(12800, 0)
    print(value)
except ValueError as exc:
    print("无法计算：", exc)
finally:
    print("本次计算结束")
~~~

- raise：主动报告错误，不继续计算无意义结果。
- try：尝试执行可能失败的代码。
- except：只处理匹配的异常。
- as exc：将异常对象绑定到名字，便于读取。
- finally：正常或异常路径都执行收尾；突然断电、强制杀进程等仍可能阻止执行。

不要为了“程序跑完”写 except: pass 吞掉所有错误。失败应该留下原因。项目在 except 中记录 failed 后又 raise，让调用者知道这一轮失败。

### 10.4 assert 与正式输入校验

~~~python
values = [1, 2, 3]
assert len(values) == 3
~~~

assert 适合测试与开发中的内部假设。Python 开启优化模式时可能禁用断言，所以对外部文件的必要校验更适合显式 if ...: raise ...。

本手册完整小程序采用显式检查，不能仅靠断言阻止无效数据进入统计。

### 10.5 HTTP 请求的代码怎么读

项目里的请求过程可以拆成：

~~~text
Python 字典
→ json.dumps 变成 JSON 文字
→ encode 变成字节
→ urllib.request.Request 构建请求
→ opener.open 发送
→ r.read 读取响应字节
→ json.loads 解析响应
~~~

这里不是让你现在独立写完整 HTTP 客户端。先理解“发出的格式”和“返回的格式”是怎样转换的。

遇到 HTTPError 时，项目执行 e.read().decode(...) 读取错误正文，然后把状态码和正文写入 RuntimeError。只显示“400 Bad Request”不足以定位原因。

decode("utf-8", errors="replace") 的 replace 表示遇到无法解码的字节时用替代字符保留可读部分，避免错误处理本身再次因编码失败。

### 10.6 subprocess：Python 启动另一个程序

可直接运行的安全例子：

~~~python
import subprocess
import sys

command = [sys.executable, "-c", "print('child process OK')"]
result = subprocess.run(command, capture_output=True, text=True, check=True, timeout=10)
print(result.stdout.strip())
~~~

| 组成 | 含义 |
|---|---|
| sys.executable | 当前 Python 可执行文件位置 |
| command 列表 | 每个元素是一个命令参数 |
| capture_output=True | 把子进程输出收集起来 |
| text=True | 用字符串处理输出 |
| check=True | 非零退出码时报异常 |
| timeout=10 | 超过时间限制时报错 |
| result.stdout | 子进程标准输出 |

这种参数列表写法默认不经过 Shell，因此其中的 > 或 | 不会自动变成重定向/管道。不要为了模仿终端随意启用 shell=True。

项目将 stdout 指向日志文件，stderr=subprocess.STDOUT 把错误也写到同一日志；这是 Python 层面的输出管理。

<a id="part-11"></a>

## 11. 逐段读懂自己的项目脚本

### 11.1 先读流程，再读简写

打开 [run_benchmark.py](../scripts/run_benchmark.py)，按下面六个问题阅读：

1. 输入数据和配置从哪里来？——argparse 与 JSONL。
2. 会创建哪些文件？——结果目录、输入副本、manifest、日志、指标。
3. 正式压测前做什么？——版本和服务核验、预热、清缓存。
4. 如何调用官方压测器？——command() 生成列表，subprocess.run 执行。
5. 怎样确认成功？——完成数、失败数、实际输出长度等检查。
6. 异常如何收尾？——记录 failed、错误正文和结束时间。

不用第一遍就理解所有嵌套推导式。先把“输入—执行—输出”画在纸上。

### 11.2 把复杂列表推导式展开

项目写法：

~~~python
records = [json.loads(x) for x in dataset.read_text(encoding="utf-8").splitlines() if x.strip()]
~~~

等价的易读思路：

~~~python
records = []
text = dataset.read_text(encoding="utf-8")
lines = text.splitlines()
for line in lines:
    if line.strip():
        record = json.loads(line)
        records.append(record)
~~~

这两段是源码阅读片段，需要已有 dataset 和 json，不是独立完整程序。

你应能用第二种方式解释第一种。简短不天然更好；写自己的练习优先用看得懂的表达。

### 11.3 为什么结果目录 exist_ok=False

~~~python
out.mkdir(parents=True, exist_ok=False)
~~~

parents=True：允许创建缺失的父目录；exist_ok=False：最终目标已存在就报错。

这不是两个参数冲突。允许自动补父目录，不代表允许重复使用已有实验目录。它防止本轮覆盖上一轮证据。

### 11.4 为什么把数据复制进每轮目录

~~~python
shutil.copyfile(dataset, out / "dataset.jsonl")
~~~

使这一轮的结果有对应输入快照。随后对副本计算 SHA-256，便于核对实际使用的输入是否一致。

只有工作区 data/ 一份文件，之后若被重生成，旧结果就可能失去可核对的输入。复制与指纹各有作用。

### 11.5 为什么还要检查实际输出

脚本不能只检查“计划参数”，还要检查“实际结果”：

~~~python
expected = [row["output_tokens"] for row in records]
if result.get("output_lens") != expected:
    raise RuntimeError("实际输出长度与控制值不一致")
~~~

这段是项目逻辑的易读表达。你曾遇到输出长度被默认参数覆盖，就是这种检查可以发现的问题。

计划正确不等于执行正确；这条原则也适用于缓存状态、模型参数和请求条数。

### 11.6 Shell 启动脚本的读法

打开 [serve.sh](../scripts/serve.sh)。

~~~bash
set -euo pipefail
~~~

大致作用：

- -e：在若干未被条件语句等处理的命令失败时提前退出，并非所有失败都必然退出；
- -u：引用未设置变量通常报错；
- pipefail：管道前面的命令失败也能影响整个管道状态，避免 tee 成功掩盖服务失败。

项目中的：

~~~bash
mode="${1:?Usage: bash scripts/serve.sh on|off /absolute/model/path}"
~~~

$1 是第一个位置参数；大括号中的 :? 表示缺失或为空时给出提示并停止。$2 是第二个位置参数。

下面是阅读片段：

~~~bash
case "$mode" in
  on) apc_flag=--enable-prefix-caching ;;
  off) apc_flag=--no-enable-prefix-caching ;;
  *) echo "Mode must be on or off" >&2; exit 2 ;;
esac
~~~

case 根据 mode 选择参数；;; 结束一个分支；* 是其他输入；>&2 将提示写到错误输出。现在能看懂“选择开关并拒绝非法值”即可，不必默写 Shell 语法。

### 11.7 环境变量与命令参数不是一回事

~~~text
VLLM_SERVER_DEV_MODE=1 vllm serve ...
~~~

前面是只给该命令及其子进程传入的环境变量，后面才是程序和参数。本项目借助开发模式开放所需诊断/缓存管理接口，因此服务绑定本机地址用于实验。

Python 的 args.apc 则来自命令行参数解析，不是环境变量。--apc on 只要求实际服务状态匹配，不会替你切换已经运行的服务。

### 11.8 你现在需要掌握的库

| 库 | 在项目中的用途 | 优先度 |
|---|---|---|
| pathlib | 路径、读写文件 | 必须会用 |
| json | 解析结果、输入与 manifest | 必须会用 |
| csv | 读写汇总表 | 必须会用 |
| statistics | 均值、标准差 | 会查常用函数 |
| argparse | 命令行配置 | 必须能看懂并写简单参数 |
| hashlib | 文件指纹 | 看懂固定用法 |
| subprocess | 启动压测器并接管日志 | 看懂参数与失败行为 |
| urllib.request/error | HTTP 请求与错误正文 | 看懂本项目流程 |
| datetime/timezone | 记录 UTC 时间 | 理解时区，不混用时间口径 |
| transformers | tokenizer 与聊天模板 | 先看懂输入输出类型 |

<a id="part-12"></a>

## 12. 动手写一个完整分析程序

配套文件：[read_benchmark.py](examples/read_benchmark.py)。它只使用标准库，分析**单轮已成功的正式结果**。它是学习用的小程序，不替代项目全部协议验收。

### 12.1 从一个最小程序开始

先理解下面十来行：

~~~python
import json
from pathlib import Path

path = Path("results/baseline/serial_run1/result.json")
result = json.loads(path.read_text(encoding="utf-8"))

tokens = sum(result["output_lens"])
seconds = result["duration"]
rate = tokens / seconds

print("成功请求:", result["completed"])
print("失败请求:", result["failed"])
print("输出总量:", tokens)
print("输出吞吐:", round(rate, 3))
~~~

在仓库根目录运行，预期 200 成功、0 失败、12800 输出 tokens、约 110.299 tokens/s。

先不要背代码。逐行回答：这行得到什么类型？下一行为什么能用这个值？如果字段缺失会怎样？

### 12.2 完整程序比最小版本多做什么

| 部分 | 作用 |
|---|---|
| argparse | 不把结果路径写死，允许换一个文件 |
| summarize() | 校验并计算当前支持的指标 |
| percentile() | 按线性插值计算分位数 |
| 数组与数值校验 | 拒绝缺条、非有限值、不合法长度和时长 |
| try/except | 错误时说明原因并以非零状态退出 |
| --output | 可选地另存新文件，拒绝覆盖 |

计算顺序：

~~~text
读取 JSON
→ 确认成功数、失败数、数组长度
→ 确认数值合法、输出至少两个 token
→ 按同一请求配对 E2EL/TTFT/输出长度/排队
→ 计算 TPOT 与到达至完成
→ 汇总吞吐、平均值、P95
→ 显示或保存
~~~

程序不验证完整服务配置、缓存协议或 GPU 遥测，因此不能用它宣布一整个实验通过验收。

### 12.3 先查看帮助，再运行

~~~bash
cd /home/administrator/vllm-lab-1
python3 docs/examples/read_benchmark.py --help
python3 docs/examples/read_benchmark.py results/baseline/serial_run1/result.json
~~~

result_file 是位置参数，没有 -- 前缀。--output 是可选具名参数。

预期主要值：

| 字段 | 约值 | 单位 |
|---|---:|---|
| requests | 200 | 条 |
| output_tokens | 12800 | tokens |
| output_throughput_tokens_per_s | 110.299 | tokens/s |
| mean_tpot_ms | 8.886 | ms/token |
| p95_e2el_ms | 586.536 | ms |
| p95_arrival_ms | 110282.339 | ms |

单轮值与三轮合并报告允许略有不同。

### 12.4 保存到新的练习文件

~~~bash
python3 docs/examples/read_benchmark.py \
  results/baseline/serial_run1/result.json \
  --output runs/programming-practice/serial-summary.json
~~~

父目录会自动创建。第一次保存成功；再次用同一路径会报 File exists，以防覆盖。可以改为 serial-summary-2.json，而不是把原始结果作为输出路径。

### 12.5 真正手写和修改的方法

如果习惯图形编辑器，用熟悉的编辑器打开 Python 文件即可。在 WSL 终端也可用 nano（若已安装）：

~~~bash
mkdir -p runs/programming-practice
cp -n docs/examples/read_benchmark.py runs/programming-practice/my_analysis.py
nano runs/programming-practice/my_analysis.py
~~~

nano 中 Ctrl+O 保存、回车确认文件名、Ctrl+X 退出。改的是练习副本，不是正式原始数据。

修改后先检查语法：

~~~bash
python3 -m py_compile runs/programming-practice/my_analysis.py
~~~

成功通常没有输出；这只证明语法可编译，不能证明指标计算正确。随后再用真实结果运行。

### 12.6 六级练习：逐级完成即可

**练习 1：只换文件，不改代码。**

把输入换为 results/concurrency/c128_run1/result.json。应读到 512 请求、32768 输出 tokens；吞吐约 4454.43 tokens/s。注意这是 run1，不是合并值 4325.56。

**练习 2：加一个简单字段。**

在 summarize 的返回字典中加入 duration_s，值取 duration。先加逗号，再添加键值对，注意字典每项之间的逗号。

**练习 3：增加 P50。**

复用 percentile(result["latencies"], 0.50) * 1000。不要另写一套不同排序口径。

**练习 4：故意输入不存在的文件。**

运行程序，把输入文件名写成 runs/programming-practice/not-created.json。应清楚报文件不存在并失败退出，而不是输出全 0 报告。

**练习 5：拒绝无效输入。**

复制 result.json 到 runs/ 练习目录，用编辑器仅把副本 duration 改为 0。程序应拒绝计算，不产生合法吞吐。

**练习 6：扩展为三轮合并。**

用 Path(...).glob("serial_run*/result.json") 找到三个文件，分别读取。输出总 tokens 除以总 duration；不要直接把三个吞吐求平均冒充合并吞吐。预期约 110.338 tokens/s。

练习 6 的关键骨架：

~~~python
import json
from pathlib import Path

paths = sorted(Path("results/baseline").glob("serial_run*/result.json"))
if len(paths) != 3:
    raise ValueError("预期找到 3 轮")
runs = [json.loads(p.read_text(encoding="utf-8")) for p in paths]
tokens = sum(r["total_output_tokens"] for r in runs)
seconds = sum(r["duration"] for r in runs)
print(round(tokens / seconds, 3))
~~~

这是基于已验收归档的教学简版。若用到未知的新结果，应逐轮校验成功状态、配置与数据一致性，不能只靠 glob 找到三个目录就直接汇总。

### 12.7 怎样知道自己不是在机械复制

遮住示例后，能独立完成以下四步即可：

1. 读取一个 JSON 文件。
2. 取出 output_lens、duration、completed、failed。
3. 对失败与非正时长报错，计算输出吞吐。
4. 打印带单位的结果。

之后再加入函数和 argparse。不要一开始就强迫自己从零写出完整版本。

<a id="part-13"></a>

## 13. Git：从查看修改到提交

### 13.1 四个位置

~~~text
工作区：你正在编辑的文件
→ 暂存区：准备放入下一次提交的修改
→ 本地仓库：已经 commit 的版本
→ GitHub：push 后的远端版本
~~~

保存文件不等于 commit；commit 不等于上传；push 才把提交发送到远端。

### 13.2 每次先看自己改了什么

~~~bash
git status --short
git diff
git diff --cached
~~~

git diff 看通常尚未暂存的修改；git diff --cached 看已暂存的修改。新的未跟踪文件一般不会在普通 git diff 中显示内容，要自己打开检查。

| 状态 | 常见含义 |
|---|---|
| ?? | 未跟踪文件 |
|  M | 工作区修改，尚未暂存 |
| M  | 修改已经暂存 |
| A  | 新文件已经暂存 |

短状态前两列分别表示暂存区、工作区状态，因此空格位置有意义。

### 13.3 提交具体文件

下面是操作模式，不要把中文占位文字直接运行：

~~~text
git add 你确认要提交的文件路径
git diff --cached --check
git diff --cached
git commit -m "清楚描述这次修改"
git push origin main
~~~

优先明确文件名，而不是不查看内容就 git add .。这样更容易避免把其他尚未完成的修改一起提交。

git diff --check 查空白问题，不证明代码逻辑正确。提交前仍应执行与修改相关的验证。

origin 是远端名字，main 是分支名。push 被拒绝时先看原因；不要靠强制推送处理一切问题。

### 13.4 查看历史

~~~bash
git log -5 --oneline
git diff --stat
~~~

第一条看最近五次提交；第二条看尚未暂存修改的统计概况。

.gitignore 用来忽略某些未跟踪文件，不会自动停止跟踪已经入库的文件。项目的 runs/ 默认不提交，因此练习副本通常不会污染提交清单。

恢复或删除修改前先理解内容。本阶段不需要背 reset --hard、clean -fd 等会丢弃工作的命令。

<a id="part-14"></a>

## 14. 常见错误与独立排查顺序

### 14.1 先分清错误来自哪一层

| 现象 | 所在层 | 先检查 |
|---|---|---|
| command not found | Shell 找程序 | 拼写、环境、which |
| can't open file | Python 找脚本 | pwd、相对路径、大小写 |
| ModuleNotFoundError | Python 找模块 | which python、python -m pip show |
| JSONDecodeError | 解析文件 | 是否读错格式、文件是否完整 |
| KeyError | 数据结构 | 字段真实名称、文件是否为预期版本 |
| HTTP 400 | 服务拒绝请求参数 | 响应正文、长度、模型名、消息格式 |
| 连接拒绝 | 网络/服务 | 服务是否启动、端口是否一致 |
| FileExistsError | 保存协议 | 目标是否已有结果，改用新目录 |
| 数字很奇怪但不报错 | 统计逻辑 | 秒/毫秒、数组配对、分母、样本范围 |

### 14.2 固定的五步排查法

1. 读完整末尾错误，记录执行命令。
2. 确认当前目录与 Python 环境。
3. 找到最小失败步骤，避免整套实验反复重跑。
4. 打印相关对象的类型、长度、键名与少量样本。
5. 修正后重跑相应检查，对照预期值。

有用的临时调试语句：

~~~python
print(type(result))
print(result.keys())
print(len(result["output_lens"]))
print(result["output_lens"][:5])
~~~

这是已有 result 时的阅读/调试片段。不要一次打印全部生成文本与环境变量；信息太多难以定位，也可能包含不该发布的内容。

### 14.3 三种“不报错但算错”

**单位错：** latencies 数组为秒，报告要求毫秒时乘 1000；mean_ttft_ms 已经是毫秒，不能再乘一次。

**对象错：** len(record) 数字典字段；len(prompt) 数字符串；两者都不是 tokenizer token 数。

**统计错：** mean(P95 每轮) 不是合并全部请求的 P95；mean(每轮吞吐) 不是总量/总时长。先说清统计对象，再写代码。

### 14.4 会使用 AI，也要会验证

给 AI 的问题至少包含：目标、完整命令、错误末尾、相关函数和输入结构。不要只说“报错了帮我改”。

拿到修改后，自己核对：

- 它是否改了原本要控制的条件？
- 有没有吞掉异常、把缺失值变成 0？
- 有没有覆盖原始结果？
- 是否只是让代码运行，却换了指标口径？
- 是否能用一个小例子手算验证？

你最需要掌握的不是默写所有代码，而是能识别这些会让结论失真的改动。

<a id="part-15"></a>

## 15. 学习安排、自测与速查

### 15.1 建议分七次学习

| 次数 | 内容 | 必须完成的动作 |
|---|---|---|
| 1 | 第 1–3 章 | 独立进入目录，解释一条多行命令 |
| 2 | 第 4–5 章 | 分清环境/服务/客户端，读懂一条日志 |
| 3 | 第 6 章 | 自己写一个列表和嵌套字典，并取出值 |
| 4 | 第 7–8 章 | 用循环和函数计算一组数的平均值 |
| 5 | 第 9–10 章 | 读取真实 JSON，给小脚本加参数和错误处理 |
| 6 | 第 11–12 章 | 跑通完整示例，完成至少前四级练习 |
| 7 | 第 13–14 章 | 查看 Git 差异，独立解释一个失败案例 |

每次约 45–90 分钟，可自行拆分。卡住时先缩小例子，不用回去重跑 GPU 实验。

### 15.2 20 道自测题

1. cd 与 source 分别改变什么？
2. 为什么新终端可能找不到 vllm？
3. 终端提示符中的 $ 是否要复制？
4. --dry-run 为什么不跟 true？
5. Bash 续行反斜杠后为什么不能再加空格？
6. >、>>、| 分别做什么？
7. Python 字符串 "False" 在 if 中是真还是假？
8. 列表长度为 3，最后一个正索引是多少？
9. 字典 result["duration"] 与 result.get("duration") 有什么区别？
10. len(prompt) 是否等于模型输入 token 数？
11. 普通 zip 为什么可能悄悄漏掉数据？
12. print 与 return 有什么区别？
13. import 一个文件时，入口保护为什么有用？
14. JSONL 为什么要逐行解析？
15. 文件打开模式 x 与 w 有什么区别？
16. 为什么 CSV 数字通常需要 float 转换？
17. 为什么不能用 except: pass 处理所有实验异常？
18. subprocess 的参数列表中写 | 会自动成为管道吗？
19. git commit 是否等于上传 GitHub？
20. 语法检查通过是否说明统计结果正确？

<details>
<summary>展开参考答案</summary>

1. cd 改当前目录；source 激活环境时改变当前 Shell 的命令查找等设置。
2. 环境激活只作用于原终端，新终端需要重新检查/激活。
3. 不复制，提示符不属于命令。
4. 它使用 store_true，出现开关本身就表示 True。
5. 反斜杠必须直接连接换行；后面有空格就不再按预期续行。
6. 覆盖式重定向、追加式重定向、把左程序输出交给右程序。
7. 真，因为它是非空字符串，和布尔 False 不同。
8. 2；也可用 -1。
9. 前者缺失时报 KeyError，后者缺失默认返回 None；关键字段缺失不应随意填 0。
10. 不等于，需要 tokenizer 或实际结果中的 token 长度。
11. 默认在最短序列末尾停止；应先校验长度或使用合适的严格策略。
12. print 展示内容，return 返回值给调用者。
13. 防止导入时意外执行 main，同时允许复用函数。
14. 每行是一个对象，整个文件通常不是单个 JSON 文档。
15. x 拒绝覆盖已有文件，w 可能截断覆盖。
16. CSV 读取字段通常是文本，需转数值才能计算。
17. 会隐藏失败原因，让无效结果看起来成功。
18. 不会；默认不经 Shell，每个元素只是参数。
19. 不等于，commit 创建本地版本，push 才发送到远端。
20. 不说明；单位、配对、控制条件和统计口径仍可能错误。

</details>

### 15.3 最小命令速查

| 要做什么 | 命令模式 |
|---|---|
| 进入 Ubuntu | wsl -d Ubuntu-24.04，在 PowerShell 执行 |
| 查看当前位置 | pwd |
| 进入项目 | cd /home/administrator/vllm-lab-1 |
| 激活环境 | source /home/administrator/ai-infra/.venv-vllm/bin/activate |
| 确认 Python | which python |
| 查看脚本参数 | python 脚本.py --help |
| 格式化显示 JSON | python -m json.tool 文件.json |
| 查看日志末尾 | tail -n 40 文件.log |
| 跟踪日志 | tail -f 文件.log，Ctrl+C 结束查看 |
| 查看修改 | git status --short、git diff |
| 检查项目证据 | python3 scripts/check_repository.py |
| 运行学习程序 | python3 docs/examples/read_benchmark.py 结果路径 |

表中的“脚本.py”“文件.json”“结果路径”是占位说明，要换成真实存在的路径，不能原样复制。

### 15.4 最小 Python 速查

| 需求 | 常见写法 |
|---|---|
| 判断 | if 条件: |
| 遍历 | for item in items: |
| 定义函数 | def name(argument): |
| 返回结果 | return value |
| 列表第一项 | values[0] |
| 字典字段 | result["completed"] |
| 记录条数 | len(records) |
| 求和 | sum(values) |
| 转换小数 | float(text) |
| 字符串转 JSON 对象 | json.loads(text) |
| 对象转 JSON 字符串 | json.dumps(data, indent=2) |
| 读取文本 | path.read_text(encoding="utf-8") |
| 报告错误 | raise ValueError("原因") |
| 显示变量 | print(f"数量：{count}") |

带冒号的语句还需要下一行正确缩进的语句体，表格不是完整可运行程序。

### 15.5 最终验收标准

你能独立写出“读一轮结果 → 检查是否成功 → 计算吞吐 → 输出带单位的结果”的程序，再为它加输入参数，并解释每个关键步骤，就达到了本阶段必要的编程基础。

随后再逐步学习更复杂的统计、监控和并发编程，不必为了理解当前项目先学完所有 Python 或 Linux 内容。
