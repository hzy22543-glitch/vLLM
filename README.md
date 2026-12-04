# vLLM 单卡推理性能评测与调度分析

在一张 RTX 4080 Laptop GPU 上运行 Qwen2.5-1.5B-Instruct，研究三个问题：提高并发后谁等得更久？前缀缓存能省掉多少计算？长短请求混合时，怎样选择每步 token 预算？

[性能评测](reports/project-report.md) · [请求链路](experiments/w12/README.md) · [调度分析](experiments/w13/README.md) · [离线复核](#离线复核) · [自动检查](https://github.com/hzy22543-glitch/vLLM/actions/workflows/check.yml)

## 同样设为 8 请求/秒，首响应为何相差 2 秒？

固定每步预算为 1,024 tokens。在第二轮，短请求首 token 延迟（TTFT）的 P95 为 **324 ms**。第一轮和第三轮分别升至 **2,397 ms** 和 **1,648 ms**，但三轮的平均输出间隔（TPOT）P95 都在 13 ms 左右。延迟差异主要出现在首次响应之前。

![两档预算各三轮。预算 1024 的第一轮和第三轮在途峰值最高，短请求首响应最慢，全组达标吞吐最低。](experiments/w13/mixed-load.png)

按客户端时间戳重算，较慢两轮的实际启动速率都约为 9.05 请求/秒，在途峰值达到 34 和 31。两档预算的第二轮在途峰值都为 14，短请求 TTFT P95 只差约 3 ms。请求到达节奏影响了这组对照，定位排队和计算各占多少还需要服务端分段计时。

**如何选预算？** 每轮 160 条短输入和 40 条长输入，统一输出 64 tokens。用满足 TTFT ≤ 500 ms 且 TPOT ≤ 50 ms 的成功请求数除以测量时长，得到达标吞吐（Goodput）。预算 512 和 1,024 的三轮中位数分别为 **7.81 和 5.72 请求/秒**。据此选取 512 作为这组负载的后续测试基线。[六轮原始结果与分析](experiments/w13/README.md#尾延迟排查) · [在途峰值计算](experiments/w13/scripts/verify.py)

## 实验与证据

| 实验 | 观察结果 | 复核入口 |
|---|---|---|
| [单并发基线](reports/baseline.md) | 从每秒 1 条改为连续供给，吞吐从 69.69 升至 110.34 tokens/s。整批节省约 68 秒，其中约 65 秒来自请求之间的空档。 | [6 轮记录](reports/baseline-runs.csv) |
| [有限批次并发](reports/concurrency.md) | 并发上限从 32 提至 128，吞吐从 2,304 升至 4,326 tokens/s，发送至完成的 P95 从 1.03 增至 2.57 秒。 | [9 轮记录](reports/concurrency-runs.csv) · [图表](reports/figures/load-overview.png) |
| [自动前缀缓存](reports/prefix-cache.md) | 共享长前缀时，平均 TTFT 从 106.08 降至 19.53 ms，下降 **81.6%**。独立输入只变化约 0.03 ms。 | [20 轮记录](reports/prefix-cache-runs.csv) · [图表](reports/figures/prefix-cache-ttft.png) |
| [请求追踪与取消](experiments/w12/README.md) | 39 个输入 token 经 1 轮 prefill 和 31 轮 decode 生成 32 个 token。取消样本进入 `FINISHED_ABORTED`，随后新请求正常生成 8 个 token。 | [客户端事件](experiments/w12/artifacts/raw/user_run/one.json) · [调度日志](experiments/w12/artifacts/raw/user_run/server-trace.log) |
| [混合负载与调度预算](experiments/w13/README.md#调度预算选择) | 在目标 8 请求/秒下对比两档预算，同时观察短请求尾延迟和全组 Goodput。 | [固定输入](experiments/w13/data/core/mixed.jsonl) · [指标计算](experiments/w13/scripts/w13_lab.py) |

**统计范围**　基线、并发和缓存（W6–W8）共 [35 轮、7,808 条正式请求](results/README.md)。请求追踪（W12）单独保存 8 份功能样本。混合负载（W13）另有 6 轮、1,200 条请求。并发实验每轮持续约 7–15 秒，P95 合并同档逐请求数据计算。混合负载按轮计算 P95，再比较各轮表现。[测量方法](docs/methodology.md)

## 从客户端追到调度器

从 [API、EngineCore 和 Scheduler 的源码入口](experiments/w12/README.md#源码定位) 跟踪请求，通过 [客户端探针](experiments/w12/labs/probe.py) 和 [TraceScheduler](experiments/w12/labs/trace_scheduler.py) 记录事件，用响应 ID 关联引擎内部 ID。

```text
chatcmpl-w12-one  →  chatcmpl-w12-one-8a1ffb96
                     ├─ prefill   39 个输入位置  →  第 1 个输出
                     ├─ decode    每轮 1 个位置  →  第 2 至 32 个输出
                     └─ finish    computed=70    →  序列长度 71
```

最后一个输出采样后就达到了长度上限，无需再次送入模型。由此可以解释日志中的两个计数：已计算位置为 39 + 31，序列长度为 39 + 32。[逐行复盘](experiments/w12/README.md#按-id-复盘一次生成) · [取消与恢复](experiments/w12/README.md#取消与后续请求)

## 离线复核

在仓库根目录用 Python 3.12 运行以下命令。只用标准库，无需 GPU 或模型权重。

```bash
python3 -B -m unittest discover -s tests
python3 -B scripts/analyze_project.py --output-dir runs/review
python3 -B scripts/check_repository.py
```

第二条命令将 W6–W8 的复算表写入 `runs/review/`。第三条核对归档指纹、文档路径、W12 请求生命周期和 W13 六轮结果。输出包含 `35 runs, 7808 requests, 0 failures`、`FINISHED_ABORTED` 和两档 Goodput 中位数。

<details>
<summary>运行 W12 的 22 项测试，或重新绘制三张图</summary>

在 Linux 或 WSL 的仓库根目录执行。绘图需要 [Matplotlib](requirements-analysis.txt)。

```bash
PYTHONPATH=experiments/w12/labs:experiments/w12/scripts python3 -B -m unittest discover -s experiments/w12/tests
python3 -m pip install -r requirements-analysis.txt
python3 scripts/plot_results.py
python3 experiments/w13/scripts/plot.py
```

</details>

## 复现实验

实测环境为 WSL Ubuntu、RTX 4080 Laptop GPU（12 GB）、FP16、vLLM 0.31.0、PyTorch 2.13.0+cu132。模型和 tokenizer 的具体 revision 未记录。复跑需要本地模型和兼容的 [GPU 运行环境](requirements-runtime.txt)。

| 目标 | 运行说明 | 入口 |
|---|---|---|
| 用官方压测器复跑性能对照 | [基线与并发](docs/baseline-concurrency.md) · [前缀缓存](docs/reproduction.md) | [压测脚本](scripts/run_benchmark.py) |
| 查看逐步调度和流式取消 | [W12 双终端操作](experiments/w12/README.md#复核与复跑) | [功能回归](experiments/w12/scripts/run_regression.py) |
| 比较 512 与 1,024 两档预算 | [W13 双终端操作](experiments/w13/README.md#复核与复跑) | [服务启动](experiments/w13/scripts/serve_budget.sh) · [混合压测](experiments/w13/scripts/bench_case.sh) |

基于 [vLLM](https://github.com/vllm-project/vllm) 的服务与官方压测器，项目工作包括构造负载、记录调度事件、复算指标和分析结果。实验数据来自本机运行，脚本编写与修订有 AI 辅助。

<details>
<summary>W6–W8 学习资料与仓库维护</summary>

[学习手册](docs/study-guide.md) · [十分钟速查](docs/study-cheatsheet.md) · [Python 源码精读](docs/programming-cli-guide.md) · [命令行基础](docs/programming-cli-basics.md) · [提交说明](docs/publishing.md)

</details>
