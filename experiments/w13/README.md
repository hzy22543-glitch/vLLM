# W13 · 混合负载下的尾延迟与调度预算

2026-11-19 至 20 日，RTX 4080 Laptop，Qwen2.5-1.5B-Instruct，vLLM 0.31.0，FP16。这里收录目标 **8 请求/秒**、预算 512 和 1024 的全部六轮结果。每轮 200 条请求，六轮共 1,200 条，全部成功。每轮另有 10 条预热，未计入表格。

[固定输入](data/core/mixed.jsonl) 含 160 条 128 token 短请求和 40 条 1,536 token 长请求，每条输出 64 token。最大上下文 2,048，最多 8 条序列，客户端不限并发。开启 chunked prefill，使用默认编译与 CUDA Graph 配置，关闭前缀缓存和异步调度，移除 W12 日志插件。每步预算 `max_num_batched_tokens` 限制一次调度迭代处理的 token 总数。

## 尾延迟排查

![两档预算各三轮的实际速率、在途峰值、短请求 TTFT P95 与全组 Goodput](mixed-load.png)

图中 Req/s 为实际启动速率，Peak 为客户端在途峰值。[绘图脚本](scripts/plot.py) 与复算表共用同一组统计函数。点击轮次查看原始 `vllm bench serve --save-detailed` 结果。短请求的两列 P95 单位为 ms。达标数和 Goodput 覆盖长短两组，速率和 Goodput 单位均为请求/秒。

| 预算 | 轮次 | 实际启动速率 | 在途峰值 | 短 TTFT P95 | 短 TPOT P95 | 达标数 | Goodput |
|---:|---|---:|---:|---:|---:|---:|---:|
| 512 | [R1](results/b512_mixed_r1.json) | 8.28 | 17 | 728.75 | 12.47 | 181/200 | 7.31 |
| 512 | [R2](results/b512_mixed_r2.json) | 8.14 | 14 | 321.19 | 12.58 | 200/200 | 7.93 |
| 512 | [R3](results/b512_mixed_r3.json) | 8.70 | 17 | 377.58 | 12.52 | 193/200 | 7.81 |
| 1024 | [R1](results/b1024_mixed_r1.json) | 9.05 | 34 | 2397.46 | 12.95 | 112/200 | 4.93 |
| 1024 | [R2](results/b1024_mixed_r2.json) | 7.98 | 14 | 324.10 | 12.94 | 200/200 | 7.79 |
| 1024 | [R3](results/b1024_mixed_r3.json) | 9.05 | 31 | 1648.30 | 12.93 | 130/200 | 5.72 |

固定预算 1024，R2 在途峰值 14，短请求 TTFT P95 约 324 ms。R1、R3 请求启动更集中，在途峰值为 34、31，短请求 TTFT P95 分别约 2.40 s、1.65 s。三轮短请求 TPOT P95 都接近 13 ms。差异集中在首次响应之前。请求集中可能增加排队，而请求变慢本身也会增加在途数。要区分等待与模型计算耗时，还需要服务端入队、首次调度和首次输出的时间戳。

[复算脚本](scripts/verify.py) 取 199 除以首末请求启动时间差估计实际速率。对每个 `[start_time, start_time + latency)` 区间扫描开始和结束事件，同一时刻先处理结束。峰值反映客户端在途请求，包含可能的排队时间。官方 `max_concurrent_requests` 使用秒桶统计，GPU 上实际调度批量又有各自的限制。

## 调度预算选择

[指标计算](scripts/w13_lab.py) 按本次 OpenAI completions 后端的首个含 choices 的流式事件计 TTFT，按 `(E2EL − TTFT) / 63` 计算每条请求的 TPOT。每轮先统计成功且 **TTFT ≤ 500 ms、TPOT ≤ 50 ms** 的请求数，再除以本轮总测量秒数。例如 1024 的 R1 有 112 条达标，另 88 条成功但超出延迟目标。

三轮 Goodput 中位数为 **512 预算 7.81 请求/秒，1024 预算 5.72 请求/秒**。据此选 512 作为该负载的测试基线。两档 R2 的在途峰值同为 14，短请求 TTFT P95 仅差约 3 ms，且均全部达标。两档预算按先 512 后 1024 顺序运行，每档只有三轮，实际到达时间不同。要进一步判断预算的独立影响，可交错运行两档预算，重放相同到达时间序列。

## 复核与复跑

在本目录执行 `python3 -B scripts/verify.py`，用标准库检查文件指纹、重算每轮并核对上表。

在线复跑需准备 [GPU 环境](../../requirements-runtime.txt)。两个终端在本目录设置 `export W13_MODEL=/path/to/Qwen2.5-1.5B-Instruct`。终端 A 启动 [服务](scripts/serve_budget.sh)，终端 B 等待 8013 就绪后运行 [压测](scripts/bench_case.sh)。

```bash
# A
bash scripts/serve_budget.sh 512 graph
# B
for r in 1 2 3; do
  bash scripts/bench_case.sh 512 mixed "$r" 8 none graph
done
```

完成后在终端 A 停止该服务，将两条命令中的 512 同时换为 1024 复跑。新结果写入带时间戳的目录。复跑用于比较趋势，逐请求时序会随运行环境变化。
