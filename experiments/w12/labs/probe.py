"""Small serial probe, not a load generator. Python standard library only."""
import argparse
import json
from pathlib import Path
import time
import urllib.request
import urllib.error
import http.client
from stream_metrics import StreamMetrics, summarize_nonstream


def sse_data(lines):
    data = []
    for raw in lines:
        line = raw.decode("utf-8").rstrip("\r\n")
        if not line:
            if data:
                yield "\n".join(data)
                data = []
        elif line.startswith("data:"):
            data.append(line[5:].removeprefix(" "))
    if data:
        yield "\n".join(data)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8012/v1/chat/completions")
    p.add_argument("--model", default="w12-qwen")
    p.add_argument("--request-id", default="w12-one")
    p.add_argument("--prompt", default="请用三句话解释 KV Cache 的作用。")
    p.add_argument("--max-tokens", type=int, default=32)
    p.add_argument("--non-stream", action="store_true")
    p.add_argument("--ignore-eos", action="store_true")
    p.add_argument("--abort-after", type=int, default=0,
                   help="close connection after N nonempty content chunks")
    p.add_argument("--output", default="artifacts/probe.json")
    args = p.parse_args()
    if args.max_tokens < 1 or args.abort_after < 0:
        p.error("--max-tokens must be positive; --abort-after must be nonnegative")
    if args.non_stream and args.abort_after:
        p.error("--abort-after requires streaming")
    payload = {
        "model": args.model,
        "messages": [{"role": "user", "content": args.prompt}],
        "temperature": 0, "seed": 42, "n": 1,
        "max_tokens": args.max_tokens,
        "stream": not args.non_stream,
        "request_id": args.request_id,
    }
    if args.ignore_eos:
        payload["ignore_eos"] = True
    if not args.non_stream:
        payload["stream_options"] = {"include_usage": True}
    request = urllib.request.Request(
        args.url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    records = []
    started = time.perf_counter()
    metric = StreamMetrics(started)
    completed = False
    aborted_by_client = False
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            if args.non_stream:
                body = response.read()
                ended = time.perf_counter()
                decoded = json.loads(body)
                result = summarize_nonstream(decoded, ended - started)
                records.append({"arrival_ms": (ended-started)*1000,
                                "event": decoded})
            else:
                for data in sse_data(response):
                    arrived = time.perf_counter()
                    if data.strip() == "[DONE]":
                        completed = True
                        break
                    event = json.loads(data)
                    records.append({"arrival_ms": (arrived-started)*1000,
                                    "event": event})
                    metric.feed(event, arrived)
                    if args.abort_after and metric.content_chunks >= args.abort_after:
                        aborted_by_client = True
                        break
                result = metric.finish(time.perf_counter(), completed)
    except (urllib.error.URLError, TimeoutError, ValueError, OSError,
            http.client.HTTPException) as exc:
        result = metric.finish(time.perf_counter(), False)
        result["status"] = "error"
        result["error"] = str(exc)
        if isinstance(exc, urllib.error.HTTPError):
            result["http_status"] = exc.code
            result["error_body"] = exc.read().decode("utf-8", errors="replace")
    result["client_request_id"] = args.request_id
    result["mode"] = "nonstream" if args.non_stream else "stream"
    result["aborted_by_client"] = aborted_by_client
    result["stream_done_received"] = completed if not args.non_stream else None
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({"request": payload, "result": result,
                                 "events": records}, ensure_ascii=False, indent=2),
                      encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["status"] == "incomplete" and not aborted_by_client:
        return 1
    return 1 if result["status"] in ("error", "missing_usage") else 0


if __name__ == "__main__":
    raise SystemExit(main())
