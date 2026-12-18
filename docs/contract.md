# Telemetry and incident backtesting contract

Telemetry CSV requires timestamp, asset, mode, split and feature columns declared by scale_floors in the JSON policy. Timestamps require an ISO 8601 UTC offset. Each asset/timestamp is unique. The input is sorted chronologically per asset and the maximum training timestamp must be strictly earlier than the minimum test timestamp. Use training data verified as normal by a process owner.

Incident CSV contains unique incident_id, asset, start and end. Incident boundaries must be within the asset's test span. Alert matching uses incident windows and can miss an event because of inadequate data coverage.

## Policy fields

- scale_floors maps each feature to a positive scale in the feature's original units.
- min_train sets minimum samples per asset/mode baseline.
- threshold sets the maximum robust deviation score considered anomalous, inclusive.
- consecutive sets minimum consecutive flagged observations before opening an alert.
- clear_after sets consecutive normal observations needed to clear an alert.
- max_gap_seconds limits continuity between observations.
- warning_seconds permits matching an alert that starts up to that many seconds before incident start.

The baseline is median and max(1.4826 × MAD, scale floor). Per-feature scores are absolute deviation divided by the robust scale. Aggregate score is the maximum feature score. Multivariate interactions, sensor dependence and causal effects are outside this baseline.

## Episode and event matching

The raw policy groups consecutive anomalies with one observation needed to open and one normal observation to close. The debounced policy uses configured consecutive and clear_after. An episode starts at the confirming observation and is never backdated to the first anomalous observation. Both policies end and reset continuity at missing input, unknown modes or gaps exceeding the configured maximum, or operating-mode transitions. End timestamps are the last included observation, potentially a clearing observation.

Incidents are considered chronologically. Each incident can match the earliest available, as-yet-unmatched alert of that asset starting between incident start minus the warning horizon and incident end. Each alert matches at most one incident. Positive lead time equals incident start minus alert start; zero or negative results are during the incident. An alert starting before the warning horizon will remain unconfirmed for that incident even if active later. The matching policy is explicit and must be appropriate for the maintenance use case.

Unconfirmed alert rate uses observed *scored asset hours* aggregated across valid adjacent observations with no gap above the continuity limit and unchanged mode. This is coverage-weighted exposure, not necessarily actual machine uptime. Unknown observations and missed incident counts remain visible in the export.

The report gives JSON evidence with fitted parameters, per-time scores, contributors, incidents and both policies' episode records. File SHA-256 hashes support reproducibility. Exit 0 means execution succeeded; review backtest outcomes for operational suitability. Exit 2 indicates invalid input or runtime error.
