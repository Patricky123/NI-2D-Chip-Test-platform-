# Project file tree / 完整项目文件清单

V0.1 actual delivered files. Package `__init__.py` files are import markers. Future functionality is described in `docs/roadmap.md` instead of empty executable stubs.

```text
chip-test-platform/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   ├── bug.md
│   │   └── feature.md
│   ├── workflows/
│   │   └── tests.yml
│   └── pull_request_template.md
├── configs/
│   ├── example/
│   │   ├── device_info.csv
│   │   ├── instrument_switch_map.csv
│   │   ├── port_switch_map.csv
│   │   └── SIMULATED_ONLY.txt
│   ├── hardware/
│   │   └── README.md
│   └── README.md
├── data/
│   └── README.md
├── docs/
│   ├── architecture.md
│   ├── data_schema.md
│   ├── hardware_wiring.md
│   ├── known_issues.md
│   ├── migration_map.csv
│   ├── roadmap.md
│   ├── test_methods.md
│   └── validation.md
├── legacy/
│   ├── array test.py
│   └── README.md
├── outputs/
│   └── README.md
├── src/
│   └── chiptest/
│       ├── analysis/
│       │   ├── __init__.py
│       │   └── threshold.py
│       ├── app/
│       │   ├── __init__.py
│       │   └── cli.py
│       ├── chip/
│       │   ├── __init__.py
│       │   └── model.py
│       ├── hardware/
│       │   ├── drivers/
│       │   │   ├── __init__.py
│       │   │   ├── mock.py
│       │   │   └── ni.py
│       │   ├── __init__.py
│       │   ├── awg.py
│       │   ├── session_manager.py
│       │   ├── smu.py
│       │   └── switch_matrix.py
│       ├── measurements/
│       │   ├── __init__.py
│       │   ├── idvg.py
│       │   └── ispp.py
│       ├── operations/
│       │   ├── __init__.py
│       │   ├── pulse.py
│       │   └── sweep.py
│       ├── report/
│       │   ├── __init__.py
│       │   └── summary.py
│       ├── routing/
│       │   ├── __init__.py
│       │   ├── controller.py
│       │   ├── mapping.py
│       │   ├── resolver.py
│       │   └── validator.py
│       ├── storage/
│       │   ├── __init__.py
│       │   ├── csv_writer.py
│       │   └── run_context.py
│       ├── visualization/
│       │   ├── __init__.py
│       │   ├── idvg.py
│       │   └── ispp.py
│       ├── workflow/
│       │   ├── __init__.py
│       │   ├── runner.py
│       │   └── screening.py
│       ├── __init__.py
│       ├── __main__.py
│       ├── device.py
│       └── safety.py
├── tests/
│   ├── integration/
│   │   └── test_workflow.py
│   ├── unit/
│   │   ├── test_analysis.py
│   │   └── test_routing.py
│   └── conftest.py
├── .gitignore
├── AGENTS.md
├── CHANGELOG.md
├── CONTRIBUTING.md
├── main.py
├── PROJECT_TREE.md
├── pyproject.toml
└── README.md
```
