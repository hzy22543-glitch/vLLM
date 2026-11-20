"""Learning example: inspect one successful benchmark result without a GPU."""
import argparse
import json
import math
from pathlib import Path
from statistics import mean


def percentile(values, fraction):
    """Linear interpolation; fraction is between 0 and 1."""
    if not values:
        raise ValueError("Cannot calculate a percentile of an empty list")
    if not 0 <= fraction <= 1:
        raise ValueError("Percentile fraction must be between 0 and 1")
    ordered = sorted(values)
    # 本教学函数 fraction 用 0–1；正式审计脚本 percentile 的 q 用 0–100，别直接互换。
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def summarize(result):
    """This exercise accepts successful runs with at least two output tokens."""
    completed = result["completed"]
    if type(completed) is not int or completed <= 0 or result["failed"] != 0:
        raise ValueError("This example requires completed > 0 and failed == 0")

    # 先检查数组等长和数值有效，再用 zip 配对，避免静默丢失请求。
    fields = ["output_lens", "ttfts", "latencies", "queue_times"]
    for field in fields:
        values = result[field]
        if not isinstance(values, list) or len(values) != completed:
            raise ValueError(f"{field}: list length must equal completed")
        if any(type(x) not in (int, float) or not math.isfinite(x) or x < 0
               for x in values):
            raise ValueError(f"{field}: expected finite, nonnegative numbers")

    duration = result["duration"]
    if type(duration) not in (int, float) or not math.isfinite(duration) or duration <= 0:
        raise ValueError("duration must be finite and positive")
    if any(type(n) is not int or n < 2 for n in result["output_lens"]):
        raise ValueError("This TPOT exercise needs integer output lengths >= 2")

    tpot_ms = []
    arrival_ms = []
    # 四个值必须属于同一请求；先相加再求 P95，不能相加两个独立 P95。
    for latency, ttft, count, queue in zip(
        result["latencies"], result["ttfts"], result["output_lens"], result["queue_times"]
    ):
        if latency < ttft:
            raise ValueError("Latency must not be smaller than TTFT")
        tpot_ms.append((latency - ttft) / (count - 1) * 1000)
        arrival_ms.append((queue + latency) * 1000)

    output_tokens = sum(result["output_lens"])
    # 通过逐请求长度反查保存的总量，避免直接相信已汇总字段。
    if output_tokens != result["total_output_tokens"]:
        raise ValueError("Output token total does not match the per-request array")

    return {
        "requests": completed,
        "output_tokens": output_tokens,
        "output_throughput_tokens_per_s": output_tokens / duration,
        "mean_ttft_ms": mean(result["ttfts"]) * 1000,
        "mean_tpot_ms": mean(tpot_ms),
        "p95_e2el_ms": percentile(result["latencies"], 0.95) * 1000,
        "p95_arrival_ms": percentile(arrival_ms, 0.95),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result_file", type=Path, help="Path to one archived result.json")
    parser.add_argument("--output", type=Path, help="Optional NEW JSON file; refuses overwrite")
    args = parser.parse_args()

    try:
        result = json.loads(args.result_file.read_text(encoding="utf-8"))
        summary = summarize(result)
        text = json.dumps(summary, ensure_ascii=False, indent=2)
        # --output 不传就只显示；传入则排他新建，避免覆盖旧练习或原始数据。
        if args.output is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("x", encoding="utf-8") as f:
                f.write(text + "\n")
    # 这些常见输入错误转成简短提示和非零退出码；它们不能被当作成功结果。
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"Cannot analyze result: {exc}\n")
    print(text)


if __name__ == "__main__":
    main()
