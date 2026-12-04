import unittest
from stream_metrics import StreamMetrics, summarize_nonstream
from probe import sse_data


def event(content=None, finish=None):
    return {"choices": [{"index": 0, "delta": {"content": content},
                         "finish_reason": finish}]}


class MetricsTests(unittest.TestCase):
    def test_chunks_are_not_tokens(self):
        m = StreamMetrics(0)
        m.feed(event("AB"), 1)
        m.feed(event("C"), 2)
        m.feed({"choices": [], "usage": {"completion_tokens": 3}}, 3)
        r = m.finish(4, True)
        self.assertEqual(r["content_chunks"], 2)
        self.assertEqual(r["completion_tokens"], 3)
        self.assertEqual(r["output_tokens_per_e2e_second"], .75)

    def test_empty_events_do_not_start_ttfc(self):
        m = StreamMetrics(10)
        m.feed(event(), 11)
        m.feed(event(""), 12)
        m.feed(event("中"), 13)
        self.assertEqual(m.finish(14, True)["ttfc_ms"], 3000)

    def test_usage_only_event(self):
        m = StreamMetrics(0)
        m.feed({"choices": [], "usage": {"completion_tokens": 1}}, 1)
        self.assertEqual(m.finish(2, True)["completion_tokens"], 1)

    def test_missing_usage_stays_unknown(self):
        m = StreamMetrics(0)
        m.feed(event("AB"), 1)
        r = m.finish(2, True)
        self.assertEqual(r["status"], "missing_usage")
        self.assertIsNone(r["completion_tokens"])
        self.assertIsNone(r["output_tokens_per_e2e_second"])

    def test_abort_is_not_success(self):
        m = StreamMetrics(0)
        m.feed(event("A"), 1)
        m.feed({"usage": {"completion_tokens": 1}}, 1.5)
        r = m.finish(2, False)
        self.assertEqual(r["status"], "incomplete")
        self.assertIsNone(r["output_tokens_per_e2e_second"])

    def test_nonstream_has_no_ttfc(self):
        r = summarize_nonstream({"usage": {"completion_tokens": 3}}, 2)
        self.assertIsNone(r["ttfc_ms"])
        self.assertEqual(r["output_tokens_per_e2e_second"], 1.5)

    def test_zero_elapsed_and_zero_tokens(self):
        m = StreamMetrics(0)
        m.feed({"choices": [], "usage": {"completion_tokens": 0}}, 0)
        r = m.finish(0, True)
        self.assertEqual(r["completion_tokens"], 0)
        self.assertIsNone(r["output_tokens_per_e2e_second"])
        self.assertIsNone(r["ttfc_ms"])

    def test_finish_reason(self):
        m = StreamMetrics(0)
        m.feed(event(finish="length"), 1)
        self.assertEqual(m.finish(2, True)["finish_reason"], "length")

    def test_sse_comments_and_multiline(self):
        lines = [b": heartbeat\n", b"\n", b"data: one\n",
                 b"data: two\n", b"\n", b"data: [DONE]\n", b"\n"]
        self.assertEqual(list(sse_data(lines)), ["one\ntwo", "[DONE]"])

    def test_error_event_not_silently_ignored(self):
        with self.assertRaises(ValueError):
            StreamMetrics(0).feed({"error": "failed"}, 1)

    def test_negative_elapsed(self):
        with self.assertRaises(ValueError):
            StreamMetrics(2).finish(1, True)


if __name__ == "__main__":
    unittest.main()
