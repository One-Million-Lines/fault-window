import argparse
import sys
from pathlib import Path

from .backtest import backtest


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Backtest anomaly alerts on chronological industrial telemetry."
    )
    parser.add_argument("telemetry", type=Path)
    parser.add_argument("--incidents", type=Path, required=True)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        r = backtest(args.telemetry, args.incidents, args.policy, args.out)
        print(
            f"Raw episodes: {r['raw']['alert_count']}; debounced: {r['debounced']['alert_count']}; matched incidents: {r['debounced']['matched_incidents']}/{r['debounced']['incident_count']}"
        )
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"fault-window: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
