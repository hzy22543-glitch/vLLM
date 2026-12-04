"""Start the observation server in the foreground; preserve a new log each time."""
import argparse
from datetime import datetime
from zoneinfo import ZoneInfo
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", type=Path, default=ROOT / "configs/observation.json")
    p.add_argument("--model", help="override the local model path")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    if args.model:
        config["model"] = args.model
    command = [sys.executable, "-m", "vllm.entrypoints.cli.main", "serve", config.pop("model")]
    for key, value in config.items():
        command.extend(["--" + key.replace("_", "-"), str(value)])
    command += ["--enable-chunked-prefill", "--no-enable-prefix-caching",
                "--no-async-scheduling", "--enforce-eager",
                "--scheduler-cls", "trace_scheduler.TraceScheduler"]
    print(json.dumps(command, ensure_ascii=False), flush=True)
    if args.dry_run:
        return 0
    tag = datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y%m%d_%H%M%S_%f")
    folder = ROOT / "artifacts/server_runs" / tag
    folder.mkdir(parents=True)
    (folder / "command.json").write_text(json.dumps(command, indent=2), encoding="utf-8")
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "labs") + os.pathsep + env.get("PYTHONPATH", "")
    env["W12_TRACE_MATCH"] = "w12"
    print(f"Server log: {folder / 'server-trace.log'}", flush=True)
    with (folder / "server-trace.log").open("w", encoding="utf-8") as log:
        return subprocess.call(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)


if __name__ == "__main__":
    raise SystemExit(main())
