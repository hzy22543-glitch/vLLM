# 项目 Python 进阶语法与源码精读

更新：2026-11-02。适合已经掌握 Python 数据类型、函数、import、基本判断和循环，但尚不熟悉较复杂语法的学习者。

你现在不需要重新学习“什么是列表”。真正要补的是：**读懂项目中压缩的表达式，知道它的执行顺序、数据形状和副作用，再把它还原成自己会写的普通代码。**

这一版围绕真实脚本讲解。原来的终端与基础语法材料保留在 [命令行与基础参考](programming-cli-basics.md)，需要查命令时再打开。实验原理仍见 [项目复习手册](study-guide.md)。

## 阅读方法与学习目标

每节按“项目原句 → 输入长什么样 → 执行顺序 → 普通写法 → 易错点 → 小练习”学习。标有“可运行”的例子可直接用 Python 3.12 执行；“源码片段”依赖上下文，不要单独复制后期待运行。

必须掌握：推导式、生成器、解包、短路、条件表达式、海象运算符、排序键、集合比较、with、异常与子进程。

应能解释：内部函数和闭包、解析回调、正则分组、JSON 副本、Path 运算、时区与浮点近似比较。

暂时不用作为前提：装饰器实现、元类、复杂继承、异步事件循环内部、CUDA/C++。当前脚本并没有要求你先掌握这些才能理解实验。

### 目录

