"""Run a short serial functional regression against an already running server."""
import argparse
from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.request

from audit_evidence import audit, require

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--base-url", default="http://127.0.0.1:8012")
    p.add_argument("--model", default="w12-qwen")
    p.add_argument("--server-log", type=Path, default=ROOT / "artifacts/server-trace.log")
    args = p.parse_args()
    require(args.server_log.is_file(), "specify the actual running server log")
    tag = datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y%m%d_%H%M%S_%f")
    folder = ROOT / "artifacts/regression" / tag
    folder.mkdir(parents=True)
    result = {"time_zone": "Asia/Shanghai", "functional_only": True,
              "success": False, "python": sys.version,
              "server_log_source": str(args.server_log), "commands": [],
              "source_sha256": {str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest()
                                for group in ("labs", "scripts")
                                for f in (ROOT / group).glob("*.py")}}
    try:
        with urllib.request.urlopen(args.base_url + "/health", timeout=5) as response:
            require(response.status == 200, "server unhealthy")
        with urllib.request.urlopen(args.base_url + "/v1/models", timeout=5) as response:
            models = json.load(response)
        require(args.model in [m["id"] for m in models["data"]], "served model mismatch")
        result["models"] = models
        cases = [
            ("warmup", ["--max-tokens", "8"]),
            ("one", ["--max-tokens", "32"]),
            ("limit-one", ["--max-tokens", "1", "--ignore-eos"]),
            ("limit-eight", ["--max-tokens", "8", "--ignore-eos"]),
            ("abort", ["--max-tokens", "512", "--ignore-eos", "--abort-after", "2"]),
            ("after-abort", ["--max-tokens", "8"]),
            ("fixed-stream", ["--max-tokens", "32"]),
            ("fixed-full", ["--max-tokens", "32", "--non-stream"]),
        ]
        for name, extra in cases:
            command = [sys.executable, "-B", str(ROOT / "labs/probe.py"),
                       "--url", args.base_url + "/v1/chat/completions",
                       "--model", args.model, "--request-id", f"w12-review-{tag}-{name}",
                       "--output", str(folder / f"{name}.json"), *extra]
            proc = subprocess.run(command, capture_output=True, text=True, timeout=150)
            result["commands"].append({"argv": command, "returncode": proc.returncode})
            (folder / f"{name}.txt").write_text(proc.stdout + proc.stderr, encoding="utf-8")
            require(proc.returncode == 0, f"probe failed: {name}")
            payload = json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
            require(payload["result"]["status"] == ("incomplete" if name == "abort" else "ok"),
                    f"unexpected result: {name}")
            if name == "abort":
                require(payload["result"]["aborted_by_client"], "abort not reached")
        deadline = time.monotonic() + 5
        while True:
            shutil.copyfile(args.server_log, folder / "server-trace.log")
            try:
                result["samples"] = audit(folder)
                break
            except ValueError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(.2)
        result["success"] = True
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
    (folder / "regression.json").write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                           encoding="utf-8")
    print(json.dumps({"success": result["success"], "output": str(folder),
                      "error": result.get("error")}, ensure_ascii=False))
    return 0 if result["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
