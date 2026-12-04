# W12 · 从流式请求到 Scheduler

一次请求带入 39 个输入 token，最终得到 32 个输出 token。按请求 ID 对齐 [客户端事件](artifacts/raw/user_run/one.json) 和 [调度日志](artifacts/raw/user_run/server-trace.log)，可以看到第一个输出在 prefill 结束时就已产生。

2026-11-17 至 18 日，Qwen2.5-1.5B-Instruct，vLLM 0.31.0（gdb9527a46），RTX 4080 Laptop，FP16。使用 [观察配置](configs/observation.json)，预算 512、最多 4 条序列，开启 chunked prefill 和 eager 执行，关闭前缀缓存和异步调度。[TraceScheduler](labs/trace_scheduler.py) 调用父类调度逻辑并记录事件。日志只摘录原始服务日志中以 `W12_TRACE` 开头的行，以下行号均对应公开摘录。

## 职责链路

```text
POST /v1/chat/completions
 → api_router.create_chat_completion
 → OpenAIServingChat.create_chat_completion
 → Chat模板和输入处理
 → AsyncLLM.generate / add_request
 → EngineCoreClient.add_request_async
          [跨进程请求通信]
 → EngineCore.add_request
 → Scheduler.add_request
          [引擎循环]
 → Scheduler.schedule
 → Executor.execute_model
 → Worker.execute_model → 实际ModelRunner
 → 模型执行与采样结果
 → Scheduler.update_from_output
          [跨进程输出回传]
 → AsyncLLM / OutputProcessor.process_outputs
 → detokenizer
 → chat_completion_stream_generator / full_generator
 → 客户端内容、finish_reason、usage
```

这不是单一同步调用栈：一个请求经历多轮调度，输出与取消可能交错。Worker与ModelRunner是职责划分，不据此推断必须是两个独立进程。`EngineCore.step`和`step_with_batch_queue`都有相关路径，本文不声称用断点证明本次选择了哪一个。

## 源码定位

路径相对安装包根目录 `.../site-packages/vllm/`。

| 阶段 | 源码入口 | 重点 |
|---|---|---|
| HTTP入口 | `entrypoints/openai/chat_completion/api_router.py:create_chat_completion` | 请求校验并调用Serving |
| 协议适配 | 同目录`serving.py:create_chat_completion` | Chat参数、请求ID、流式分支 |
| 输入与异步桥接 | `v1/engine/async_llm.py:generate/add_request`、`input_processor.py:process_inputs` | 引擎输入与输出收集 |
| IPC客户端 | `v1/engine/core_client.py:add_request_async` | 要跟随具体客户端实现，不能停留在抽象方法 |
| 引擎循环 | `v1/engine/core.py:step/step_with_batch_queue` | schedule、execute、获取结果、update |
| 调度 | `v1/core/sched/scheduler.py:schedule` | waiting/running、token额度与KV资源 |
| 执行 | `v1/worker/gpu_worker.py:execute_model/sample_tokens` | Worker到ModelRunner的实际计算接口 |
| 输出 | `v1/engine/output_processor.py:process_outputs`、`detokenizer.py` | token ID与可见文本之间的转换 |
| HTTP流 | `serving.py:chat_completion_stream_generator` | content事件、usage-only事件和完成标记 |
| 终止 | Scheduler的`finish_requests/_free_request` | 外部结束与公共清理路径 |

官方同版本参照：[EngineCore](https://github.com/vllm-project/vllm/blob/v0.31.0/vllm/v1/engine/core.py)、[Scheduler](https://github.com/vllm-project/vllm/blob/v0.31.0/vllm/v1/core/sched/scheduler.py)、[Serving](https://github.com/vllm-project/vllm/blob/v0.31.0/vllm/entrypoints/openai/chat_completion/serving.py)。网页只作参照，本次符号检查来自本机文件。

本次安装包的符号、源码行号与文件指纹见 [source-map.json](reports/source-map.json)。

## 按 ID 复盘一次生成

客户端指定 `w12-one`，API 返回 `chatcmpl-w12-one`，调度器记录 `chatcmpl-w12-one-8a1ffb96`。[核验代码](scripts/audit_evidence.py) 用响应 ID 匹配带后缀的内部 ID，要求只有一条匹配的生命周期。

| 调度日志行 | 事件 | 读数 |
|---|---|---|
| 1–2 | 入队、首次调度 | WAITING，输入 39，首轮额度 39 |
| 3 | 首次更新 | computed=39，num_tokens=40，output_tokens=1 |
| 4–64 | 后续调度 | 31 轮，每轮处理 1 个位置 |
| 65–66 | 达到长度上限、移出请求集合 | computed=70，num_tokens=71，output_tokens=32，remaining=null |

最后一个采样结果无需再送入模型，因此计算过 39 + 31 = 70 个位置，已知序列长度为 39 + 32 = 71。EngineCore 和 Worker 间的调用关系来自源码阅读，动态日志覆盖调度与输出更新。

## 取消与后续请求

[取消样本](artifacts/raw/user_run/abort.json) 收到两个非空文本块后断开，客户端记录为 `incomplete`，没有最终 usage。日志第 89–96 行显示三次调度，终止时 `FINISHED_ABORTED`、output_tokens=2，末次更新 remaining=null。第三次调度发生时取消仍在传递，调度次数和已提交输出数可以不同。

[随后发出的新请求](artifacts/raw/user_run/after-abort.json) 在第 97–114 行正常生成 8 个 token，终止状态为 `FINISHED_LENGTH_CAPPED`。这次检查覆盖请求清理和后续服务可用性。长期并发负载下的资源占用需要另行测量。

[流式客户端](labs/probe.py) 用 [指标模块](labs/stream_metrics.py) 记录首个非空文本块的 TTFC，输出数以服务端 usage 为准。归档含 8 份原始响应，预热仅核对客户端，其余 7 份关联服务端日志。早期样本没有单独保存 DONE 标记，后续探针增加了断流检测。W13 用官方压测器测 TTFT，独立统计。

## 复核与复跑

在本目录用 Python 3.12 离线执行：

```bash
python3 -B scripts/verify.py
PYTHONPATH=labs:scripts python3 -B -m unittest discover -s tests
```

在线复跑需要 [GPU 环境](../../requirements-runtime.txt) 和本地模型。终端 A 执行 `python scripts/serve.py --model /path/to/Qwen2.5-1.5B-Instruct`，等待 8012 服务就绪。终端 B 在本目录执行 `python scripts/run_regression.py --server-log /path/to/server-trace.log`，使用终端 A 打印的实际路径。新记录落在 `artifacts/regression/`。取消和自然结束存在竞态，回归要求观察到服务端取消状态。
