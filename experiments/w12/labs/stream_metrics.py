"""W12 reference: metrics for n=1, plain-text Chat Completions."""

class StreamMetrics:
    def __init__(self, started):
        self.started = started
        self.first_content = None
        self.last_content = None
        self.content_chunks = 0
        self.completion_tokens = None
        self.prompt_tokens = None
        self.finish_reason = None
        self.response_id = None

    def feed(self, event, arrived):
        if "error" in event:
            raise ValueError(f"Server stream error: {event['error']}")
        self.response_id = event.get("id", self.response_id)
        usage = event.get("usage") or {}
        for key in ("completion_tokens", "prompt_tokens"):
            value = usage.get(key)
            if type(value) is int and value >= 0:
                setattr(self, key, value)
        # Usage-only events can have choices=[]. Never index blindly.
        for choice in event.get("choices") or []:
            if choice.get("index", 0) != 0:
                raise ValueError("This teaching client supports n=1 only")
            if choice.get("finish_reason") is not None:
                self.finish_reason = choice["finish_reason"]
            content = (choice.get("delta") or {}).get("content")
            if isinstance(content, str) and content:
                if self.first_content is None:
                    self.first_content = arrived
                self.last_content = arrived
                self.content_chunks += 1

    def finish(self, ended, completed):
        elapsed = ended - self.started
        if elapsed < 0:
            raise ValueError("negative elapsed time")
        status = "ok" if completed else "incomplete"
        if completed and self.completion_tokens is None:
            status = "missing_usage"
        return {
            "status": status,
            "response_id": self.response_id,
            "finish_reason": self.finish_reason,
            "e2e_ms": elapsed * 1000,
            "ttfc_ms": None if self.first_content is None else
                (self.first_content - self.started) * 1000,
            "content_chunks": self.content_chunks,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "output_tokens_per_e2e_second":
                self.completion_tokens / elapsed
                if status == "ok" and elapsed > 0 else None,
        }


def summarize_nonstream(response, elapsed):
    if elapsed < 0:
        raise ValueError("negative elapsed time")
    if "error" in response:
        raise ValueError(f"Server error: {response['error']}")
    tokens = (response.get("usage") or {}).get("completion_tokens")
    if type(tokens) is not int or tokens < 0:
        tokens = None
    return {
        "status": "ok" if tokens is not None else "missing_usage",
        "response_id": response.get("id"),
        "e2e_ms": elapsed * 1000,
        "ttfc_ms": None,
        "completion_tokens": tokens,
        "output_tokens_per_e2e_second":
            tokens / elapsed if tokens is not None and elapsed > 0 else None,
    }
