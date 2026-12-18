"""Portable, accessible anomaly timelines for the HTML report."""

from collections import defaultdict

from .common import text


def timelines(predictions, alerts, incidents, threshold, max_gap):
    by_asset = defaultdict(list)
    for row in predictions:
        by_asset[row["asset"]].append(row)
    charts = []
    for asset, rows in sorted(by_asset.items()):
        left, right, top, bottom = 58, 790, 22, 184
        start, end = rows[0]["timestamp"], rows[-1]["timestamp"]
        duration = max(1, (end - start).total_seconds())
        maximum = max(
            [threshold * 1.15] + [r["score"] for r in rows if r["score"] is not None]
        )

        def x(stamp, start=start, duration=duration, left=left, right=right):
            return left + (stamp - start).total_seconds() / duration * (right - left)

        def y(score, maximum=maximum, top=top, bottom=bottom):
            return bottom - score / maximum * (bottom - top)

        pieces = [
            f'<svg viewBox="0 0 820 225" role="img" aria-label="{text(asset)} anomaly scores, threshold, alert and incident windows" style="width:100%;height:auto;display:block;background:var(--surface);border:1px solid var(--line);border-radius:8px">'
        ]
        for series, items, fill in (
            ("Alert", alerts, "#cf8b32"),
            ("Incident", incidents, "#b14c4c"),
        ):
            for item in items:
                if item["asset"] != asset:
                    continue
                a, b = x(item["start"]), x(item["end"])
                pieces.append(
                    f'<rect x="{a:.2f}" y="{top}" width="{max(2, b - a):.2f}" height="{bottom - top}" fill="{fill}" opacity=".21"><title>{series}: {text(item["start"])} to {text(item["end"])}</title></rect>'
                )
        for value in (0, threshold, maximum):
            yy = y(value)
            pieces.append(
                f'<line x1="{left}" y1="{yy:.2f}" x2="{right}" y2="{yy:.2f}" stroke="currentColor" opacity=".35" stroke-dasharray="4 4"/><text x="{left - 7}" y="{yy + 4:.2f}" text-anchor="end" fill="currentColor" font-size="12">{value:.1f}</text>'
            )
        previous = None
        segments = []
        points = []
        for row in rows:
            stamp = row["timestamp"]
            if row["score"] is None or (
                previous
                and (
                    (stamp - previous["timestamp"]).total_seconds() > max_gap
                    or row["mode"] != previous["mode"]
                )
            ):
                if points:
                    segments.append(points)
                points = []
            if row["score"] is not None:
                points.append(f"{x(stamp):.2f},{y(row['score']):.2f}")
            previous = row
        if points:
            segments.append(points)
        for points in segments:
            if len(points) == 1:
                cx, cy = points[0].split(",")
                pieces.append(
                    f'<circle cx="{cx}" cy="{cy}" r="2" fill="var(--accent)"/>'
                )
            else:
                pieces.append(
                    f'<polyline points="{" ".join(points)}" fill="none" stroke="var(--accent)" stroke-width="1.8" stroke-linejoin="round"/>'
                )
        pieces.append(
            f'<text x="{left}" y="207" fill="currentColor" font-size="12">{text(start.strftime("%Y-%m-%d %H:%MZ"))}</text><text x="{right}" y="207" text-anchor="end" fill="currentColor" font-size="12">{text(end.strftime("%Y-%m-%d %H:%MZ"))}</text></svg>'
        )
        charts.append(f"<h3>{text(asset)}</h3>" + "".join(pieces))
    return (
        "<h2>Anomaly timeline</h2><p>Teal line = score. Dashed line at the configured score = threshold. Amber = alert episode. Red = reported incident.</p>"
        + "".join(charts)
    )
