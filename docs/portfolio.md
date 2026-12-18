# Industrial AI engineering portfolio

Independent open-source tools for industrial computer vision, packaging verification, assembly quality, production data and machine-learning readiness. Each repository includes its own CLI, example data, a reproducible report and tests.

| Repository | Responsibility |
| --- | --- |
| [camera-shift-check](https://github.com/One-Million-Lines/camera-shift-check) | Verify health of a fixed inspection camera and reference target |
| [lot-code-check](https://github.com/One-Million-Lines/lot-code-check) | Compare visible label codes and barcode evidence with a work order |
| [assembly-before-cover](https://github.com/One-Million-Lines/assembly-before-cover) | Evaluate recipe-specific visible component presence and orientation |
| [fault-window](https://github.com/One-Million-Lines/fault-window) | Backtest chronological equipment anomaly alerts and lead time |
| [inspection-gate](https://github.com/One-Million-Lines/inspection-gate) | Evaluate inspection policy errors, review demand and timing |
| [part-trace-replay](https://github.com/One-Million-Lines/part-trace-replay) | Reconstruct part quality history with deterministic replay |
| [station-shadow](https://github.com/One-Million-Lines/station-shadow) | Assess model candidate regressions before release |

```mermaid
flowchart TD
  C[Camera Shift Check] --> V[Inspection capture]
  V --> A[Assembly Before Cover]
  V --> L[Lot Code Check]
  V --> I[Inspection Gate]
  V --> S[Station Shadow]
  T[Equipment telemetry] --> F[Fault Window]
  A --> P[Part Trace Replay]
  L --> P
  I --> P
  F --> P
```

These links describe potential integration points; the tools are independently runnable. Carry versioned inspection IDs, product/asset identifiers, station context and evidence references in integration adapters. Preserve separate proposed and final human-reviewed decisions. Track time, source and model/recipe versions as provenance.

Use the [ai-data-vision GitHub topic](https://github.com/topics/ai-data-vision) to discover the collection.

The included demonstrations use synthetic data and original generated images. Computational examples are reproducible offline. Factory-specific integration, operational validation and authorization are separate deployment responsibilities.
