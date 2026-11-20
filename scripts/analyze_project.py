"""Validate and summarize the complete baseline, concurrency and APC project."""
import argparse
import json
from pathlib import Path
from audit_prefix_cache import ROOT, inspect_batch, export, require
from audit_load import inspect_load_batch, export_load


def analyze(root, out):
    # 三种协议先分别验收；返回值是包含原始结果、配置和路径的记录列表。
    baseline = inspect_load_batch(root / "baseline", "baseline")
    concurrency = inspect_load_batch(root / "concurrency", "concurrency")
    apc = inspect_batch(root / "prefix-cache")
    all_records = baseline + concurrency + apc
    conditions = set()
    for r in all_records:
        # JSON 往返生成当前 JSON 配置的独立副本；下面 pop 不会修改记录中的原配置。
        config = json.loads(json.dumps(r["manifest"]["server_config"]))
        # APC 是有意改变的实验因素，跨阶段一致性比较时只剔除这个字段。
        config["cache_config"].pop("enable_prefix_caching")
        # sort_keys 让键顺序不同但内容相同的字典得到相同字符串；set 负责去重。
        conditions.add(json.dumps({"config": config, "versions":r["manifest"]["versions"]},sort_keys=True))
    # 唯一配置说明除允许变化的 APC 外，版本和所选服务参数一致。
    require(len(conditions) == 1, "Cross-experiment configuration/version drift")
    for section,records in (("baseline",baseline),("concurrency",concurrency)):
        export_load(records,out,section)
    export(apc,out)
    report = {"runs":len(all_records), "requests":sum(r["result"]["completed"] for r in all_records),
              "failed":0, "sections":{"baseline":len(baseline),"concurrency":len(concurrency),"prefix-cache":len(apc)},
              "scope":"finite-batch measurements; no sustained-load or causal root-cause claim",
              "limitations":["Concurrency measurement windows are under 15 seconds.",
                             "Concurrency runs span two server sessions; run labels are not chronological.",
                             "GPU telemetry covers runner windows including warmups; no client/engine CPU time series.",
                             "Immutable model/tokenizer revisions were not recorded."]}
    (out/"validation.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(f"PASS: {report['runs']} runs, {report['requests']} requests, 0 failures")
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--results-dir",type=Path,default=ROOT/"results")
    p.add_argument("--output-dir",type=Path,default=ROOT/"reports")
    args=p.parse_args()
    analyze(args.results_dir,args.output_dir)


if __name__=="__main__":
    main()
