"""Verify visual telemetry evidence against the source readings and alert histories."""

import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from fault_window.backtest import backtest, time
from PIL import Image

ROOT = Path(__file__).resolve().parents[1] / "examples"
FIXTURES = ROOT / "synthetic_images"
FILL = (19, 145, 139)
TRACK = (44, 58, 69)


class HmiEvidenceTests(unittest.TestCase):
    def test_snapshot_values_and_episode_membership(self):
        with (ROOT / "telemetry.csv").open(newline="") as stream:
            rows = {
                (r["asset"], time(r["timestamp"]).isoformat()): r
                for r in csv.DictReader(stream)
            }
        with tempfile.TemporaryDirectory() as folder:
            result = backtest(
                ROOT / "telemetry.csv",
                ROOT / "incidents.csv",
                ROOT / "policy.json",
                Path(folder),
            )
        for item in json.loads((FIXTURES / "manifest.json").read_text()):
            with self.subTest(file=item["file"]):
                key = (item["asset"], time(item["timestamp"]).isoformat())
                row = rows[key]
                self.assertEqual(row["mode"], item["mode"])
                path = FIXTURES / item["file"]
                self.assertEqual(
                    hashlib.sha256(path.read_bytes()).hexdigest(), item["sha256"]
                )
                with Image.open(path) as image:
                    self.assertEqual(image.size, (960, 540))
                    for feature, metric in item["features"].items():
                        self.assertEqual(float(row[feature]), metric["value"])
                        low, high = metric["range"]
                        count = round(
                            max(0, min(1, (float(row[feature]) - low) / (high - low)))
                            * metric["width"]
                        )
                        self.assertEqual(count, metric["filled_pixels"])
                        current = [
                            image.getpixel(
                                (metric["bar_left"] + i, metric["bar_top"] + 4)
                            )
                            for i in range(metric["width"])
                        ]
                        self.assertEqual(
                            current,
                            [FILL] * count + [TRACK] * (metric["width"] - count),
                        )
                for name, flag in (
                    ("raw", "expected_raw_alert"),
                    ("debounced", "expected_debounced_alert"),
                ):
                    active = any(
                        a["asset"] == key[0]
                        and time(a["start"]) <= time(key[1]) <= time(a["end"])
                        for a in result[name]["alerts"]
                    )
                    self.assertEqual(active, item[flag])


if __name__ == "__main__":
    unittest.main()
