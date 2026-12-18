"""Render equipment telemetry records as reproducible synthetic HMI snapshots."""

import csv
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
DEST = ROOT / "synthetic_images"
W, H = 960, 540
FEATURES = [
    ("pressure_bar", "Pressure", "bar", 0, 10),
    ("temperature_c", "Temperature", "°C", 0, 100),
    ("vibration_mm_s", "Vibration", "mm/s", 0, 4),
]
FILL = (19, 145, 139)
TRACK = (44, 58, 69)


def font(size):
    return ImageFont.load_default(size=size)


def snapshot(rows, index):
    row = rows[index]
    img = Image.new("RGB", (W, H), (18, 28, 36))
    d = ImageDraw.Draw(img)
    d.text((32, 23), "COMPRESSOR MONITOR", font=font(32), fill=(227, 238, 241))
    d.text(
        (33, 68),
        f"{row['asset']}  |  Operating mode: {row['mode'].upper()}",
        font=font(21),
        fill=(164, 199, 204),
    )
    d.text(
        (33, 100),
        row["timestamp"] + "  ·  Synthetic recorded sample",
        font=font(18),
        fill=(142, 165, 176),
    )
    evidence = {}
    for j, (key, label, unit, low, high) in enumerate(FEATURES):
        x = 30 + j * 310
        d.rounded_rectangle(
            (x, 149, x + 290, 481),
            radius=14,
            fill=(27, 40, 50),
            outline=(59, 76, 89),
            width=2,
        )
        d.text((x + 20, 170), label, font=font(22), fill=(188, 211, 218))
        value = float(row[key])
        d.text((x + 20, 208), f"{value:.2f}", font=font(49), fill=(233, 244, 244))
        d.text((x + 20, 276), unit, font=font(20), fill=(154, 184, 190))
        left, top, width = x + 20, 315, 250
        count = round(max(0, min(1, (value - low) / (high - low))) * width)
        d.rectangle((left, top, left + width - 1, top + 15), fill=TRACK)
        if count:
            d.rectangle((left, top, left + count - 1, top + 15), fill=FILL)
        evidence[key] = {
            "value": value,
            "bar_left": left,
            "bar_top": top,
            "width": width,
            "filled_pixels": count,
            "range": [low, high],
        }
        d.text((left, 340), str(low), font=font(16), fill=(151, 167, 176))
        d.text((left + width - 32, 340), str(high), font=font(16), fill=(151, 167, 176))
        d.text((left, 375), "Last 30 samples", font=font(16), fill=(148, 177, 183))
        history = [float(v[key]) for v in rows[max(0, index - 29) : index + 1]]
        ymin, ymax = min(history), max(history)
        span = max(ymax - ymin, 0.01)
        points = [
            (
                left + i * (width - 1) / max(1, len(history) - 1),
                456 - (v - ymin) / span * 49,
            )
            for i, v in enumerate(history)
        ]
        d.line(points, fill=(105, 201, 177), width=3)
    d.text(
        (31, 510),
        "READ-ONLY TELEMETRY EVIDENCE   •   No equipment control",
        font=font(17),
        fill=(139, 164, 172),
    )
    return img, evidence


def generate():
    DEST.mkdir(parents=True, exist_ok=True)
    with (ROOT / "telemetry.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    manifest = []
    for name, index, raw, debounced in (
        ("healthy-loaded", 205, False, False),
        ("isolated-spike", 208, True, False),
        ("confirmed-warning", 224, True, True),
        ("reported-incident", 232, True, True),
        ("healthy-idle", 264, False, False),
    ):
        image, evidence = snapshot(rows, index)
        filename = name + ".png"
        path = DEST / filename
        image.save(path)
        manifest.append(
            {
                "file": filename,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "asset": rows[index]["asset"],
                "timestamp": rows[index]["timestamp"],
                "mode": rows[index]["mode"],
                "features": evidence,
                "expected_raw_alert": raw,
                "expected_debounced_alert": debounced,
            }
        )
    (DEST / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    generate()
