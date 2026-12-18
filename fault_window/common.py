"""Small, dependency-free report and input primitives."""

from __future__ import annotations

import csv
import hashlib
import html
import json
import math
from pathlib import Path
from typing import Any


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(
            reader.fieldnames
        ):
            raise ValueError(f"{path}: missing or duplicate field names")
        rows = list(reader)
        if any(None in row or None in row.values() for row in rows):
            raise ValueError(f"{path}: inconsistent CSV row width")
        return rows


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def number(value: Any, name: str, low: float = 0, high: float = math.inf) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name}: expected a number")
    try:
        result = float(value)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"{name}: expected a number") from exc
    if not math.isfinite(result) or not low <= result <= high:
        raise ValueError(f"{name}: expected finite number in [{low}, {high}]")
    return result


def percentile(values: list[float], quantile: float) -> float | None:
    """Nearest-rank percentile, including observed minimum at q=0."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * quantile) - 1)]


def ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def text(value: Any) -> str:
    return html.escape(str(value), quote=True)


def table(headers: list[str], rows: list[list[Any]]) -> str:
    head = "".join(f"<th scope='col'>{text(h)}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{text(c)}</td>" for c in row) + "</tr>" for row in rows
    )
    return f"<div class='table-wrap'><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def metric(label: str, value: Any, detail: str = "") -> str:
    return f"<article><small>{text(label)}</small><strong>{text(value)}</strong><small>{text(detail)}</small></article>"


def report(path: Path, project: str, title: str, subtitle: str, body: str) -> None:
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{text(title)} | {text(project)}</title><style>
:root {{color-scheme:light dark;--ink:#142a2a;--muted:#516465;--surface:#fff;--bg:#f2f5f4;--line:#d7e2df;--accent:#146b60}}
@media(prefers-color-scheme:dark){{:root{{--ink:#e5f1ef;--muted:#b6cbc5;--surface:#162928;--bg:#0c1918;--line:#34514d;--accent:#85d7bd}}}}
*{{box-sizing:border-box}}body{{font:15px/1.55 system-ui,sans-serif;background:var(--bg);color:var(--ink);margin:0}}
header,main,footer{{max-width:1100px;margin:auto;padding:28px clamp(16px,4vw,40px)}}header{{padding-bottom:12px}}
.brand{{letter-spacing:.12em;font-size:12px;color:var(--accent);font-weight:700}}h1{{font-size:clamp(28px,5vw,42px);line-height:1.15;margin:14px 0}}
h2{{font-size:20px;margin:28px 0 10px}}p{{margin:6px 0 14px}}.muted,small,footer{{color:var(--muted)}}
.metrics{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}}article{{padding:16px;border:1px solid var(--line);background:var(--surface);border-radius:8px;display:flex;flex-direction:column;gap:5px}}
article strong{{font-size:27px;font-variant-numeric:tabular-nums}}.table-wrap{{overflow-x:auto;background:var(--surface);border:1px solid var(--line);border-radius:8px}}
table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}th,td{{padding:10px 12px;text-align:left;border-bottom:1px solid var(--line);overflow-wrap:anywhere}}th{{font-size:12px;color:var(--muted)}}tr:last-child td{{border-bottom:0}}
a{{color:var(--accent)}}code{{overflow-wrap:anywhere}}footer{{font-size:12px}}
</style></head><body><header><div class="brand">AI.DATA.VISION / {text(project.upper())}</div><h1>{text(title)}</h1><p class="muted">{text(subtitle)}</p></header>
<main>{body}</main><footer>Generated locally · Evidence and assumptions are included in the corresponding JSON report.</footer></body></html>"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page, encoding="utf-8")
