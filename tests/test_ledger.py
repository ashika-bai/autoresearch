import json
import tempfile
import unittest
from pathlib import Path

from autoresearch.ledger import append_record, read_records


class LedgerTests(unittest.TestCase):
    def test_append_record_writes_jsonl(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "task_ledger.jsonl"
            append_record(path, {"event": "STARTED", "task_id": "task-001"})
            append_record(path, {"event": "SUBMITTED", "task_id": "task-001"})

            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(json.loads(lines[0])["event"], "STARTED")

    def test_read_records_preserves_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "task_ledger.jsonl"
            append_record(path, {"seq": 1})
            append_record(path, {"seq": 2})
            self.assertEqual([record["seq"] for record in read_records(path)], [1, 2])


if __name__ == "__main__":
    unittest.main()
