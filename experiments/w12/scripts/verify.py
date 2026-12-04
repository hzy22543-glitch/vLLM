"""Replay archived client events and verify their scheduler lifecycles."""
from audit_evidence import audit, require, verify_manifest


def main():
    files = verify_manifest()
    rows = {row["file"]: row for row in audit()}
    sample = rows["one.json"]
    require(sample["scheduled_tokens"] == [39] + [1] * 31, "unexpected token schedule")
    require(sample["completion_tokens"] == 32, "unexpected output length")
    abort = rows["abort.json"]
    recovery = rows["after-abort.json"]
    require(abort["status"] == "incomplete", "expected interrupted stream")
    require(abort["trace_lines"][1] < recovery["trace_lines"][0], "recovery order")
    require(recovery["completion_tokens"] == 8, "recovery length")
    print(f"W12: {files} files verified, {len(rows)} responses, 39 input tokens, 1 prefill + 31 decode steps -> 32 output tokens")
    print(f"Cancel: {abort['engine_finish']['status']}, recovery: {recovery['completion_tokens']} tokens")


if __name__ == "__main__":
    main()
