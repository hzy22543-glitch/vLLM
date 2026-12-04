"""W13 offline helpers. Never starts a server or submits inference requests."""
import argparse
import hashlib
import json
import math
import random
import statistics
from collections import Counter
from pathlib import Path


def percentile(values, p):
    if not values:
        return None
    values = sorted(values)
    pos = (len(values) - 1) * p / 100
    lo, hi = math.floor(pos), math.ceil(pos)
    return values[lo] + (values[hi] - values[lo]) * (pos - lo)


def describe(values):
    return {"n": len(values), "p50_ms": percentile(values, 50),
            "p95_ms": percentile(values, 95),
            "mean_ms": statistics.mean(values) if values else None}


def make_data(args):
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(args.model, local_files_only=True)
    # A new directory avoids silently replacing an existing experiment's input.
    args.out.mkdir(parents=True, exist_ok=False)
    manifest = {"model": args.model, "seed": args.seed,
                "output_tokens": args.output_tokens, "files": {}}

    def prompt(index, target):
        text = f"Record {index}. Explain the following notes. " + (
            "GPU inference processes requests using attention and cached keys and values. " * 300)
        ids = tokenizer(text).input_ids[:target]
        result = tokenizer.decode(ids, skip_special_tokens=False)
        actual = len(tokenizer(result).input_ids)
        if actual != target:
            raise ValueError(f"Token round trip changed length: {target} -> {actual}")
        return result

    for name, lengths in {
        "short": [128] * 200,
        "long": [1536] * 200,
        "mixed": [128] * 160 + [1536] * 40,
    }.items():
        random.Random(args.seed).shuffle(lengths)
        rows = [{"prompt": prompt(i, n), "output_tokens": args.output_tokens,
                 "group": "short" if n == 128 else "long", "prompt_tokens": n}
                for i, n in enumerate(lengths)]
        path = args.out / f"{name}.jsonl"
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                        encoding="utf-8")
        manifest["files"][name] = {
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "requests": len(rows), "short": lengths.count(128),
            "long": lengths.count(1536), "output_tokens": args.output_tokens}
    (args.out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


def compute_summary(args):
    data = json.loads(args.result.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Expected one result JSON object, not an appended result list")
    keys = ["input_lens", "output_lens", "ttfts", "latencies", "itls", "errors"]
    for key in keys:
        if not isinstance(data.get(key), list):
            raise ValueError(f"Missing detailed array {key}; use --save-detailed")
    n = len(data["input_lens"])
    if not n or any(len(data[k]) != n for k in keys):
        raise ValueError("Detailed arrays are empty or have different lengths")
    expected = None
    if args.dataset:
        expected = [json.loads(line) for line in args.dataset.read_text(
            encoding="utf-8").splitlines() if line.strip()]
        if Counter(r["prompt_tokens"] for r in expected) != Counter(data["input_lens"]):
            raise ValueError("Observed input lengths/counts disagree with the workload")
        allowed = {(r["prompt_tokens"], r["output_tokens"]) for r in expected}
    queue = data.get("queue_times", [0] * n)
    if len(queue) != n:
        raise ValueError("queue_times length mismatch")
    duration = data.get("duration", 0)
    if not isinstance(duration, (int, float)) or duration <= 0:
        raise ValueError("Invalid benchmark duration")
    groups = {name: {"ttft": [], "tpot": [], "e2el": [], "event_gap": [],
                     "queue": [], "sent": 0, "failed": 0, "slo_pass": 0}
              for name in ("all", "short", "long", "other")}
    failures = output_sum = slo_pass = 0
    for i in range(n):
        inp, out = data["input_lens"][i], data["output_lens"][i]
        group = "short" if inp <= 256 else "long" if inp >= 1024 else "other"
        error = data["errors"][i]
        valid = not error and out > 0
        targets = [groups["all"], groups[group]]
        for stats in targets:
            stats["sent"] += 1
        if not valid:
            failures += 1
            for stats in targets:
                stats["failed"] += 1
            continue
        if expected is not None and (inp, out) not in allowed:
            raise ValueError(f"Unexpected input/output length pair at row {i}: {(inp, out)}")
        ttft, latency = data["ttfts"][i] * 1000, data["latencies"][i] * 1000
        if not (math.isfinite(ttft) and math.isfinite(latency) and 0 <= ttft <= latency):
            raise ValueError(f"Invalid timing at row {i}")
        tpot = (latency - ttft) / (out - 1) if out > 1 else None
        passes = ttft <= args.ttft_slo and tpot is not None and tpot <= args.tpot_slo
        output_sum += out
        slo_pass += int(passes)
        for stats in targets:
            stats["ttft"].append(ttft)
            stats["e2el"].append(latency)
            stats["queue"].append(queue[i] * 1000)
            stats["event_gap"].extend(gap * 1000 for gap in data["itls"][i])
            if tpot is not None:
                stats["tpot"].append(tpot)
            stats["slo_pass"] += int(passes)
    if data.get("completed") != n - failures or data.get("failed") != failures:
        raise ValueError("Detailed success count disagrees with official summary")
    if data.get("total_output_tokens") != output_sum:
        raise ValueError("Detailed output token sum disagrees with official summary")
    if not math.isclose(output_sum / duration, data["output_throughput"], rel_tol=1e-7):
        raise ValueError("Throughput does not match tokens / duration")
    result = {
        "source": str(args.result), "requested": n, "completed": n - failures,
        "failed": failures, "duration_s": duration,
        "output_tokens_per_s": output_sum / duration,
        "slo": {"ttft_ms": args.ttft_slo, "tpot_ms": args.tpot_slo},
        "goodput_requests_per_s": slo_pass / duration,
        "slo_pass_fraction_all_requests": slo_pass / n,
        "warning": "Benchmark event-based TTFT/ITL, not W12 TTFC or GPU token timing",
        "groups": {}}
    for name, stats in groups.items():
        if stats["sent"]:
            result["groups"][name] = {
                "sent": stats["sent"], "failed": stats["failed"],
                "slo_pass_fraction": stats["slo_pass"] / stats["sent"],
                **{k: describe(stats[k]) for k in ("ttft", "tpot", "e2el", "queue", "event_gap")}}
    return result


def summarize(args):
    print(json.dumps(compute_summary(args), ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("make-data", help="Generate fixed local-tokenizer workloads")
    make.add_argument("--model", default="/mnt/d/models/Qwen2.5-1.5B-Instruct")
    make.add_argument("--out", type=Path, required=True)
    make.add_argument("--seed", type=int, default=42)
    make.add_argument("--output-tokens", type=int, default=64)
    make.set_defaults(func=make_data)
    summary = commands.add_parser("summarize", help="Recompute grouped benchmark metrics")
    summary.add_argument("result", type=Path)
    summary.add_argument("--dataset", type=Path, help="Validate lengths against workload JSONL")
    summary.add_argument("--ttft-slo", type=float, default=500)
    summary.add_argument("--tpot-slo", type=float, default=50)
    summary.set_defaults(func=summarize)
    args = parser.parse_args()
    if getattr(args, "output_tokens", 1) <= 0:
        parser.error("--output-tokens must be positive")
    args.func(args)


if __name__ == "__main__":
    main()
