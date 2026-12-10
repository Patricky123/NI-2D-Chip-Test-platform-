# Architecture / 平台架构

## Current implementation: V0.1 compatibility modularization

```mermaid
flowchart TD
  A[CLI / main.py] --> PConfig[parameters]
  A --> W[workflow.runner]
  W --> C[chip.model.ArrayTester]
  C --> M[routing.mapping]
  C --> R[routing.resolver]
  W --> V[routing.validator]
  W --> D[device.DeviceTester compatibility facade]
  D --> H[hardware session / SMU / switch / AWG]
  H --> I[drivers: NI or mock]
  D --> K[routing.controller]
  D --> O[operations: sweep / pulse]
  D --> T[measurements: IDVG / ISPP]
  D --> N[analysis: threshold]
  D --> S[storage: CSV / run context]
  D --> P[visualization / report]
  D --> X[safety checks and cleanup]
```

The compatibility facade assembles smaller classes via mixins to preserve original method bodies and the state shared by ISPP and plotting. This is an intentionally transitional design, not a fully independent hardware abstraction. Direct NI-style calls still exist in `routing/controller.py`, `operations/sweep.py`, `operations/pulse.py`, and `hardware/awg.py`. The `drivers` parameter injects either NI or mock API objects. `ArrayTester` similarly combines loader and resolver. All imports are side-effect free with respect to hardware; NI imports are explicit. `analysis.threshold.extract_threshold_voltage` supports offline calculation. Plotting/storage methods still use the compatibility context.

## Extension boundaries

| Change | Primary module |
|---|---|
| New chip address topology | chip/ + config mapping |
| New physical wiring | configs/hardware/ + routing/ |
| New instrument vendor | hardware/drivers/ + adapter interfaces |
| New read/program primitive | operations/ |
| New chip experiment | measurements/ |
| Metric or offline analysis | analysis/ |
| New plots or output format | visualization/ / storage/ |
| Experiment composition | workflow/ |

V0.2: replace shared mixin state with typed `ChipAddress`, `RoutePlan`, `TestContext`, and `MeasurementResult`; use explicit SMU/Switch/AWG protocols, decouple acquisition from persistence; separate physical route planning, bias policy and hardware execution. Preserve raw outputs with versioned schema. Add recipe runner. Chip/Array/Block/Page semantics depend on actual topology and readout capability; do not invent these.

## Dependency rule
Application -> workflow -> test methods -> operations -> hardware/driver. The CLI resolves experimental settings before handing them to the workflow. Chip and routing model resolve addresses independently; analysis/visualization/storage must be callable offline in future. Safety and configuration are cross-cutting. A future test should reuse select/bias/read/pulse/verify operations rather than make NI sessions directly.

See migration_map.csv for the original line ranges. `main()` is replaced by the CLI + runner + screening (legacy lines 1388–1520).
