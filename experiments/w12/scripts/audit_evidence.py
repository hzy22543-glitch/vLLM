"""Independently recompute saved client metrics and correlate scheduler traces."""
import collections
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "artifacts/raw/user_run"
CASES = ("warmup", "one", "limit-one", "limit-eight", "abort",
         "after-abort", "fixed-stream", "fixed-full")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def close(actual, expected, label):
    require(isinstance(actual, (int, float)) and math.isfinite(actual), label)
    require(math.isclose(actual, expected, rel_tol=1e-8, abs_tol=1e-6), label)


def audit_payload(data):
    request, result, records = data["request"], data["result"], data["events"]
    require(result["status"] in ("ok", "incomplete"), "unexpected sample status")
    elapsed = result["e2e_ms"]
    require(isinstance(elapsed, (int, float)) and math.isfinite(elapsed)
            and elapsed > 0, "invalid elapsed time")
    require(request["request_id"] == result["client_request_id"], "request ID mismatch")
    require(request["n"] == 1, "only n=1 is supported")
    arrivals = [row["arrival_ms"] for row in records]
    require(all(isinstance(t, (int, float)) and math.isfinite(t)
                and 0 <= t <= elapsed for t in arrivals), "invalid event time")
    require(arrivals == sorted(arrivals), "nonmonotonic event times")
    tokens, prompt, text, chunks, first, finish = None, None, "", 0, None, None
    for row in records:
        event = row["event"]
        require("error" not in event, "error event in successful evidence")
        require(event.get("id") == result["response_id"], "response ID mismatch")
        usage = event.get("usage") or {}
        if "completion_tokens" in usage:
            tokens = usage["completion_tokens"]
            require(type(tokens) is int and tokens >= 0, "invalid usage tokens")
        if "prompt_tokens" in usage:
            prompt = usage["prompt_tokens"]
        for choice in event.get("choices") or []:
            require(choice.get("index", 0) == 0, "unexpected choice index")
            if choice.get("finish_reason") is not None:
                finish = choice["finish_reason"]
            content = (choice.get("delta" if request["stream"] else "message") or {}).get("content")
            if content:
                text += content
                chunks += 1
                if first is None:
                    first = row["arrival_ms"]
    require(tokens == result["completion_tokens"], "usage count mismatch")
    if request["stream"]:
        require(result["mode"] == "stream", "mode mismatch")
        require(result["content_chunks"] == chunks, "chunk count mismatch")
        require(result["prompt_tokens"] == prompt, "prompt count mismatch")
        require(result["finish_reason"] == finish, "finish reason mismatch")
        if first is None:
            require(result["ttfc_ms"] is None, "no content but TTFC present")
        else:
            close(result["ttfc_ms"], first, "TTFC mismatch")
    else:
        require(result["mode"] == "nonstream" and len(records) == 1, "nonstream shape")
        require(result["ttfc_ms"] is None, "nonstream TTFC must be unknown")
    if result["status"] == "ok":
        require(tokens is not None and finish is not None, "missing final usage/finish")
        close(result["output_tokens_per_e2e_second"], tokens * 1000 / elapsed,
              "rate mismatch")
    else:
        require(result["output_tokens_per_e2e_second"] is None, "incomplete rate")
    return {"request_id": request["request_id"], "response_id": result["response_id"],
            "status": result["status"], "mode": result["mode"],
            "completion_tokens": tokens, "content_chunks": chunks if request["stream"] else None,
            "characters": len(text), "e2e_ms": elapsed, "ttfc_ms": result["ttfc_ms"],
            "rate": result["output_tokens_per_e2e_second"], "finish_reason": finish}


def read_traces(path):
    grouped = collections.defaultdict(list)
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if "W12_TRACE " not in line:
            continue
        event = json.loads(line.split("W12_TRACE ", 1)[1])
        ids = [event["request_id"]] if "request_id" in event else event.get("scheduled", {})
        if event["event"] == "schedule":
            require(sum(event["scheduled"].values()) <= event["total_scheduled"] <= 512,
                    f"invalid schedule budget at line {number}")
        for rid in ids:
            grouped[rid].append((number, event))
    return grouped


def audit(raw=RAW, cases=CASES):
    grouped = read_traces(raw / "server-trace.log")
    rows = []
    for case in cases:
        data = json.loads((raw / f"{case}.json").read_text(encoding="utf-8-sig"))
        row = audit_payload(data)
        row["file"] = f"{case}.json"
        if case != "warmup":
            matches = [rid for rid in grouped if rid == row["response_id"] or
                       rid.startswith(row["response_id"] + "-")]
            require(len(matches) == 1, f"ambiguous/missing trace for {case}")
            rid = matches[0]
            events = grouped[rid]
            counts = collections.Counter(e["event"] for _, e in events)
            require(counts["enqueue"] == counts["finish"] == 1, f"lifecycle {case}")
            require(counts["schedule"] > 0 and counts["update"] > 0, f"no steps {case}")
            times = [e["monotonic_ns"] for _, e in events]
            require(times == sorted(times), f"trace order {case}")
            finish_line, finished = next((n,e) for n,e in events if e["event"] == "finish")
            expected = "FINISHED_ABORTED" if case == "abort" else "FINISHED_LENGTH_CAPPED"
            require(finished["status"] == expected, f"finish status {case}")
            if row["status"] == "ok":
                require(finished["output_tokens"] == row["completion_tokens"], f"engine usage {case}")
            else:
                require(case == "abort", "unexpected incomplete sample")
            require(any(e["event"] == "update" and e["remaining"] is None
                        and n > finish_line for n,e in events), f"cleanup missing {case}")
            scheduled = [e["scheduled"][rid] for _, e in events if e["event"] == "schedule"]
            row.update(internal_id=rid, trace_counts=dict(counts),
                       trace_lines=[events[0][0], events[-1][0]],
                       scheduled_tokens=scheduled, engine_finish=finished)
        if case in ("limit-one", "limit-eight"):
            require(row["completion_tokens"] == data["request"]["max_tokens"], "length boundary")
        rows.append(row)
    return rows


def verify_manifest():
    path = ROOT / "artifacts/evidence_manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    files = [RAW / f"{case}.json" for case in CASES] + [RAW / "server-trace.log"]
    if set(manifest["sha256"]) != {p.relative_to(ROOT).as_posix() for p in files}:
        raise ValueError("Expected every client response and the scheduler log in the manifest")
    for relative, expected in manifest["sha256"].items():
        file = (ROOT / relative).resolve()
        require(file.is_relative_to(ROOT), "manifest path outside root")
        require(hashlib.sha256(file.read_bytes()).hexdigest() == expected,
                f"evidence changed: {relative}")
    return len(manifest["sha256"])
