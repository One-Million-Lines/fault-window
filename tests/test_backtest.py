import csv
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fault_window.backtest import Config, backtest, episodes, ingest
from fault_window.common import read_json

ROOT = Path(__file__).resolve().parents[1]


class FaultTests(unittest.TestCase):
    def test_reference_fixture_and_lead_time(self):
        with tempfile.TemporaryDirectory() as folder:
            r = backtest(
                ROOT / "examples/telemetry.csv",
                ROOT / "examples/incidents.csv",
                ROOT / "examples/policy.json",
                Path(folder),
            )
            self.assertEqual(r["raw"]["alert_count"], 8)
            self.assertEqual(r["debounced"]["alert_count"], 2)
            self.assertEqual(r["debounced"]["early_incidents"], 2)
            self.assertEqual(r["debounced"]["unconfirmed_alerts"], 0)
            self.assertTrue(
                all(m["lead_seconds"] == 360 for m in r["debounced"]["matches"])
            )

    def test_gap_does_not_accumulate_persistence(self):
        c = Config.load(read_json(ROOT / "examples/policy.json"))
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        rows = [
            {
                "asset": "a",
                "mode": "loaded",
                "timestamp": start + timedelta(seconds=i),
                "flag": True,
                "score": 4,
                "contributions": {"x": 4},
            }
            for i in (0, 60, 300, 360)
        ]
        self.assertEqual(episodes(rows, c, 3, 2), [])

    def test_train_after_test_rejected(self):
        c = Config.load(read_json(ROOT / "examples/policy.json"))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "input.csv"
            with (ROOT / "examples/telemetry.csv").open() as stream:
                rows = list(csv.DictReader(stream))
            rows[-1]["split"] = "train"
            with path.open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaisesRegex(ValueError, "precede"):
                ingest(path, c)


if __name__ == "__main__":
    unittest.main()
