"""Observability-only scheduler for vLLM 0.31.0 synchronous scheduling.
Use --no-async-scheduling; remove this plugin for performance measurements.
"""
import json
import os
import time
from vllm.v1.core.sched.scheduler import Scheduler


class TraceScheduler(Scheduler):
    def _emit(self, event, **fields):
        print("W12_TRACE " + json.dumps({
            "event": event, "pid": os.getpid(),
            "monotonic_ns": time.monotonic_ns(), **fields,
        }, ensure_ascii=False), flush=True)

    def _selected(self, rid):
        return os.environ.get("W12_TRACE_MATCH", "w12") in rid

    def _snapshot(self, request):
        return {"request_id": request.request_id,
                "status": request.status.name,
                "computed": request.num_computed_tokens,
                "num_tokens": request.num_tokens,
                "output_tokens": request.num_output_tokens}

    def add_request(self, request, *args, **kwargs):
        result = super().add_request(request, *args, **kwargs)
        if self._selected(request.request_id):
            self._emit("enqueue", **self._snapshot(request))
        return result

    def schedule(self, *args, **kwargs):
        before = {rid: self._snapshot(req) for rid, req in self.requests.items()
                  if self._selected(rid)}
        out = super().schedule(*args, **kwargs)
        selected = {rid: count for rid, count in out.num_scheduled_tokens.items()
                    if self._selected(rid)}
        if before or selected:
            self._emit("schedule", before=before, scheduled=selected,
                       total_scheduled=out.total_num_scheduled_tokens,
                       running=len(self.running), waiting=len(self.waiting))
        return out

    def update_from_output(self, scheduler_output, model_runner_output, *args, **kwargs):
        ids = list(scheduler_output.num_scheduled_tokens)
        result = super().update_from_output(scheduler_output, model_runner_output,
                                            *args, **kwargs)
        for rid in ids:
            if self._selected(rid):
                req = self.requests.get(rid)
                self._emit("update", request_id=rid,
                           remaining=None if req is None else self._snapshot(req))
        return result

    def _free_request(self, request, *args, **kwargs):
        snapshot = self._snapshot(request)
        result = super()._free_request(request, *args, **kwargs)
        if self._selected(request.request_id):
            self._emit("finish", **snapshot)
        return result
