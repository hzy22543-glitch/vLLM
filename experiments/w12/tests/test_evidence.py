import copy
import json
import unittest
from audit_evidence import RAW, audit_payload


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.original = json.loads((RAW / "one.json").read_text(encoding="utf-8-sig"))

    def test_original_replays(self):
        self.assertEqual(audit_payload(self.original)["completion_tokens"], 32)

    def test_tampered_token_count_is_rejected(self):
        data = copy.deepcopy(self.original)
        data["result"]["completion_tokens"] = 99
        with self.assertRaisesRegex(ValueError, "usage count"):
            audit_payload(data)

    def test_tampered_ttfc_is_rejected(self):
        data = copy.deepcopy(self.original)
        data["result"]["ttfc_ms"] += 10
        with self.assertRaisesRegex(ValueError, "TTFC"):
            audit_payload(data)

    def test_missing_usage_is_rejected(self):
        data = copy.deepcopy(self.original)
        data["events"] = [r for r in data["events"] if not r["event"].get("usage")]
        with self.assertRaises(ValueError):
            audit_payload(data)

    def test_wrong_response_id_is_rejected(self):
        data = copy.deepcopy(self.original)
        data["events"][0]["event"]["id"] = "another-request"
        with self.assertRaisesRegex(ValueError, "response ID"):
            audit_payload(data)

    def test_nonfinite_elapsed_is_rejected(self):
        data = copy.deepcopy(self.original)
        data["result"]["e2e_ms"] = float("nan")
        with self.assertRaises(ValueError):
            audit_payload(data)
