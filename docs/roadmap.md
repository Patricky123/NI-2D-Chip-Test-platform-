# Roadmap

| Version | Milestone | Acceptance |
|---|---|---|
| V0.1 | Structural migration | Legacy method mapping, offline preflight, mock IDVG+ISPP, original CSV compatibility, docs; supervised real-hardware acceptance still pending |
| V0.2 | Standardized array platform | Typed chip/address/route models; compositional driver APIs; safety reviewed; configuration-driven recipe runner; separate data acquisition, analysis and storage; independently tested mock and real fixture |
| V0.3 | Chip-level memory function | Verified logical encoding, read/program/verify, array patterns, Vref sweep and RBER with valid denominator and bit-error maps |
| V0.4 | Reliability | Read/program disturb (aggressor/victim), endurance, retention, stress, validated aggregate analysis |
| V1.0 | Complete platform | GUI, batch management, publication-quality chip maps and plots, reporting, documented hardware qualification |

## Initial GitHub issues (create manually, or ask Codex for drafts)
1. Hardware acceptance blockers: SL bias, switch transitions, unselected WL, AWG timing and protection review. No physical execution in Codex.
2. Isolate vendor calls into SMU/Switch/AWG protocols and introduce explicit state/context.
3. Correct threshold extraction after defining reference cases, including zero V and no crossing.
4. Versioned data schema with append-only pre-ISPP data and explicit write failures; add chip and array identity.
5. Recipe loader and reproducible parameter snapshots, with validated limits.
6. Implement read/verify and encoding with approved measured reference data; then Vref and RBER.
