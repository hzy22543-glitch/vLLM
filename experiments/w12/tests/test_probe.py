"""Transport failures must leave evidence and return an unsuccessful status."""
import contextlib
import http.client
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import probe


class FakeResponse(io.BytesIO):
    pass


class ProbeTests(unittest.TestCase):
    def invoke(self, raw=None, error=None, options=()):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "result.json"
            argv = ["probe", "--output", str(output), *options]
            with patch.object(sys, "argv", argv), \
                 patch.object(probe.urllib.request, "urlopen",
                              side_effect=error,
                              return_value=FakeResponse(raw or b"")), \
                 contextlib.redirect_stdout(io.StringIO()):
                code = probe.main()
            return code, json.loads(output.read_text(encoding="utf-8"))

    def test_eof_before_requested_abort_is_failure(self):
        raw = b'data: {"choices":[{"index":0,"delta":{"content":"A"}}]}\n\n'
        code, payload = self.invoke(raw, options=("--abort-after", "2"))
        self.assertEqual(code, 1)
        self.assertEqual(payload["result"]["status"], "incomplete")
        self.assertFalse(payload["result"]["aborted_by_client"])

    def test_intentional_abort_is_explicit(self):
        raw = b'data: {"choices":[{"index":0,"delta":{"content":"A"}}]}\n\n'
        code, payload = self.invoke(raw, options=("--abort-after", "1"))
        self.assertEqual(code, 0)
        self.assertTrue(payload["result"]["aborted_by_client"])
        self.assertEqual(payload["result"]["status"], "incomplete")
        self.assertIsNone(payload["result"]["output_tokens_per_e2e_second"])

    def test_broken_http_body_is_saved(self):
        code, payload = self.invoke(error=http.client.IncompleteRead(b"partial", 100))
        self.assertEqual(code, 1)
        self.assertEqual(payload["result"]["status"], "error")
        self.assertIn("IncompleteRead", payload["result"]["error"])

    def test_completed_stream_with_usage(self):
        raw = (b'data: {"choices":[{"index":0,"delta":{"content":"AB"},'
               b'"finish_reason":"length"}]}\n\n'
               b'data: {"choices":[],"usage":{"completion_tokens":3}}\n\n'
               b'data: [DONE]\n\n')
        code, payload = self.invoke(raw)
        self.assertEqual(code, 0)
        self.assertEqual(payload["result"]["completion_tokens"], 3)
        self.assertTrue(payload["result"]["stream_done_received"])
        self.assertFalse(payload["result"]["aborted_by_client"])

    def test_server_error_returns_failure(self):
        code, payload = self.invoke(b'data: {"error":"bad request"}\n\n')
        self.assertEqual(code, 1)
        self.assertEqual(payload["result"]["status"], "error")
