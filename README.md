# Fault Window

[![Tests](https://github.com/One-Million-Lines/fault-window/actions/workflows/ci.yml/badge.svg)](https://github.com/One-Million-Lines/fault-window/actions)

Industrial time-series ML · equipment early-warning evaluation · MIT · Python 3.10+

Compare equipment anomaly alert policies against chronological telemetry and reported incident windows. Measure warning lead time, missed reported incidents and unconfirmed alerts per observed asset time.

A noisy anomaly model may raise several alarms during a shift. An operator needs actionable early warnings with a manageable alert burden. Fault Window fits robust, operating-mode-specific normal baselines and compares raw episodes with a minimum-persistence rule.

## Quick start

```bash
python -m fault_window examples/telemetry.csv --incidents examples/incidents.csv --policy examples/policy.json --out output/demo
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
```

Open `output/demo/index.html` and inspect the JSON export for individual scores, feature deviations, matched incidents and alert timestamps.

[Example report](docs/example-report.html) · [Backtesting contract](docs/contract.md) · [Related projects](docs/portfolio.md)

## Fictional compressor scenario

The generated telemetry has 400 minute-level samples for a single compressor with loaded and idle operating modes. A frozen baseline is fitted on the first 200 normal observations. The remaining 200 comprise the test period with two simulated incident windows and six isolated spikes.

| Measure | Raw episodes | Three-consecutive-sample policy |
| --- | ---: | ---: |
| Alert episodes | 8 | 2 |
| Reported incidents matched | 2 | 2 |
| Unconfirmed episodes | 6 | 0 |
| Warning lead per incident | 8 minutes | 6 minutes |

The persistence policy suppresses isolated spikes at the cost of two minutes of warning time in this synthetic example. Real performance depends on event labels, mode-specific dynamics, sensor reliability and the configured warning horizon.

```mermaid
flowchart LR
  A[Normal training telemetry] --> B[Mode-wise median / MAD]
  C[Chronological test data] --> D[Robust anomaly scores]
  B --> D
  D --> E[Raw alerts]
  D --> F[Persistence and clearing]
  E --> G[Incident window backtest]
  F --> G
```

## Real telemetry

Export sensor readings with timestamp, asset, mode, split and feature columns. Provide a separate incident file with asset, incident_id, start and end timestamps. All training rows must precede the test period per asset. Both mode and asset identification matter; a normal idle signal can look anomalous during loaded operation.

The model uses each feature's median and scaled median absolute deviation with a configurable floor, then scores the maximum absolute standardized deviation. Test data never updates the fitted baseline. An untrained mode or missing test sensor produces an unscored observation, which interrupts alert persistence.

Use the score contributors as investigation evidence and correlate with engineering records. Unmatched alerts remain **unconfirmed**, since incomplete incident reporting can omit real failures. The output describes backtest associations, not causal findings or remaining useful life predictions.

## Integration

Link reported maintenance incidents and alert timestamps to production history via [Part Trace Replay](https://github.com/One-Million-Lines/part-trace-replay). Validate the chosen thresholds on historical calibration data, freeze them before the final holdout, and agree an operator alert process with maintenance teams.

## Compressor HMI snapshots

| Healthy loaded state | Confirmed warning |
| --- | --- |
| ![Healthy loaded state](examples/synthetic_images/healthy-loaded.png) | ![Confirmed warning](examples/synthetic_images/confirmed-warning.png) |

Five synthetic HMI images are rendered from exact timestamped CSV readings, including an intermittent spike, sustained warning, incident and idle state. The test verifies PNG digests, checks bar-fill pixels against the sensor values and compares each timestamp with computed raw and filtered alert episodes. The numerical telemetry remains the anomaly model input; the images are supporting evidence.

All images are deterministic, procedurally generated test fixtures with explicit expected results. They do not represent photographs of customer equipment. The images, manifest and generation script are committed to the repository.

```bash
python -m pip install -r requirements-test.txt
python -m fault_window examples/telemetry.csv --incidents examples/incidents.csv --policy examples/policy.json --out output/visual-evidence-backtest
python -m unittest discover -s tests -v
```

The source generator can be run with `python -m examples.generate_synthetic_images` from the repository root. Existing committed fixtures can be tested without regenerating them. See the manifest under `examples/synthetic_images/` for sample-level context and expected results.

## License

MIT. All bundled telemetry is fictional and generated using a fixed seed. See [LICENSE](LICENSE).