1. [先读懂整个项目的数据流](#advanced-01)
2. [推导式：过滤、变换、嵌套与展平](#advanced-02)
3. [生成器、next、any/all 与惰性求值](#advanced-03)
4. [解包、切片、zip 与字典展开](#advanced-04)
5. [条件表达式、短路和链式比较](#advanced-05)
6. [海象运算符 := 与表达式执行顺序](#advanced-06)
7. [lambda、排序键、集合与可哈希性](#advanced-07)
8. [嵌套字典、独立副本和 JSON 规范化](#advanced-08)
9. [内部函数、闭包和回调](#advanced-09)
10. [with、异常链、finally 与文件保护](#advanced-10)
11. [argparse、Path 与 subprocess 的组合](#advanced-11)
12. [正则、浮点、时区与绘图中的特殊写法](#advanced-12)
13. [沿真实脚本走完一轮实验与验收](#advanced-13)
14. [带答案的练习与检查方法](#advanced-14)
15. [阅读路线、命令解释与掌握清单](#advanced-15)

<a id="advanced-01"></a>

## 1. 先读懂整个项目的数据流

### 1.1 每个脚本负责哪一段

~~~text
build_workload.py：生成受控输入，检查真实 token 长度和公共前缀
        ↓
prepare_dataset.py：转换为压测器需要的 prompt/output_tokens JSONL
        ↓
serve.sh：启动模型服务，指定 APC、上下文和调度配置
        ↓
run_benchmark.py：组织单轮实验，调用官方压测器，保存原始证据
        ↓
audit_load.py / audit_prefix_cache.py：按不同实验协议验收原始证据
        ↓
analyze_project.py：整合三部分，导出统一结果
        ↓
plot_results.py：读取派生表格绘图
~~~

check_repository.py 另外检查原始文件指纹、数据副本与文档链接；collect_env.sh 记录环境背景。不是所有脚本都要按图重跑，已经归档的数据可以直接分析。

### 1.2 认清三个不同层次的“记录”

**输入记录**是一条请求：

~~~python
{"prompt": "解释吞吐量", "output_tokens": 64}
~~~

**单轮结果**是官方压测输出：

~~~python
{
    "completed": 200,
    "duration": 116.0,
    "ttfts": [0.02, 0.03],
    "latencies": [0.60, 0.61],
}
~~~

这里为方便阅读只列两个数组元素，不是合法的 200 条完整结果，不能拿去验收。

**验收后的 record**把一轮实验相关信息放在一起：

~~~python
{
    "path": path,
    "group": "serial",
    "manifest": manifest,
    "result": result,
    "sha256": digest,
}
~~~

因此 r["result"]["ttfts"] 的含义是：某轮记录 → 该轮官方结果 → 所有正式请求的 TTFT。许多复杂推导式只是沿这几个层次取数据。

### 1.3 阅读时给变量标注“形状”

例如在草稿上写：

~~~text
records：列表[轮记录]
ds：列表[单轮结果]
times：列表[列表[毫秒 TTFT]]
all_times：列表[毫秒 TTFT]
conditions：集合[配置 JSON 字符串]
~~~

这不是必须写进程序的类型声明，而是帮助理解的笔记。每遇到一次 for、索引或解包，就问：现在拿到的是一轮、一条请求，还是一个数字？

<a id="advanced-02"></a>

## 2. 推导式：过滤、变换、嵌套与展平

### 2.1 单层推导式先读 for，再读 if，最后读输出表达式

源码片段，来自 [run_benchmark.py](../scripts/run_benchmark.py)：

~~~python
records = [
    json.loads(x)
    for x in dataset.read_text(encoding="utf-8").splitlines()
    if x.strip()
]
~~~

虽然 json.loads 写在前面，理解执行顺序应从 for 开始：

1. 读取文件并拆成各行。
2. 拿到一行，叫 x。
3. 检查 x.strip() 是否非空。
4. 只有通过过滤，才执行 json.loads(x)。
5. 将解析结果放进新列表。

普通写法：

~~~python
records = []
for line in dataset.read_text(encoding="utf-8").splitlines():
    if line.strip():
        records.append(json.loads(line))
~~~

**if 在这里负责“决定是否保留”，不是为每一条记录选择两种值。**

可运行例子：

<!-- runnable -->
~~~python
import json

lines = ['{"id": 1}', '   ', '{"id": 2}']
records = [json.loads(line) for line in lines if line.strip()]
print(records)
~~~

输出两个字典，空白行不会进入 json.loads。若某非空行是坏 JSON，仍会报错；过滤空白不等于忽略所有坏数据。

### 2.2 两层 for 的顺序就是普通嵌套循环的顺序

源码片段，来自 [audit_load.py](../scripts/audit_load.py)：

~~~python
ttfts = [1000 * x for d in ds for x in d["ttfts"]]
~~~

输入想象为：

~~~text
ds[0]["ttfts"] = [0.01, 0.02]
ds[1]["ttfts"] = [0.03]
~~~

执行顺序：

~~~python
ttfts = []
for d in ds:
    for x in d["ttfts"]:
        ttfts.append(1000 * x)
~~~

先遍历轮次 d，再遍历这一轮中的请求 x，结果为 [10.0, 20.0, 30.0]。不是先把所有 d 和所有 x 随意配对。

可运行对照：

<!-- runnable -->
~~~python
ds = [{"ttfts": [0.01, 0.02]}, {"ttfts": [0.03]}]
compact = [1000 * x for d in ds for x in d["ttfts"]]
expanded = []
for d in ds:
    for x in d["ttfts"]:
        expanded.append(1000 * x)
assert compact == expanded
print(compact)
~~~

### 2.3 “嵌套列表”与“展平列表”只差括号位置

源码片段，来自 [audit_prefix_cache.py](../scripts/audit_prefix_cache.py)：

~~~python
times = [[t * 1000 for t in d["ttfts"]] for d in ds]
all_times = [t for run in times for t in run]
~~~

第一行外层每一项都是一张列表，保留轮次边界：

~~~text
times = [[10, 20], [30]]
~~~

第二行把两层展开成一层：

~~~text
all_times = [10, 20, 30]
~~~

为什么两种都要？

- 算每轮均值，再求轮间标准差，需要保留轮次。
- 算所有正式请求合并后的 P95，需要所有请求组成的一维数组。

如果不理解括号代表的数据形状，就容易把“轮间波动”和“请求间波动”混为一谈。

### 2.4 多层推导式也可以生成组合

源码片段：

~~~python
expected = {f"{g}_run{i}" for g in GROUPS for i in range(1, runs + 1)}
~~~

这次用大括号，得到集合。每一个 g 都搭配所有轮号 i。

可运行例子：

<!-- runnable -->
~~~python
groups = ["shared_off", "shared_on"]
runs = 2
expected = {f"{g}_run{i}" for g in groups for i in range(1, runs + 1)}
print(sorted(expected))
~~~

结果有四个目录名。集合不保证按生成顺序显示，所以打印时 sorted。

这里的两层循环是“每组都有每轮”的组合；上一节则是“每轮有自己的请求列表”。语法相似，数据关系不同。

### 2.5 字典推导式还要明确键和值

源码片段，来自 [plot_results.py](../scripts/plot_results.py)：

~~~python
data = {r["group"]: r for r in csv.DictReader(f)}
~~~

等价于：

~~~python
data = {}
for r in csv.DictReader(f):
    group = r["group"]
    data[group] = r
~~~

于是 data["shared_off"] 可以直接取该行。

注意：如果 group 重复，后面的行会覆盖前面的行。字典索引便于查找，但本身不会检查组名是否唯一。不要把“建出了字典”当作“输入通过验收”。

### 2.6 什么时候值得主动展开

满足任一情况，就先写普通循环：

- 两层以上遍历且伴随复杂条件；
- 要输出中间值调试；
- 需要说明为何某条数据被拒绝；
- 推导式里还夹着海象运算符或函数调用副作用。

展开不是能力不足。读源码可以认识简写；自己写代码应优先保证实验逻辑清楚。

<a id="advanced-03"></a>

## 3. 生成器、next、any/all 与惰性求值

### 3.1 列表推导式与生成器表达式

~~~python
squares_list = [x * x for x in range(3)]
squares_generator = (x * x for x in range(3))
~~~

前者马上生成完整列表；后者生成一个迭代器，按需要逐项计算。它不是“另一种能随意索引的列表”。

可运行例子：

<!-- runnable -->
~~~python
g = (x * x for x in range(3))
print(next(g))
print(list(g))
print(list(g))
~~~

输出：

~~~text
0
[1, 4]
[]
~~~

第一次 next 已经消费 0；list(g) 消费剩下的 1 和 4；再次消费就空了。不能把同一个生成器用来重复求和、重复遍历却期待自动从头开始。

### 3.2 为什么 sum 后面看起来没有方括号

源码片段：

~~~python
total = sum(d["total_output_tokens"] for d in ds)
~~~

for 表达式是生成器表达式。作为唯一位置参数时，可以省去自己的那层括号。

等价但会先建列表：

~~~python
total = sum([d["total_output_tokens"] for d in ds])
~~~

更直观的普通版本：

~~~python
total = 0
for d in ds:
    total += d["total_output_tokens"]
~~~

生成器不保证每个调用者都只用 O(1) 内存；调用者可能自己收集数据。这里主要理解“按需产出，不先在表达式层面建列表”。

### 3.3 next(生成器, 默认值)：找第一个符合条件的项

源码片段，来自 [build_workload.py](../scripts/build_workload.py)：

~~~python
return next(
    (i for i, (x, y) in enumerate(zip(a, b)) if x != y),
    min(len(a), len(b)),
)
~~~

这是本项目最值得拆开的句子之一：

1. zip(a, b)：配对相同位置的 token ID。
2. enumerate(...)：给每对加上索引 i。
3. i, (x, y)：嵌套解包。
4. if x != y：只保留第一次及后续不同的位置。
5. next：只需要第一个，因此找到后就不再向后扫描。
6. 若没有不同位置，返回较短序列长度。

普通版本：

~~~python
for i, (x, y) in enumerate(zip(a, b)):
    if x != y:
        return i
return min(len(a), len(b))
~~~

可运行：

<!-- runnable -->
~~~python
def prefix_length(a, b):
    return next(
        (i for i, (x, y) in enumerate(zip(a, b)) if x != y),
        min(len(a), len(b)),
    )

print(prefix_length([10, 20, 30], [10, 20, 99]))
print(prefix_length([10, 20], [10, 20, 30]))
print(prefix_length([], [10]))
~~~

输出 2、2、0。这正是公共前缀长度，而不是“不同 token 总数”。

### 3.4 默认值表达式仍会先求值

一个细节：next(generator, expensive_function()) 中，调用 next 之前就会执行 expensive_function()。只有生成器的内部计算是按需的，普通函数参数表达式不会自动延迟。

本项目默认值只是 min(len(a), len(b))，代价很小，没有问题。不要把昂贵读取或带副作用的操作放进默认值，然后误以为只有找不到时才执行。

### 3.5 不传默认值会怎样

next(g) 如果已经没有元素，会抛 StopIteration。项目查找 OFF/ON 摘要时使用 next，是在前面已经保证各组存在的前提下。

如果写面向未知输入的查询，可以显式提供 None，再检查“没找到”；但不能把缺少必要实验组静默当作合理结果。

### 3.6 any/all 也会提前停止

可运行：

<!-- runnable -->
~~~python
def checked(value):
    print("检查", value)
    return value > 0

answer = any(checked(x) for x in [-1, 2, 3])
print("结果", answer)
~~~

只检查 -1、2，找到 True 就停止，不再检查 3。all 则遇到第一个 False 即停止。

因此，用生成器配合 any/all，适合回答“至少一个/是否全部”，但不适合收集全部错误明细。项目 validate 用 problems.append 收集多个问题，和 require 立即失败是两种有意选择的策略。

还要记住：

~~~text
all([]) == True
any([]) == False
~~~

所以“全部请求满足长度”之前还要检查请求列表不是空的。

<a id="advanced-04"></a>

## 4. 解包、切片、zip 与字典展开

### 4.1 元组解包不是按变量名查找

源码片段：

~~~python
concurrency, rate, count = PROTOCOLS[section][group]
~~~

如果右边是 (32, "inf", 512)，则按位置依次赋给三个名字。右边元素数量不匹配会报 ValueError。

这比重复写 value[0]、value[1] 清楚，但必须知道协议三元组的顺序。

### 4.2 for 中的解包

源码片段：

~~~python
for flag, value in expected.items():
    require(option(command, flag) == value, f"{path}: wrong {flag}")
~~~

items 每次给出一对“键、值”；for 同时把它们解包成 flag、value。

不要写 for flag, value in expected 就以为也一样：直接遍历字典得到的是键。如果键是字符串，Python 可能尝试把字符串拆成两个字符，产生错误或更隐蔽的误解。

### 4.3 zip 与相邻切片

源码片段：

~~~python
zip(samples, samples[1:])
~~~

可运行观察：

<!-- runnable -->
~~~python
samples = ["A", "B", "C", "D"]
print(list(zip(samples, samples[1:])))
~~~

输出 [('A', 'B'), ('B', 'C'), ('C', 'D')]，便于检查相邻时间是否递增、相邻运行是否重叠、相邻序列的公共前缀。

samples[1:] 会创建一个新列表（当 samples 是列表时）；zip 本身则是迭代器。这是两种不同的执行行为。

### 4.4 不等长 zip 的风险

源码中 TPOT 计算依赖：

~~~python
zip(d["latencies"], d["ttfts"], d["output_lens"])
~~~

普通 zip 在最短序列结束时停止。项目先验收三条数组长度，再使用 zip。

Python 3.12 也能写 zip(a, b, strict=True)，让不等长报错，但这不代替单位、请求顺序和数值有效性检查。本次只加注释，不将项目算法改成新实现。

### 4.5 ** 在字典里是什么意思

源码片段：

~~~python
telemetry.append({"run": r["path"].name, **r["gpu"]})
~~~

不是乘方；这里表示把 r["gpu"] 中每一对键值展开到新字典。

可运行：

<!-- runnable -->
~~~python
gpu = {"temperature_max": 55, "gpu_samples": 12}
row = {"run": "c032_run1", **gpu}
print(row)
print(gpu)
~~~

新字典多了 run，原 gpu 不变。但这只是浅层组装，嵌套值仍可能共享对象。

如果后展开的映射里也有 run，会覆盖前面写的 run。换顺序会改变冲突结果。函数调用 func(**mapping) 则是把映射展开为关键字参数，不能把两种语法中的重复键处理混为一谈。

### 4.6 同样的符号，位置决定含义

| 写法 | 这里的含义 |
|---|---|
| 2 ** 3 | 乘方 |
| {"run": name, **gpu} | 字典展开 |
| function(**options) | 关键字参数展开 |
| [64] * count | 重复列表元素 |
| first, *rest = values | 扩展解包，rest 接收剩余项 |

最后一种当前脚本并不依赖，认识即可。重复嵌套可变对象如 [[]] * 3 会共享内部列表，不应照搬 [64] * count 的安全直觉。

<a id="advanced-05"></a>

## 5. 条件表达式、短路和链式比较

### 5.1 A if condition else B：选择一个值

源码片段：

~~~python
state = "hot" if group.startswith("shared") else "cold"
~~~

先判断条件，成立才计算/取 A，否则计算/取 B。不是先计算两边再任选一个。

与过滤推导式的区别：

~~~text
[x for x in values if x > 0]       只保留正数，长度可能变短
[x if x > 0 else 0 for x in values] 每项都保留，非正数改成 0
~~~

对实验数据不能随意把无效值改成 0，第二种仅用于说明语法。

### 5.2 or 不一定返回布尔值

源码片段：

~~~python
load_dir = args.load_report_dir or args.summary.parent
~~~

等价意图：用户指定的目录为真值时采用它，否则使用汇总文件所在目录。

可运行：

<!-- runnable -->
~~~python
from pathlib import Path

provided = None
fallback = Path("reports")
selected = provided or fallback
print(selected)
print(type(selected).__name__)
~~~

结果是 Path 对象，不是 True。or 返回第一个真值操作数；若都为假，则返回最后一个操作数。and 返回第一个假值操作数，否则返回最后一个。

这种回退与 dict.get(key, default) 不相同：get 只在键不存在时回退，键存在但值为 None 时返回 None。

### 5.3 短路可以保护后面的调用

源码片段：

~~~python
not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0
~~~

从左向右检查：

- 如果 v 不是数字，第一项为 True，or 立即结束，不调用 isfinite(v)。
- 如果是数字，再检查是否有限。
- 前两项都 False，才检查是否负数。

等价展开更容易调试：

~~~python
if not isinstance(v, (int, float)):
    invalid = True
elif not math.isfinite(v):
    invalid = True
else:
    invalid = v < 0
~~~

注意 bool 在 Python 中是 int 的子类，isinstance(True, int) 为 True。当前源码的这种类型检查不等于最严格 JSON 数值类型协议；需要排除布尔时应额外判断。这里解释现有行为，不把注释当作新增校验。

### 5.4 链式比较不是“上一项结果再与下一项比较”

源码片段：

~~~python
d["output_lens"] == [row["output_tokens"] for row in rows] == [64] * count
~~~

表达的是：

~~~text
实际数组 == 输入预算数组
并且
输入预算数组 == count 个 64
~~~

不是先得到 True，再拿 True 与列表比较。

同理 0 < a <= limit - b 表示输入为正，且不超过预留输出后的预算。中间表达式在链式比较中只计算一次，不要随意改成带副作用的重复调用。

### 5.5 is 和 == 在本项目中如何选择

- x is None：检查是否为 None 这个单例。
- success is True：要求明确布尔真，而不是任何真值对象。
- actual == expected：比较数值、字符串或列表内容。

不要使用 is 比较模型名字、普通整数或路径字符串。“某次试验好像相等”可能只是解释器复用了对象，不代表该比较语义正确。

<a id="advanced-06"></a>

## 6. 海象运算符 := 与表达式执行顺序

### 6.1 它在表达式中保存一个值

源码片段：

~~~python
require(not (issues := validate(d)), f"{path}: {issues}")
~~~

等价于：

~~~python
issues = validate(d)
require(not issues, f"{path}: {issues}")
~~~

validate 返回问题列表。空列表表示暂未发现这些检查项的问题，not [] 为 True；有问题则 require 抛异常。

为什么右边 f-string 能使用 issues？函数参数从左向右求值：先完成第一个参数中的赋值，再构造第二个参数字符串。

即使没有问题，错误消息字符串也会被构造，因为普通函数参数不会因为“这个消息也许用不上”而延迟计算。

### 6.2 括号不能随意删

在这个例子中，括号明确让 issues 接收 validate(d) 的完整结果，然后 not 再对列表取反。

学习时不要追求最短写法。遇到不熟悉的优先级，拆成两行既清楚又能减少误读。

### 6.3 推导式中的海象：先筛选，再使用匹配对象

源码片段，来自 counter()：

~~~python
values = [
    float(m.group(1))
    for line in path.read_text(encoding="utf-8").splitlines()
    if (m := pattern.match(line))
]
~~~

执行顺序：

1. 拿到一行。
2. pattern.match 可能返回 Match，也可能返回 None。
3. := 把结果保存为 m。
4. 只有 m 为真，才执行 float(m.group(1))。
5. 加入 values。

普通写法：

~~~python
values = []
for line in path.read_text(encoding="utf-8").splitlines():
    match = pattern.match(line)
    if match is not None:
        value_text = match.group(1)
        values.append(float(value_text))
~~~

这减少了一次重复匹配，也避免在 None 上调用 group。海象本身不代表多线程、异步或额外缓存，它只是表达式赋值。

### 6.4 可运行的缩小例子

<!-- runnable -->
~~~python
import re

lines = ["value 12", "# comment", "value 25"]
pattern = re.compile(r"^value\s+(\d+)$")
values = [int(m.group(1)) for line in lines if (m := pattern.match(line))]
print(values)
~~~

输出 [12, 25]。不要依赖循环结束后的 m 做额外业务逻辑；让它只服务这段匹配，代码更易懂。

<a id="advanced-07"></a>

## 7. lambda、排序键、集合与可哈希性

### 7.1 lambda 在这里就是一个小函数

源码片段：

~~~python
chronological = sorted(records, key=lambda r: r["manifest"]["started_utc"])
~~~

相当于：

~~~python
def start_time(record):
    return record["manifest"]["started_utc"]

chronological = sorted(records, key=start_time)
~~~

注意传的是 start_time，不是 start_time()。sorted 会把每条记录传给它，拿返回值当排序依据。

key 不修改原记录；sorted 返回新列表，原 records 顺序不变。list.sort() 则就地排序且返回 None。

### 7.2 为什么不按 run1/run2/run3 排

项目归档中 run3 可能更早执行。名字只是标识，不能据此判断先后。应按 manifest 的真实时间排序，再检查相邻运行是否重叠。

当前 started_utc 使用一致的 UTC ISO 格式，所以可这样比较字符串。若混合不同偏移、不同格式，不应默认字符串顺序等于时间顺序，应该解析为带时区 datetime 再比较。

可运行：

<!-- runnable -->
~~~python
records = [
    {"name": "run1", "manifest": {"started_utc": "2026-10-28T05:00:00+00:00"}},
    {"name": "run3", "manifest": {"started_utc": "2026-10-27T18:00:00+00:00"}},
]
ordered = sorted(records, key=lambda r: r["manifest"]["started_utc"])
print([r["name"] for r in ordered])
print([r["name"] for r in records])
~~~

新列表先 run3，原列表仍先 run1。

### 7.3 用集合比较完整批次

源码片段：

~~~python
require(
    actual == expected,
    f"missing={sorted(expected - actual)}, unexpected={sorted(actual - expected)}",
)
~~~

expected 是应该有的目录；actual 是实际目录。集合差分别查：

- expected - actual：缺少什么；
- actual - expected：意外多了什么。

可运行：

<!-- runnable -->
~~~python
expected = {"c032_run1", "c032_run2"}
actual = {"c032_run1", "c032_retry"}
print("缺少:", sorted(expected - actual))
print("意外:", sorted(actual - expected))
~~~

这样比“目录数量等于 2 就通过”严格，因为数量相同也可能内容不对。

### 7.4 为什么列表要变成 tuple 才能放进 set

源码片段：

~~~python
len({tuple(r["result"]["input_lens"]) for r in records}) == 1
~~~

逐步理解：

1. 取出每轮输入 token 长度列表。
2. 转为 tuple。
3. 放进集合去重。
4. 集合只有一种，说明所有轮的长度序列相同。

集合元素需要可哈希：它们要能提供稳定的查找标识。普通 list/dict 可变，不可哈希；由整数组成的 tuple 可哈希。tuple 内若仍含 list，也可能不可哈希。

这只比较 token 长度序列，不比较完整 token 内容。项目还用数据文件哈希检查输入字节一致性，两种证据不能互相代替。

<a id="advanced-08"></a>

## 8. 嵌套字典、独立副本和 JSON 规范化

### 8.1 为什么不能直接删原配置里的 APC 字段

源码片段：

~~~python
config = json.loads(json.dumps(record["manifest"]["server_config"]))
config["cache_config"].pop("enable_prefix_caching")
~~~

跨实验比较时，APC 是允许变化的因素，所以比较副本中去掉该字段。但原 manifest 应保持完整，后面仍可能用于报告与校验。

错误做法：

~~~python
config = record["manifest"]["server_config"]
config["cache_config"].pop("enable_prefix_caching")
~~~

第一行只是给同一对象另起名字，第二行会删除原对象的字段。

### 8.2 浅拷贝仍可能共享内部字典

可运行：

<!-- runnable -->
~~~python
original = {"cache": {"enabled": True}}
shallow = original.copy()
shallow["cache"]["enabled"] = False
print(original)
~~~

原对象也变成 False，因为只复制了外层字典，内部 cache 仍是同一个对象。

### 8.3 JSON 往返为什么在这里可用

可运行：

<!-- runnable -->
~~~python
import json

original = {"cache": {"enabled": True, "block_size": 16}}
independent = json.loads(json.dumps(original))
independent["cache"].pop("enabled")
print(original)
print(independent)
~~~

因为配置本身就是 JSON 可表示的嵌套结构，序列化再解析能生成独立对象。

它不是适用于任意 Python 对象的通用深拷贝：Path、自定义对象可能无法序列化；tuple 可能变成 list；某些键会变化。普通 Python 深拷贝另有 copy.deepcopy，但应理解自己的数据再选方法。

### 8.4 sort_keys=True 为什么重要

源码片段：

~~~python
conditions.add(
    json.dumps(
        {"config": config, "versions": record["manifest"]["versions"]},
        sort_keys=True,
    )
)
~~~

普通字典不能直接放进 set，于是转成字符串；sort_keys=True 让相同键值内容不因插入顺序不同而产生不同文本。

可运行：

<!-- runnable -->
~~~python
import json

a = {"x": 1, "y": 2}
b = {"y": 2, "x": 1}
print(json.dumps(a) == json.dumps(b))
print(json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True))
~~~

输出 False、True。这是当前配置结构下的稳定比较方式，不是“把所有语义上相等的 Python 值都统一成同一个字符串”的万能算法。

### 8.5 嵌套字典推导式：按白名单挑选配置

run_benchmark.py 中有外层 section 和内层 k：

~~~python
selected = {
    section: {k: config[section].get(k) for k in keys}
    for section, keys in allowed.items()
}
~~~

这是对源码结构的简化，allowed 表示各区段允许保存的字段名单。

展开：

~~~python
selected = {}
for section, keys in allowed.items():
    fields = {}
    for key in keys:
        fields[key] = config[section].get(key)
    selected[section] = fields
~~~

可运行：

<!-- runnable -->
~~~python
config = {
    "model_config": {"model": "demo", "max_model_len": 4096, "extra": "not selected"},
    "cache_config": {"block_size": 16},
}
allowed = {"model_config": ("model", "max_model_len"), "cache_config": ("block_size",)}
selected = {
    section: {key: config[section].get(key) for key in keys}
    for section, keys in allowed.items()
}
print(selected)
~~~

这里 get 允许某个指定字段缺失时记为 None；外层 config[section] 则要求区段存在。默认值策略有层次，不能把它理解为“任何缺失都忽略”。

<a id="advanced-09"></a>

## 9. 内部函数、闭包和回调

### 9.1 main 里面为什么还定义 save、metrics、generate

源码片段：

~~~python
manifest = {"status": "preparing"}

def save():
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
~~~

save 在 main 的内部定义，它能访问外层的 manifest_path 和 manifest。这种对外层作用域变量的引用就是这里要理解的闭包行为。

优点：每轮都有自己的路径和状态，小函数不必反复传同样的参数。代价：函数依赖不全写在参数列表里，阅读时要向外找变量来源。

### 9.2 捕获的是绑定，不是定义时的内容快照

可运行：

<!-- runnable -->
~~~python
def experiment():
    manifest = {"status": "preparing"}

    def show():
        print(manifest["status"])

    show()
    manifest["status"] = "completed"
    show()

experiment()
~~~

输出 preparing、completed。show 第二次读到的是同一个字典的最新内容，不会永远保留第一次的 preparing。

### 9.3 为什么这里不需要 nonlocal

manifest["status"] = "completed" 是修改字典内容，没有给名称 manifest 重新绑定对象，所以无需 nonlocal。

若内部函数想直接执行 manifest = {...} 来重新绑定外层变量，则需要明确 nonlocal，或换成通过参数/返回值设计。初学时更推荐后者，不必为了“进阶”刻意堆嵌套作用域。

还要记住：在函数内给某名字赋值，通常会让该名字被视为局部变量，可能导致先读后写的 UnboundLocalError。不能认为“我只在后面赋一次值，前面仍会自动读外层”。

### 9.4 函数作为参数：parse_constant=reject

源码片段，来自 load_json：

~~~python
def reject(value):
    raise ValueError(f"{path}: non-finite JSON value {value}")

return json.loads(
    path.read_text(encoding="utf-8"),
    parse_constant=reject,
)
~~~

不是此处立即调用 reject，而是把函数交给解析器。解析器遇到特定非标准常量时，才调用 reject(value)。

如果写 parse_constant=reject()，就会立刻调用、并且缺少参数。传函数和调用函数是两回事。

可运行：

<!-- runnable -->
~~~python
import json

def reject(value):
    raise ValueError(f"拒绝非有限常量: {value}")

print(json.loads('{"value": 1.5}', parse_constant=reject))
try:
    json.loads('{"value": NaN}', parse_constant=reject)
except ValueError as exc:
    print(exc)
~~~

JSON 本身不把 NaN/Infinity 当作标准数字。该回调针对解析器识别的特定常量，不能替代后续数值有效性检查；项目仍使用 math.isfinite 校验正式数据。

<a id="advanced-10"></a>

## 10. with、异常链、finally 与文件保护

### 10.1 with 是资源生命周期管理，不只是一种缩进

源码片段：

~~~python
with (out / "benchmark.log").open("w", encoding="utf-8") as log:
    subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=args.timeout)
~~~

执行步骤：

1. 打开日志文件。
2. 将文件对象绑定到 log。
3. 执行缩进内的子进程调用。
4. 正常结束或发生异常时，退出上下文并关闭文件。

open 得到文件对象；as log 只是把进入上下文得到的对象命名，不是把日志内容读进字符串。

可以把它大致理解成 try/finally 关闭文件，但上下文管理器能做的事情比 close 更广。测试中的 TemporaryDirectory、patch、assertRaises 也使用 with，各自负责不同的进入/退出行为。

### 10.2 with 不会自动“撤销一切”

- "w" 打开文件时就可能截断旧内容；后面报错不会自动恢复。
- 写到一半报错，文件可能保留部分内容。
- "x" 排他新建防止覆盖，但也不等于原子事务。
- 不同上下文管理器可选择如何处理异常；文件的 with 通常不会吞掉业务异常。

项目通过“结果目录必须不存在”先保护原始证据，再允许在该新目录内使用 "w" 写日志。单独看到 "w" 不能脱离前置条件判断整个流程。

### 10.3 except 中为何还要 raise

源码片段：

~~~python
except Exception as e:
    manifest["status"] = "failed"
    manifest["error"] = str(e)
    raise
finally:
    manifest["finished_utc"] = datetime.now(timezone.utc).isoformat()
    save()
~~~

except 的工作是补充记录，不是将失败变成成功。裸 raise 重新抛出当前异常，让调用方获得非零失败结果。

finally 尽力补写结束时间和 manifest。不应在 finally 里 return 一个“成功值”，否则可能遮蔽原本的异常。finally 自己若再次报错，也可能影响最终看到的异常信息，因此收尾代码同样需要谨慎设计。

### 10.4 raise ... from e：保留原因链

源码片段：

~~~python
except urllib.error.HTTPError as e:
    detail = e.read().decode("utf-8", errors="replace")
    raise RuntimeError(f"HTTP {e.code} from {path}: {detail}") from e
~~~

新 RuntimeError 负责告诉使用者“哪个接口、什么状态码、服务具体说了什么”；from e 把原 HTTPError 标为直接原因。

可运行：

<!-- runnable -->
~~~python
def parse_count(text):
    try:
        return int(text)
    except ValueError as exc:
        raise RuntimeError("请求数必须是整数") from exc

try:
    parse_count("abc")
except RuntimeError as exc:
    print(exc)
    print("底层原因类型:", type(exc.__cause__).__name__)
~~~

输出可读说明，以及 ValueError。平时完整 traceback 中会显示异常链，方便追溯。

### 10.5 HTTPError 为什么能 read()

它不仅是异常对象，也持有服务的错误响应。状态码 400 只给方向；正文可能明确指出上下文超限、模型名不匹配或消息格式问题。

项目当时的预热输入约 4033 tokens，加输出 64，超过 4096，所以错误正文对定位至关重要。不要在 except 里只写 print("请求失败")，这样会丢掉真正需要的信息。

### 10.6 try 应该包多大范围

当前 runner 的 try 覆盖服务准备到测量验收；它要为这一轮留下统一失败记录。较小的工具函数可以只捕获自己能补充解释的异常。

不是所有 except Exception 都错误，关键看是否保留原因、是否重新报告失败、是否真的有恢复措施。学习时先别写一个包住整个程序又忽略错误的大 except。

<a id="advanced-11"></a>

## 11. argparse、Path 与 subprocess 的组合

### 11.1 命令行参数如何变成可执行命令

以 --concurrency 32 为例：

~~~text
终端文本 "--concurrency" "32"
→ argparse 的 type=int
→ args.concurrency 是整数 32
→ command() 中 str(args.concurrency)
→ 子进程参数列表中的字符串 "32"
→ 官方压测器解析为自己的 max_concurrency
~~~

为什么先转整数又转字符串？Python 逻辑需要数值校验，操作系统传递程序参数需要文本表示。这是不同边界的要求，不是无用的重复转换。

### 11.2 type=Path 与 action="store_true"

源码片段：

~~~python
parser.add_argument("--dataset", type=Path, required=True)
parser.add_argument("--dry-run", action="store_true")
~~~

type=Path 让 args.dataset 已经是 Path，可调用 resolve/read_text 等方法；它**不会验证文件一定存在**，真正读取时仍可能 FileNotFoundError。

store_true 表示开关出现时为 True，未出现时为 False；不是接受任意 "true"/"false" 字符串。

choices 用来限制允许值，default 指没传时的值，required 表示必须提供。不同参数组合的意义由脚本定义，不能根据名字猜。

### 11.3 Path(__file__).resolve().parents[1]

源码片段：

~~~python
ROOT = Path(__file__).resolve().parents[1]
~~~

假设文件位于 /home/administrator/vllm-lab-1/scripts/audit_load.py：

1. __file__：当前模块文件位置。
2. Path(...)：包装成路径对象。
3. resolve()：得到解析后的绝对路径。
4. parents[0]：scripts。
5. parents[1]：vllm-lab-1。

因此 ROOT 从脚本位置找项目根目录，不依赖你从哪个目录启动。

对比 Path(".")：取当前工作目录，和脚本目录不是同一个概念。

### 11.4 /、with_name、parent、relative_to

| 写法 | 用途 |
|---|---|
| ROOT / "results" | 拼接子路径 |
| path.parent | 取直接父目录 |
| Path(sys.executable).with_name("vllm") | 将 Python 可执行文件的末尾名字替换为 vllm |
| path.relative_to(ROOT) | 表示成项目内相对路径，前提是能相对于该根路径表达 |
| path.rglob("*.md") | 递归寻找匹配路径 |
| path.is_file() | 是否为文件 |
| path.is_relative_to(ROOT / "runs") | 是否在该路径关系下，供筛选时使用 |

/ 在 Path 对象上被重载为路径拼接；你不需要先学会实现运算符重载，但要知道它在这里不是数字除法。

源码通过当前解释器的同级目录寻找 vllm，体现“同一个虚拟环境”的假设；所以系统 Python 的 dry-run 可能显示 /usr/bin/vllm，预览能打印不代表那里真的安装了 vllm。

### 11.5 为什么 command() 返回列表，而不是大字符串

源码片段：

~~~python
cmd = [
    str(Path(sys.executable).with_name("vllm")),
    "bench",
    "serve",
    "--dataset-path",
    str(dataset),
    "--max-concurrency",
    str(args.concurrency),
]
~~~

subprocess 默认 shell=False，列表中的每一项就是一个参数。路径中有空格也作为同一项传递，不必自己在元素里面再加一对 Shell 引号。

可运行观察：

<!-- runnable -->
~~~python
import subprocess
import sys

cmd = [
    sys.executable,
    "-c",
    "import sys; print(sys.argv[1:])",
    "a path with spaces",
    "--count",
    "32",
]
completed = subprocess.run(cmd, capture_output=True, text=True, check=True)
print(completed.stdout.strip())
~~~

输出 ['a path with spaces', '--count', '32']，带空格内容没有被拆开。

### 11.6 Python 子进程和 Shell 重定向分别由谁解释

~~~text
终端：program 2>&1 | tee log.txt
      符号由 Bash 解释

Python：subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT)
        输出目的地由 subprocess 参数设置
~~~

默认 shell=False 时，把 ">" 放到 cmd 列表里只会作为普通参数传给程序。不要为让管道符“生效”随意改成 shell=True，尤其不要把不受控文字拼成 Shell 命令。

### 11.7 check、timeout、日志分别解决什么

- check=True：返回码非零时抛 CalledProcessError。
- timeout=...：超时抛 TimeoutExpired，提供时间边界。
- stdout=log：保存普通输出。
- stderr=STDOUT：把错误合并进去。
- with log：负责关闭文件。

返回码为 0 仍不能证明实验有效。因此 runner 后面还读取 result.json 检查完成数、失败数和实际输出长度。这些是不同层的验收。

### 11.8 dry-run 为什么适合读代码

runner 在 dry-run 分支中直接打印 cmd 然后 return，发生在创建目录、服务请求和正式执行之前。你可以用它观察参数翻译：

~~~bash
cd /home/administrator/vllm-lab-1
python3 scripts/run_benchmark.py \
  --model /mnt/d/models/Qwen2.5-1.5B-Instruct \
  --dataset data/baseline.jsonl \
  --output-dir runs/advanced-preview \
  --apc off \
  --cache-state cold \
  --concurrency 32 \
  --dry-run
~~~

这是命令构造练习，不是正式 W6 复现协议。打印出的 --max-concurrency 应为 32。没有指定 request-rate 时，沿用 runner 默认 inf。

<a id="advanced-12"></a>

## 12. 正则、浮点、时区与绘图中的特殊写法

### 12.1 正则按部件读，不需要一口气背下来

counter() 的模式：

~~~python
pattern = re.compile(r"^" + re.escape(name) + r"(?:\{[^}]*\})?\s+([^\s]+)")
~~~

假设 name 为 vllm:prefix_cache_hits_total，它要匹配这样的指标行：

~~~text
vllm:prefix_cache_hits_total{engine="0"} 201616
~~~

| 部分 | 含义 |
|---|---|
| r"..." | 原始字符串，减少 Python 字符串层对反斜杠的处理；正则层仍解释它 |
| ^ | 从行首开始 |
| re.escape(name) | 把指标名按普通字符匹配，避免其中符号意外成为正则 |
| \{ 与 \} | 匹配字面的大括号 |
| [^}]* | 任意多个不是右大括号的字符 |
| (?: ... ) | 分组但不编号捕获 |
| ? | 前面的标签分组可出现 0 或 1 次 |
| \s+ | 一个或多个空白 |
| ([^\s]+) | 捕获连续非空白文本，成为 group(1) |

这个解析器针对本项目需要的指标文本，不是完整 Prometheus 语法解析器。返回多个标签系列时会求和，使用时仍需明确指标范围和实例。

可运行：

<!-- runnable -->
~~~python
import re

name = "vllm:prefix_cache_hits_total"
pattern = re.compile(r"^" + re.escape(name) + r"(?:\{[^}]*\})?\s+([^\s]+)")
lines = [
    'vllm:prefix_cache_hits_total{engine="0"} 4',
    'vllm:external_prefix_cache_hits_total{engine="0"} 99',
    '# a comment',
]
values = [float(m.group(1)) for line in lines if (m := pattern.match(line))]
print(values)
print(sum(values))
~~~

输出 [4.0] 和 4.0。external 指标不会被混入。group(1) 指第一个捕获组，不是第一条请求或第一行。

### 12.2 isfinite 与 isclose

源码中两者分工不同：

- isfinite：是否既非 NaN 又非正负无穷。
- isclose：两个有限计算结果是否在容差内接近。

可运行：

<!-- runnable -->
~~~python
import math

print(0.1 + 0.2 == 0.3)
print(math.isclose(0.1 + 0.2, 0.3))
print(math.isfinite(float("nan")))
~~~

输出 False、True、False。

项目使用 rel_tol=1e-6 等容差核查复算值，避免浮点舍入导致无意义失败。abs_tol 在接近零时尤其重要。不能通过随意调大容差掩盖单位乘错 1000 这样的逻辑错误。

### 12.3 分位数插值为什么有 floor/ceil

源码 percentile(values, q) 中：

~~~text
position = (n - 1) × q / 100
low = floor(position)
high = ceil(position)
result = values[low] + (values[high] - values[low]) × (position - low)
~~~

例子 [1,2,3,4]，q=95：position=2.85，位于索引 2 的 3 与索引 3 的 4 之间，得到 3.85。

如果 position 恰为整数，则 low=high，差为 0，自然返回该元素。

**函数名相同不保证参数约定相同。** 正式 audit_prefix_cache.percentile 接收 95；教学 read_benchmark.percentile 接收 0.95。调用前读签名、注释和公式，不能直接替换。

### 12.4 给时间贴时区，与转换时区不同

源码片段：

~~~python
stamp = datetime.strptime(row["timestamp"], "%Y/%m/%d %H:%M:%S.%f").replace(tzinfo=LOCAL_TZ)
~~~

strptime 根据格式解析文字，得到无时区时间。replace(tzinfo=...) 根据“这个 CSV 原本记录的是 UTC+8 本地时间”的约定贴上时区，钟表上的小时不会改变。

astimezone(...) 则把同一时刻转换成另一时区表示。

可运行：

<!-- runnable -->
~~~python
from datetime import datetime, timedelta, timezone

local = datetime.strptime("2026/10/28 13:00:00.000", "%Y/%m/%d %H:%M:%S.%f")
aware = local.replace(tzinfo=timezone(timedelta(hours=8)))
print(aware.isoformat())
print(aware.astimezone(timezone.utc).isoformat())
~~~

前者 13:00+08:00，后者 05:00+00:00。两者表示同一时刻。

如果采样机实际用其他时区，直接贴 UTC+8 就会错位。源码注释是在说明本项目假设，不是自动识别时区。

### 12.5 Matplotlib 里的 axes[row, 0] 不是嵌套列表通用语法

plt.subplots(2, 2) 返回 fig 和一个二维子图数组。axes[row, 0] 是该数组支持的二维索引；普通 Python 嵌套列表一般写 axes[row][0]。

plot_results.py 中：

- float(...)：把 CSV 文本转成数值；
- yerr：误差条；
- bar_label：在柱上显示数值；
- tight_layout：安排布局；
- savefig：写图像；
- close(fig)：释放图对象资源。

吞吐柱使用轮均值与轮间 SD，P95 柱使用合并请求统计。读懂绘图语法后，还要核对数据口径与单位，不能只看柱子高低。

### 12.6 测试里的 class、self、assertRaises：只需先掌握这层

测试写成 class AnalysisTests(unittest.TestCase)，意思是把相关测试方法放进一个类，并继承 unittest 提供的测试工具。

- self：正在运行的测试实例。
- test_ 开头的方法：被测试发现机制收集。
- self.assertEqual(a, b)：检查相等。
- self.assertAlmostEqual(a, b)：检查近似相等。
- with self.assertRaises(ValueError)：这一段**应该抛出**该异常，没有抛出反而失败。

这里不需要先学习复杂面向对象设计，只需理解测试框架如何组织函数和断言。

### 12.7 临时目录、回调与故障注入

测试先复制一轮到 TemporaryDirectory，再传入 callback 修改副本，最后确认验收器拒绝。这是“故意制造错误来检查保护逻辑”，不是破坏原始证据。

callback(target) 与前面的 json.loads 回调思想一样：把“具体怎么改”交给调用者，通用流程只负责复制和验收。

with TemporaryDirectory 结束会清理临时目录。它是资源管理器，所以和 with open 使用同样语法，但退出时做的事不同。

### 12.8 patch、return_value、side_effect

源码片段：

~~~python
with patch("run_benchmark.urllib.request.build_opener") as opener:
    opener.return_value.open.side_effect = error
~~~

逐层解释：

1. patch 暂时替换被测代码实际查找的名称。
2. opener 是 build_opener 的替身。
3. opener.return_value 是调用 build_opener() 后得到的替身对象。
4. 该对象的 open.side_effect 指定调用 open 时抛出 error。
5. 退出 with 后恢复原绑定。

因此测试可以模拟 HTTP 400，而不必启动真实服务或访问网络。

return_value 指正常返回什么；side_effect 可指定抛异常、调用函数或按次返回不同值。当前只需掌握模拟返回和模拟异常两种用法。

可运行缩小版：

<!-- runnable -->
~~~python
from unittest.mock import Mock

client = Mock()
client.open.return_value = "OK"
print(client.open())
client.open.side_effect = RuntimeError("模拟服务失败")
try:
    client.open()
except RuntimeError as exc:
    print(exc)
~~~

测试中的简易 Tokenizer 类也只是替身：实现 apply_chat_template 所需接口，返回已知 ID，不加载 GPU 模型。*args、**kwargs 接收测试中不关心的位置/关键字参数，不意味着那些参数真的被使用。

<a id="advanced-13"></a>

## 13. 沿真实脚本走完一轮实验与验收

### 13.1 先读 runner，关注“状态何时改变”

[run_benchmark.py](../scripts/run_benchmark.py) 可分为七段：

| 段落 | 关键操作 | 值得停下来理解的写法 |
|---|---|---|
| 参数和输入 | parse_args、JSONL 解析 | type=Path、过滤推导式 |
| 目录和 manifest | 复制数据、计算指纹 | Path /、mkdir、字典组装 |
| 内部工具函数 | save/metrics/generate | 闭包、with、HTTP 字节转换 |
| 服务核验 | health、server_info、APC | bool 比较、嵌套字典白名单 |
| 预热与缓存 | token 预算、reset、hot | while //=、条件表达式、返回值检查 |
| 正式测量 | 前后指标、子进程 | 参数列表、输出重定向、check/timeout |
| 收尾验收 | 长度检查、completed/failed | 推导式比较、except/raise/finally |

纸上写出 manifest 状态：

~~~text
preparing → running → completed
      \         \
       \         → failed
        → failed
~~~

状态只是证据的一部分，审计仍会核对真实文件与结果。不能手动将 failed 改成 completed 就称为成功。

### 13.2 预热函数为什么包含循环和提前 return

warmup_prompt 从较大重复次数开始：

1. 拼出候选文本；
2. 应用聊天模板并 token 化；
3. 归一化返回结构；
4. 若输入长度在预算内，return 当前 prompt；
5. 否则 repeats //= 2，继续；
6. 连最小候选都不满足，raise。

return 立即结束函数，不会再执行后面循环。while 保证可以多次尝试，// 减少整数重复次数。

不能用字符数取代 len(ids)，因为前者与实际 tokenizer 的长度不是同一个统计对象。

### 13.3 validate 与 require 的职责不同

在 audit_prefix_cache.py：

- validate(d)：检查形状与算术，返回问题列表，可一次提供多条反馈。
- require(condition, message)：条件不满足立即抛 ValueError。

因此 require(not (issues := validate(d)), ...) 是把“收集问题”接到“失败即停止”的批次流程上。

如果直接调用 validate(d) 却不使用返回值，检查虽然运行了，失败不会自动阻止后续步骤。这是读源码时容易忽略的函数契约。

### 13.4 从单轮校验到批次校验

read_run/read_load_run 处理一轮，返回包含路径、配置、结果、哈希的 record。

inspect_batch/inspect_load_batch 处理整批：

1. 检查预期目录集合是否完整；
2. 对每一轮执行单轮验收；
3. 检查相同条件输入是否一致；
4. 检查配置与版本是否漂移；
5. 并发/基线流程还检查执行时间是否重叠。

单轮成功不代表整批可比较。每一轮分别没有错误，但模型或输入变了，也可能使对比失效。

### 13.5 汇总前先说明要“合并什么”

在 summarize_load 中：

~~~python
ttfts = [1000 * x for d in ds for x in d["ttfts"]]
arrivals = [
    1000 * (q + latency)
    for d in ds
    for q, latency in zip(d["queue_times"], d["latencies"])
]
~~~

- ttfts：先换单位，再合并全部请求。
- arrivals：先配对同一条请求的两段时间，再合并。

吞吐则是总 token 数/总时长，不是合并逐请求吞吐。

该项目同一组的每轮请求数相同，所以某些逐轮均值再求平均与逐请求平均一致；换成不等样本量的轮次时，不能默认二者相同，应重新明确加权方式。

### 13.6 写 CSV 和 Markdown 是展示层

write_csv 中 fieldnames=list(rows[0]) 利用第一条字典的键顺序作为表头。要求 rows 非空，且各行字段符合预期；不是万能的异构数据表处理器。

Markdown 用 lines 列表逐行组装，再 "\n".join(lines)。f-string 中 :.2f 仅控制展示精度，不改变原始 JSON 数值。

报告重算允许覆盖派生表格；原始数据不应因此改变。

### 13.7 读 check_repository 时不要高估检查范围

它检查证据清单覆盖、文件哈希、规范输入副本与本地链接文件是否存在。

它不证明：

- 模型 revision 已完整固定；
- 当前实验足够长；
- 因果解释正确；
- 远端 URL 一定可访问；
- Markdown 标题锚点一定正确。

懂得“自动检查具体覆盖了什么”，比只会运行命令再看 PASS 更重要。

<a id="advanced-14"></a>

## 14. 带答案的练习与检查方法

下面先动手，再展开答案。练习只用小型内存对象或读归档，不需要 GPU。不要修改 results/ 原始证据。

### 练习 1：展开双层推导式

把下面一行改成普通循环，并给出结果：

~~~python
runs = [[1, 2], [3]]
values = [x * 10 for run in runs for x in run if x >= 2]
~~~

<details>
<summary>答案与易错点</summary>

~~~python
values = []
for run in runs:
    for x in run:
        if x >= 2:
            values.append(x * 10)
~~~

结果 [20, 30]。if 过滤的是内层元素，输出变换是乘 10。若误写为每轮只保留最后一个元素，会丢掉请求。

</details>

### 练习 2：解释生成器的剩余内容

~~~python
g = (x for x in [10, 20, 30])
first = next(g)
total = sum(g)
remaining = list(g)
~~~

<details>
<summary>答案</summary>

first=10，total=50，remaining=[]。sum 消费了后两项，生成器不能自动重置。需要重复遍历时保留列表或重新创建生成器。

</details>

### 练习 3：找到公共前缀并解释默认值

a=[1,2,3]、b=[1,2,3,4]，common_prefix_len 为什么返回 3，而不抛 StopIteration？

<details>
<summary>答案</summary>

zip 只产生前三对，它们都相等；过滤生成器没有产出索引。next 使用默认值 min(len(a), len(b))=3。没有默认值才会在耗尽时抛 StopIteration。

</details>

### 练习 4：把海象运算符拆开

~~~python
require(not (errors := validate(d)), f"错误：{errors}")
~~~

<details>
<summary>答案</summary>

~~~python
errors = validate(d)
condition = not errors
message = f"错误：{errors}"
require(condition, message)
~~~

消息在调用前也会构造；validate 若先抛异常，后续表达式不会继续执行。

</details>

### 练习 5：哪一种回退会得到 64

~~~python
record = {"max_tokens": None, "output_tokens": 64}
a = record.get("max_tokens", record.get("output_tokens"))
b = record.get("max_tokens") or record.get("output_tokens")
~~~

<details>
<summary>答案与用途</summary>

a 为 None，b 为 64。get 的默认值只在键缺失时采用；or 按真值选择。

prepare_dataset.py 使用第一种语义，然后拒绝非法 None。不要因为第二种“更方便”就改成让非法配置悄悄通过，是否允许回退必须由协议决定。

</details>

### 练习 6：浅拷贝会不会修改原记录

给定 original={"cache":{"enabled":True}}，执行 copied=original.copy() 后，再 copied["cache"].pop("enabled")，original 会怎样？

<details>
<summary>答案</summary>

原对象内部也会变成空 cache 字典，因为共享同一个内部对象。改用适合当前结构的独立副本，再修改比较用字段。

</details>

### 练习 7：区分排序返回值和排序键

解释 sorted(records, key=lambda r: r["manifest"]["started_utc"]) 的返回值；它会不会把每条 record 换成字符串？

<details>
<summary>答案</summary>

返回按时间键排序的新列表，元素仍是原记录对象。key 的返回值只用于比较顺序；不会把记录替换成时间字符串。新列表与原列表中的记录对象仍共享，修改记录内容会影响相同对象。

</details>

### 练习 8：为什么集合大小为 1 还不够

两轮输入长度都是 [160,160]，是否证明输入文本完全相同？

<details>
<summary>答案</summary>

不证明。不同文本可以得到相同长度。长度序列检查与数据文件哈希检查互补；真正比较 token 内容还需要 token 序列证据。集合只验证你放进去的对象，没有额外推理能力。

</details>

### 练习 9：异常后会留下什么

runner 的子进程非零退出，check=True 时怎样影响 manifest 和 finally？

<details>
<summary>答案</summary>

subprocess 抛异常，正常路径不再继续验收为 completed；外层 except 记录 failed 和错误信息并重新抛出；finally 尽力记录结束时间并保存。已有日志可能包含部分输出，不应删掉失败目录来掩盖尝试。

</details>

### 练习 10：写一个不丢配对关系的统计

输入：

~~~python
queues = [0.0, 1.0]
latencies = [0.5, 0.6]
~~~

写出每条请求到达至完成的毫秒列表，并解释为什么先检查长度。

<details>
<summary>答案</summary>

~~~python
if len(queues) != len(latencies):
    raise ValueError("数组长度不同")
arrival_ms = [(q + latency) * 1000 for q, latency in zip(queues, latencies)]
~~~

结果约 [500.0, 1600.0]。普通 zip 会按最短数组停止；长度检查避免静默遗漏。还需确保数组顺序对应同一请求，长度相同本身不够。

</details>

### 练习 11：解释测试为何不用真实服务器

为什么通过 patch(..., return_value={"success": False}) 就能测试 reset_cache？

<details>
<summary>答案</summary>

reset_cache 依赖 request_json 的返回结构来判断是否成功。替换其依赖后，可以稳定制造失败返回并检查它是否抛异常，而不依赖网络/GPU。这验证的是调用与判断逻辑，不验证服务器真的完成了缓存清空。

</details>

### 练习 12：对真实数据完成一次源码定位

在项目根目录执行：

~~~bash
python3 docs/examples/read_benchmark.py results/baseline/serial_run1/result.json
~~~

找到 mean_tpot_ms 的来源，依次回答：

1. 哪个函数计算？
2. 哪些数组必须等长？
3. 为什么分母减 1？
4. 哪里乘 1000？
5. 输出路径不传时会不会新建结果文件？

<details>
<summary>参考答案</summary>

summarize() 计算；latencies、ttfts、output_lens、queue_times 与 completed 对齐。首个输出由 TTFT 覆盖，所以后续输出有 count−1 个间隔。每条 TPOT 计算时乘 1000，从秒转毫秒。不传 --output 时只显示 JSON，不写新结果文件。

注意这个教学工具只检查其支持的单轮算术条件，不等于完整协议验收。

</details>

### 建议如何检查自己改写的代码

对小例子同时运行原写法和展开写法，然后 assert 两者相等；对浮点用 math.isclose。至少考虑空输入、单元素、最后一项才匹配、始终不匹配这几种边界。

不要因为一个例子相等就宣称任意输入完全等价。尤其注意生成器是否被多次消费、参数表达式是否带副作用、排序和复制是否改变对象。

<a id="advanced-15"></a>

## 15. 阅读路线、命令解释与掌握清单

### 15.1 按函数读，不按整个文件从头硬啃

建议分五次，每次只要求能解释几个函数：

| 次数 | 源码 | 必须掌握的语法 |
|---|---|---|
| 第 1 次 | prepare_dataset.convert_dataset；build_workload.common_prefix_len | 推导式、get 默认值、生成器、next、解包 |
| 第 2 次 | run_benchmark.command/request_json/warmup_prompt | 参数列表、异常链、while、条件表达式 |
| 第 3 次 | run_benchmark.main 内部函数与主流程 | 闭包、with、argparse、subprocess、finally |
| 第 4 次 | audit_prefix_cache.validate/counter/inspect_batch | 海象、短路、正则、集合、JSON 副本 |
| 第 5 次 | audit_load.summarize_load/read_gpu；相关测试 | 展平、排序键、时区、mock、断言 |

每读一个函数，在旁边写四句话：输入是什么形状、返回什么、修改了谁、失败时怎样结束。

### 15.2 代码里的命令行构造，应该能解释到这一层

| 写法 | 你应能解释 |
|---|---|
| --output-dir | argparse 变成 args.output_dir |
| type=Path | 得到路径对象，不保证文件存在 |
| str(args.concurrency) | 把 Python 数值变成进程参数文字 |
| --custom-output-len -1 | 本版本采用数据集输出长度，由 runner 统一传入 |
| --num-warmups 0 | 关闭官方压测器预热，和 runner 自己的 3 次预热分层 |
| --ready-check-timeout-sec 0 | 避免官方 readiness 请求改变受控缓存状态 |
| --skip-chat-template | 避免客户端再次套模板，由服务端负责一次 |
| --dry-run | 只构造显示命令，不做 GPU 压测 |

服务和压测的参数不是同一层。--apc on 在 runner 中用于核验实际服务状态；serve.sh on 才决定服务启动使用哪个缓存开关。

### 15.3 Shell 里只补项目真正用到的进阶写法

| 源码形式 | 含义 |
|---|---|
| mode=... | Bash 赋值，等号两边不留空格 |
| "$mode" | 展开变量，并保持为一个参数 |
| 第一个位置参数 $1、第二个 $2 | 接收 serve.sh 后按顺序给出的参数 |
| 带 :? 的参数展开 | 参数缺失/为空时提示并退出 |
| $(date -u ...) | 命令替换，将时间输出嵌入日志名 |
| case ... in ... esac | 根据缓存模式选择分支 |
| [[ ! -d "$model_path" ]] | 判断模型目录不存在 |
| VLLM_SERVER_DEV_MODE=1 command | 为这次命令设置环境变量 |
| 2>&1 \| tee "$log_file" | 合并输出，经管道同时显示并保存 |
| set -euo pipefail | 让若干未处理失败、未定义变量、管道失败尽早暴露 |

set -e 不是“任何位置失败都一定停止”的万能规则；条件语句等有例外。项目仍显式检查参数与目录，不能只依赖这一个开关。

### 15.4 不需要 GPU 的验证命令

在 WSL、项目根目录执行：

~~~bash
cd /home/administrator/vllm-lab-1
python3 -m unittest discover -s tests -v
python3 scripts/analyze_project.py --output-dir runs/advanced-review-report
python3 scripts/check_repository.py
~~~

三条命令分别回答：

1. 已有 25 项回归测试是否通过？
2. 归档 35 轮、7808 条请求能否按协议复算？
3. 229 个原始证据文件及相关本地链接是否符合仓库约定？

第二条会把派生报告写到 runs/ 下，原始 results/ 不变。测试与复算不代表重新运行了 GPU 推理。

### 15.5 注释应该帮助你回答什么

本次注释主要放在这些位置：

- 表达式复杂：提示执行顺序和形状。
- 协议关键：解释为什么先预热再清缓存。
- 统计易错：说明单位、配对、合并与轮间口径。
- 有副作用：解释复制、写文件、子进程和状态改变。
- 有前提：说明时区、版本、固定请求数和返回结构。
- 测试替身：说明为何不需要真实网络或 GPU。

不是每条赋值都需要翻译成中文。读完注释后，你应该能解释设计意图，并找到对应验证，而不是只记住“这一行做赋值”。

### 15.6 达标清单

- [ ] 能把双层列表/字典/集合推导式改写为普通循环。
- [ ] 能预测生成器被 next/sum 消费后的剩余内容。
- [ ] 能解释 next 的默认值与“默认值表达式先求值”。
- [ ] 能区分 zip 配对与双层 for 组合。
- [ ] 能解释 := 保存什么，以及过滤条件何时执行。
- [ ] 能区分 or 回退与 dict.get 默认值。
- [ ] 能解释 key=lambda 的输入输出，不把排序键当成新元素。
- [ ] 知道何时只是多起一个名字、何时浅拷贝、何时独立嵌套副本。
- [ ] 能解释内部 save 为什么读到最新 manifest。
- [ ] 能说明 with、except、raise from、finally 各负责什么。
- [ ] 能跟踪终端参数到 argparse，再到子进程参数列表。
- [ ] 能读懂指标正则各部分，不把 external 指标误计入。
- [ ] 能区分贴时区与转换时区，浮点近似与严格相等。
- [ ] 能解释 patch 如何模拟请求失败，及其证明范围。
- [ ] 能独立说清一次实验从输入到验收的状态变化。

最终目标不是写得越来越短，而是面对项目任一关键表达式，都能说明：**处理的是哪一层数据、按什么顺序执行、是否改变原对象、失败会如何暴露。**
