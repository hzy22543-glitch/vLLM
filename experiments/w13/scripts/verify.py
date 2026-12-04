"""Recompute the six 8 RPS runs and verify the published table."""
import hashlib
import json
import statistics
from argparse import Namespace
from pathlib import Path

from w13_lab import compute_summary

ROOT = Path(__file__).resolve().parents[1]


def interval_peak(starts, latencies):
    # End events (-1) precede starts (+1) at equal timestamps for [start, end).
    events = []
    for start, latency in zip(starts, latencies, strict=True):
        events.extend([(start, 1), (start + latency, -1)])
    active = peak = 0
    for _, change in sorted(events):
        active += change
        peak = max(peak, active)
    return peak


def read_run(budget, repeat):
    path = ROOT / f"results/b{budget}_mixed_r{repeat}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if (data["model_id"] != f"w13-b{budget}-graph" or data["request_rate"] != 8
            or data["max_concurrency"] is not None or data["completed"] != 200):
        raise ValueError(f"Unexpected benchmark conditions in {path}")
    summary = compute_summary(Namespace(
        result=path, dataset=ROOT / "data/core/mixed.jsonl", ttft_slo=500, tpot_slo=50,
    ))
    starts = data["start_times"]
    rate = (len(starts) - 1) / (max(starts) - min(starts))
    peak = interval_peak(starts, data["latencies"])
    return path, rate, peak, summary


def measure(budget, repeat):
    path, rate, peak, summary = read_run(budget, repeat)
    short = summary["groups"]["short"]
    ttft = short["ttft"]["p95_ms"]
    tpot = short["tpot"]["p95_ms"]
    passed = round(summary["slo_pass_fraction_all_requests"] * summary["requested"])
    goodput = summary["goodput_requests_per_s"]
    row = (f"| {budget} | [R{repeat}](results/{path.name}) | {rate:.2f} | {peak} | "
           f"{ttft:.2f} | {tpot:.2f} | {passed}/200 | {goodput:.2f} |")
    return row, goodput


def main():
    manifest = json.loads((ROOT / "evidence_manifest.json").read_text(encoding="utf-8"))
    expected = {"data/core/mixed.jsonl"}
    expected.update(f"results/b{b}_mixed_r{r}.json" for b in (512, 1024) for r in range(1, 4))
    if set(manifest["sha256"]) != expected:
        raise ValueError("Expected one mixed workload and six runs in the evidence manifest")
    for name, digest in manifest["sha256"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Evidence changed: {name}")
    rows = []
    for budget in (512, 1024):
        values = []
        for repeat in range(1, 4):
            row, goodput = measure(budget, repeat)
            rows.append(row)
            values.append(goodput)
        print(f"W13: B={budget}, median Goodput={statistics.median(values):.2f} req/s")
    table = "\n".join(rows)
    print(table)
    if table not in (ROOT / "README.md").read_text(encoding="utf-8"):
        raise ValueError("Published rows differ from recomputed metrics")


if __name__ == "__main__":
    main()
