"""Fit robust mode-specific anomaly baselines and backtest chronological alert episodes."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median

from .chart import timelines
from .common import (
    digest,
    metric,
    number,
    read_csv,
    read_json,
    report,
    table,
    write_json,
)


def time(value: str) -> datetime:
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("timestamp requires an explicit timezone offset")
    return result.astimezone(timezone.utc)


@dataclass(frozen=True)
class Config:
    features: dict[str, float]
    min_train: int
    threshold: float
    consecutive: int
    clear_after: int
    max_gap_seconds: float
    warning_seconds: float

    @classmethod
    def load(cls, policy: dict) -> Config:
        floors = {k: number(v, k, 1e-12) for k, v in policy["scale_floors"].items()}
        if not floors or any(
            k in {"timestamp", "asset", "mode", "split"} for k in floors
        ):
            raise ValueError("need distinct feature names")
        integers = {}
        for key in ("min_train", "consecutive", "clear_after"):
            n = number(policy[key], key, 1)
            if not n.is_integer():
                raise ValueError(f"{key} must be an integer")
            integers[key] = int(n)
        return cls(
            floors,
            **integers,
            threshold=number(policy["threshold"], "threshold", 0.001),
            max_gap_seconds=number(policy["max_gap_seconds"], "max_gap_seconds", 0.001),
            warning_seconds=number(policy["warning_seconds"], "warning_seconds", 0),
        )


def ingest(path: Path, config: Config) -> list[dict]:
    raw = read_csv(path)
    required = {"timestamp", "asset", "mode", "split", *config.features}
    if not raw or required - raw[0].keys():
        raise ValueError("telemetry is missing required columns")
    seen = set()
    rows = []
    for row in raw:
        stamp = time(row["timestamp"])
        asset, mode, split = row["asset"], row["mode"], row["split"]
        if not asset or not mode or split not in ("train", "test"):
            raise ValueError("invalid asset, mode or split")
        key = (asset, stamp)
        if key in seen:
            raise ValueError("duplicate asset timestamp")
        seen.add(key)
        features = {}
        for feature in config.features:
            try:
                features[feature] = number(row[feature], feature, -float("inf"))
            except ValueError:
                if split == "train":
                    raise ValueError(f"invalid training {feature} for {asset}")
                features[feature] = None
        rows.append(
            {
                "timestamp": stamp,
                "asset": asset,
                "mode": mode,
                "split": split,
                "features": features,
            }
        )
    rows.sort(key=lambda r: (r["asset"], r["timestamp"]))
    for asset in {r["asset"] for r in rows}:
        train = [
            r["timestamp"]
            for r in rows
            if r["asset"] == asset and r["split"] == "train"
        ]
        test = [
            r["timestamp"] for r in rows if r["asset"] == asset and r["split"] == "test"
        ]
        if not train or not test or max(train) >= min(test):
            raise ValueError(
                f"{asset}: all training observations must precede test observations"
            )
    return rows


def fit(rows: list[dict], config: Config) -> dict:
    groups = defaultdict(list)
    for r in rows:
        if r["split"] == "train":
            groups[(r["asset"], r["mode"])].append(r["features"])
    baselines = {}
    for key, group in sorted(groups.items()):
        if len(group) < config.min_train:
            continue
        stats = {}
        for feature, floor in config.features.items():
            values = [r[feature] for r in group]
            center = median(values)
            scale = max(1.4826 * median(abs(v - center) for v in values), floor)
            stats[feature] = {"median": center, "scale": scale}
        baselines[key] = {"count": len(group), "features": stats}
    return baselines


def score(rows: list[dict], models: dict, config: Config) -> list[dict]:
    predictions = []
    for r in rows:
        if r["split"] != "test":
            continue
        baseline = models.get((r["asset"], r["mode"]))
        contributions = {}
        if baseline and all(v is not None for v in r["features"].values()):
            for feature, v in r["features"].items():
                stats = baseline["features"][feature]
                contributions[feature] = abs(v - stats["median"]) / stats["scale"]
        maximum = max(contributions.values()) if contributions else None
        predictions.append(
            {
                "asset": r["asset"],
                "mode": r["mode"],
                "timestamp": r["timestamp"],
                "score": maximum,
                "contributions": contributions,
                "flag": maximum >= config.threshold if maximum is not None else None,
            }
        )
    return predictions


def episodes(
    predictions: list[dict], config: Config, consecutive: int, clear_after: int
) -> list:
    """An alert opens at the confirming observation; resets at gaps, unknowns or mode changes."""
    result = []
    by_asset = defaultdict(list)
    for r in predictions:
        by_asset[r["asset"]].append(r)
    for asset, rows in sorted(by_asset.items()):
        active = None
        streak = 0
        clear = 0
        previous = None

        def close():
            nonlocal active, clear
            if active is not None:
                result.append(active)
                active = None
            clear = 0

        for r in rows:
            stamp = r["timestamp"]
            if previous and (
                (stamp - previous["timestamp"]).total_seconds() > config.max_gap_seconds
                or r["mode"] != previous["mode"]
            ):
                close()
                streak = 0
            previous = r
            if r["flag"] is None:
                close()
                streak = 0
                continue
            if r["flag"]:
                streak += 1
                clear = 0
                if active is None and streak >= consecutive:
                    active = {
                        "asset": asset,
                        "mode": r["mode"],
                        "start": stamp,
                        "end": stamp,
                        "peak_score": r["score"],
                        "trigger_feature": max(
                            r["contributions"], key=r["contributions"].get
                        ),
                    }
                elif active is not None:
                    active["peak_score"] = max(active["peak_score"], r["score"])
            else:
                streak = 0
                clear += 1
            if active is not None:
                active["end"] = stamp
                if clear >= clear_after:
                    close()
        close()
    return result


def incident_data(path: Path, predictions: list[dict]) -> list:
    coverage = defaultdict(list)
    for p in predictions:
        coverage[p["asset"]].append(p["timestamp"])
    result = []
    seen = set()
    for row in read_csv(path):
        key = row["incident_id"]
        start, end = time(row["start"]), time(row["end"])
        asset = row["asset"]
        if not key or key in seen or end < start:
            raise ValueError("invalid or duplicate incident")
        if (
            asset not in coverage
            or start < min(coverage[asset])
            or end > max(coverage[asset])
        ):
            raise ValueError(f"{key}: incident outside test data range")
        seen.add(key)
        result.append({"incident_id": key, "asset": asset, "start": start, "end": end})
    return sorted(result, key=lambda r: (r["start"], r["incident_id"]))


def match(alerts: list, incidents: list, predictions: list, config: Config) -> dict:
    available = set(range(len(alerts)))
    matches = []
    for incident in incidents:
        earliest = incident["start"] - timedelta(seconds=config.warning_seconds)
        candidates = [
            i
            for i in available
            if alerts[i]["asset"] == incident["asset"]
            and earliest <= alerts[i]["start"] <= incident["end"]
        ]
        if candidates:
            i = min(candidates, key=lambda n: alerts[n]["start"])
            available.remove(i)
            alert = alerts[i]
            lead = (incident["start"] - alert["start"]).total_seconds()
            matches.append(
                {
                    "incident_id": incident["incident_id"],
                    "alert_index": i,
                    "lead_seconds": lead,
                    "outcome": "early" if lead > 0 else "during_incident",
                }
            )
        else:
            matches.append(
                {
                    "incident_id": incident["incident_id"],
                    "alert_index": None,
                    "lead_seconds": None,
                    "outcome": "missed",
                }
            )
    # Observed valid sample intervals, excluding long outages, unknown modes, and mode transitions.
    seconds = 0.0
    last = {}
    for row in predictions:
        previous = last.get(row["asset"])
        if (
            previous
            and row["flag"] is not None
            and previous["flag"] is not None
            and row["mode"] == previous["mode"]
        ):
            delta = (row["timestamp"] - previous["timestamp"]).total_seconds()
            if delta <= config.max_gap_seconds:
                seconds += delta
        last[row["asset"]] = row
    return {
        "alert_count": len(alerts),
        "incident_count": len(incidents),
        "matched_incidents": sum(m["alert_index"] is not None for m in matches),
        "early_incidents": sum(m["outcome"] == "early" for m in matches),
        "missed_incidents": sum(m["outcome"] == "missed" for m in matches),
        "unconfirmed_alerts": len(available),
        "scored_asset_hours": seconds / 3600,
        "unconfirmed_per_24_asset_hours": len(available) * 86400 / seconds
        if seconds
        else None,
        "matches": matches,
        "unconfirmed_alert_indices": sorted(available),
        "alerts": alerts,
    }


def serializable(item):
    if isinstance(item, datetime):
        return item.isoformat()
    if isinstance(item, dict):
        return {k: serializable(v) for k, v in item.items()}
    if isinstance(item, list):
        return [serializable(v) for v in item]
    return item


def backtest(
    telemetry: Path, incidents_path: Path, policy_path: Path, output: Path
) -> dict:
    policy = read_json(policy_path)
    config = Config.load(policy)
    rows = ingest(telemetry, config)
    models = fit(rows, config)
    predictions = score(rows, models, config)
    incidents = incident_data(incidents_path, predictions)
    raw_episodes = episodes(predictions, config, 1, 1)
    filtered = episodes(predictions, config, config.consecutive, config.clear_after)
    raw = match(raw_episodes, incidents, predictions, config)
    controlled = match(filtered, incidents, predictions, config)
    result = serializable(
        {
            "schema_version": 1,
            "inputs": {
                "telemetry": digest(telemetry),
                "incidents": digest(incidents_path),
                "policy": digest(policy_path),
            },
            "policy": policy,
            "models": [{"asset": a, "mode": m, **v} for (a, m), v in models.items()],
            "test_count": len(predictions),
            "unscored_count": sum(r["score"] is None for r in predictions),
            "raw": raw,
            "debounced": controlled,
            "incidents": incidents,
            "predictions": predictions,
        }
    )
    write_json(output / "backtest.json", result)
    body = (
        '<div class="metrics">'
        + metric("Raw alert episodes", raw["alert_count"])
        + metric("Debounced episodes", controlled["alert_count"])
        + metric(
            "Incidents matched",
            f"{controlled['matched_incidents']}/{controlled['incident_count']}",
        )
        + metric("Unscored observations", result["unscored_count"])
        + "</div>"
    )
    body += timelines(
        predictions, filtered, incidents, config.threshold, config.max_gap_seconds
    )
    body += "<h2>Alert policies</h2>" + table(
        ["Measure", "Raw", "Debounced"],
        [
            [k, raw[k], controlled[k]]
            for k in (
                "alert_count",
                "early_incidents",
                "matched_incidents",
                "missed_incidents",
                "unconfirmed_alerts",
                "scored_asset_hours",
                "unconfirmed_per_24_asset_hours",
            )
        ],
    )
    body += "<h2>Incident outcomes</h2>" + table(
        [
            "Incident",
            "Raw outcome",
            "Raw lead (s)",
            "Debounced outcome",
            "Debounced lead (s)",
        ],
        [
            [
                a["incident_id"],
                a["outcome"],
                a["lead_seconds"],
                b["outcome"],
                b["lead_seconds"],
            ]
            for a, b in zip(raw["matches"], controlled["matches"])
        ],
    )
    body += "<h2>Debounced alert episodes</h2>" + table(
        ["Asset", "Mode", "Start UTC", "End UTC", "Peak score", "Trigger feature"],
        [
            [
                a["asset"],
                a["mode"],
                a["start"].isoformat(),
                a["end"].isoformat(),
                round(a["peak_score"], 2),
                a["trigger_feature"],
            ]
            for a in filtered
        ],
    )
    body += "<p>Positive lead time precedes the reported incident. Unconfirmed alerts may represent undocumented faults. Alert episodes are correlated with known incidents by a time window, without causal attribution.</p>"
    report(
        output / "index.html",
        "Fault Window",
        "Equipment early-warning backtest",
        "Frozen robust baselines · chronological held-out telemetry",
        body,
    )
    return result
