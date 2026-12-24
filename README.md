# AquariumControl Documentation (`aquariumcontrol-doc`)

Central Sphinx + Sphinx-Needs documentation hub for the **AquariumControl** system (Option B: central Sphinx build over distributed component documentation, without Bazel).

## Contents

- `metamodel/` — S-CORE-inspired Sphinx-Needs metamodel definition (`metamodel.yaml`, `metamodel-schema.json`) and Graphviz diagram (`metamodel.dot`, `metamodel.svg`, `metamodel.png`).
- `scripts/` — `sync_components.py` (aggregates sibling component `docs/` and extracts Rust `[impl/utest/itest->...]` traces) and `validate_metamodel.py` (enforces metamodel regexes, prohibited words, and graph checks).
- `docs/metamodel/` — Metamodel reference, requirement-level distribution strategy, and Option B multi-repo tracing guide.
- `docs/system/` — Level-1 system engineering artifacts (`hazard`, `feat`, `sys_req`, `sys_arc`) and live traceability dashboard (`traceability.rst`).
- `docs/components/` — Aggregated Level-2 component requirements (`sw_req`, `comp`) and auto-extracted source/test traces (`code_impl`, `test_case`) synced from component repositories such as `aquariumcontrol-core`.
- `docs/hardware/` — Hardware cabinet, sensors, actuators, Controllino relay control, and hardware watchdog documentation.
- `docs/operations/` — Debian/Raspberry Pi OS deployment, `systemd` setup, MariaDB database, commissioning, and dynamic webpage guides.
- `docs/development/` — Development environment, release procedures, and component-level documentation migrated from MediaWiki.

## Local Build (macOS / Linux)

Requires Python 3.11+ and Graphviz (`dot`).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Render metamodel diagram + sync aquariumcontrol-core/docs & Rust traces + build HTML + validate
make html

# Strict build (treat all Sphinx warnings as errors)
make strict

# Optional: enrich test_case results with a cargo nextest JUnit XML report
make strict JUNIT_XML=../aquariumcontrol-core/target/nextest/default/junit.xml
```

The generated site is written to `docs/_build/html/index.html` and the exported Sphinx-Needs index to `docs/_build/html/needs.json`.
