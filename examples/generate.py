"""Generate deterministic compressor telemetry, normal training and two degradation windows."""

import csv
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
START = datetime(2026, 1, 12, tzinfo=timezone.utc)
STEP = 60


def stamp(i):
    return (START + timedelta(seconds=i * STEP)).isoformat()


def generate():
    rng = random.Random(137)
    rows = []
    idle_start = 60
    for i in range(400):
        mode = "idle" if i % 100 >= idle_start else "loaded"
        pressure = 8.0 if mode == "loaded" else 5.5
        temperature = 62 if mode == "loaded" else 45
        vibration = 1.1 if mode == "loaded" else 0.45
        drift = 0.0
        # Two known incident windows, with sustained precursors.
        if 222 <= i <= 238 or 322 <= i <= 338:
            drift = 1 + 0.1 * (i % 20)
        # Isolated spikes never meet a three-sample persistence rule.
        if i in (208, 251, 281, 307, 365, 391):
            drift = 1.8
        rows.append(
            {
                "timestamp": stamp(i),
                "asset": "COMP-01",
                "mode": mode,
                "split": "train" if i < 200 else "test",
                "pressure_bar": round(
                    pressure + rng.uniform(-0.12, 0.12) - drift * 0.6, 4
                ),
                "temperature_c": round(temperature + rng.uniform(-1, 1) + drift * 4, 4),
                "vibration_mm_s": round(
                    vibration + rng.uniform(-0.08, 0.08) + drift * 0.5, 4
                ),
            }
        )
    with (ROOT / "telemetry.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    incidents = [
        {
            "incident_id": "LEAK-01",
            "asset": "COMP-01",
            "start": stamp(230),
            "end": stamp(239),
        },
        {
            "incident_id": "LEAK-02",
            "asset": "COMP-01",
            "start": stamp(330),
            "end": stamp(339),
        },
    ]
    with (ROOT / "incidents.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(incidents[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(incidents)
    policy = {
        "version": "compressor-v1",
        "scale_floors": {
            "pressure_bar": 0.15,
            "temperature_c": 1.0,
            "vibration_mm_s": 0.08,
        },
        "min_train": 30,
        "threshold": 3.5,
        "consecutive": 3,
        "clear_after": 2,
        "max_gap_seconds": 90,
        "warning_seconds": 600,
    }
    (ROOT / "policy.json").write_text(
        json.dumps(policy, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    generate()
