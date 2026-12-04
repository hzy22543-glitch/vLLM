# vLLM Inference Performance Lab

在 RTX 4080 Laptop GPU 上部署 Qwen2.5-1.5B-Instruct，评估并发与前缀缓存，跟踪单次请求，再用长短混合负载分析调度预算与尾延迟。

## 实验导航

| 问题 | 主要结果 | 代码与数据 |
|---|---|---|
| 并发和缓存如何影响延迟？ | 共享前缀平均 TTFT 从 106.08 降至 19.53 ms，独立输入基本持平 | [基线、并发与缓存 · W6–W8](reports/project-report.md) |
| 39 个输入 token 如何生成 32 个输出？ | 一轮 prefill 采样首 token，随后 31 轮 decode。取消请求后，下一条请求正常输出 8 个 token | [请求链路与取消 · W12](experiments/w12/README.md) |
| 同样配置 8 请求/秒，短请求为什么等得更久？ | 预算 1024 下，客户端在途峰值为 14 和 31–34 时，短请求 TTFT P95 分别约为 324 ms 和 1.65–2.40 s，TPOT P95 均约 13 ms | [逐轮数据 · W13](experiments/w13/README.md#尾延迟排查) |
| 交互式混合负载选哪个预算？ | 512 和 1024 的 Goodput 三轮中位数分别为 7.81 和 5.72 请求/秒，选择 512 作为该负载的测试基线 | [达标条件与预算选择 · W13](experiments/w13/README.md#调度预算选择) |

## 基线、并发与缓存（W6–W8）

**本阶段共 35 轮、7,808 条正式请求，全部成功。** W12 的功能样本和 W13 的 6 轮混合负载单独统计。项目使用 vLLM 现有服务与官方压测器；自己的工作是构造负载、控制实验条件、保存证据、校验统计与解释结果，没有重新实现推理引擎或缓存算法。

### 实验结论

| 实验 | 设计 | 可支持的结论 |
|---|---|---|
| 基线（W6） | 两种到达条件，各 3 × 200 请求，C1 | 低到达率 69.69 tokens/s；连续单并发 110.34 tokens/s；两组轮间最大/最小差分别约 1.00% / 0.20% |
| 并发（W7） | C32/C64/C128，各 3 × 512 请求 | 吞吐 2304 → 3473 → 4326 tokens/s，同时合并 P95 E2EL 为 1.03 → 1.41 → 2.57 秒 |
| 前缀缓存（W8） | 共享/独立输入 × OFF/ON，各 5 × 100 请求 | 共享前缀平均 TTFT 106.08 → 19.53 ms，降低 81.59%；独立输入基本无变化 |

表中吞吐按总输出 tokens / 总测量时间计算；下图吞吐柱为轮均值，误差条为轮间样本 SD，两种口径在 CSV 中分别保存。基线与并发输入为 159–161 tokens，APC 为 2039–2041 tokens；输出固定 64。各阶段负载不同，不能把表中吞吐直接作为优化前后倍数。

![基线与并发对照](reports/figures/load-overview.png)

![前缀缓存对照](reports/figures/prefix-cache-ttft.png)

**结论范围：W7 是 7–15 秒的有限批次测试，不能当作持续负载容量或最优并发证明。** 本阶段三部分都保留首请求和全部慢请求。

## 快速复核：不需要 GPU

在仓库根目录使用 Python 3.12。`check_repository.py` 同时检查 W6–W8 证据、W12 调度日志和 W13 逐轮数据。

```bash
python3 -m unittest discover -s tests -v
python3 scripts/analyze_project.py
python3 scripts/check_repository.py
```

三条命令依次测试代码、复算 W6–W8 实验、核对原始文件指纹与文档链接。只使用 Python 标准库，不下载模型，不启动服务。预期看到测试 OK、35 runs / 7808 requests、evidence files unchanged。

重画两张图：

```bash
python3 -m pip install -r requirements-analysis.txt
python3 scripts/plot_results.py
```

自动汇总写入 reports/，原始数据不变。使用 --output-dir 可把复算结果写到新目录。GitHub Actions 自动执行测试、全量校验和派生表一致性检查，见 [检查记录](https://github.com/hzy22543-glitch/vLLM/actions/workflows/check.yml)。

## W6–W8 阅读与复现顺序

已有 Python 基础的学习者请读 [项目 Python 进阶语法与源码精读](docs/programming-cli-guide.md)：对照已加中文注释的代码，展开推导式、生成器、海象运算符、解包、闭包、异常链、子进程和测试替身，附可运行例子与带答案练习。命令行操作另查 [基础参考](docs/programming-cli-basics.md)。

学习复习从 [完整学习手册](docs/study-guide.md) 开始：18 章涵盖终端基础、推理与缓存、指标计算、三阶段实验解释、排错、无 GPU 练习和 30 道带答案自测题。快速回顾用 [十分钟速查表](docs/study-cheatsheet.md)。

1. [项目总报告](reports/project-report.md)：验收结论、三个实验如何组成完整项目。
2. [基线报告](reports/baseline.md) → [并发报告](reports/concurrency.md) → [APC 报告](reports/prefix-cache.md)：数据、解释与局限。
3. [基线/并发操作步骤](docs/baseline-concurrency.md) 与 [APC 操作步骤](docs/reproduction.md)：两个终端如何分工、每条命令的参数和成功标志。
4. [指标与方法](docs/methodology.md)：TTFT、TPOT、E2EL、客户端排队与统计口径。

模型为 Qwen2.5-1.5B-Instruct；硬件 RTX 4080 Laptop GPU / 12 GB，WSL Ubuntu，FP16。记录版本为 Python 3.12.3、vLLM 0.31.0、PyTorch 2.13.0+cu132、Transformers 5.17.0。权重不包含在仓库中；[运行依赖](requirements-runtime.txt) 是直接版本清单，不是完整环境锁文件。模型与 tokenizer 的不可变 revision 未记录。

## 目录

| 目录 | 内容 |
|---|---|
| [experiments/w12](experiments/w12/README.md) | 请求探针、调度插件、客户端事件与日志 |
| [experiments/w13](experiments/w13/README.md) | 调度预算对照、固定输入与六轮原始结果 |
| [scripts](scripts/analyze_project.py) | 生成/转换负载、启动服务、单轮压测、统一校验和绘图 |
| [data](data/README.md) | 四份固定输入及新负载的生成记录 |
| [results](results/README.md) | 35 轮原始结果、9 份 GPU 采样、2 份服务日志快照 |
| [reports](reports/project-report.md) | 人工解释、可自动复算的 CSV/Markdown、图片 |
| [docs](docs/methodology.md) | 复现步骤、证据指纹、路径迁移记录、提交方法 |
| [tests](tests/test_load_analysis.py) | 无 GPU 的协议、统计、遥测和故障回归测试 |
| runs/ | 新实验/正在写入的日志；默认不提交 |

GPU 采样覆盖整个 runner（含预热），部分间隔接近 4 秒；没有逐轮 CPU 时序。

第三方框架与模型来自 [vLLM](https://github.com/vllm-project/vllm) 和 [Qwen](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct)。实验脚本有 AI 辅助编写与修订；原始性能数据由本机实验生成。后续变更按 [提交说明](docs/publishing.md) 操作。
