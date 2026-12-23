# AquariumControl Documentation (`aquariumcontrol-doc`)

Central Sphinx + Sphinx-Needs documentation hub for the **AquariumControl** system.

## Contents

- `metamodel/` — S-CORE-inspired Sphinx-Needs metamodel definition (`metamodel.yaml`, `metamodel-schema.json`) and Graphviz diagram (`metamodel.dot`, `metamodel.svg`, `metamodel.png`).
- `docs/metamodel/` — Metamodel reference, requirement-level distribution strategy, and non-Bazel multi-repo tracing guide.
- `docs/system/` — Level-1 system engineering artifacts owned centrally (`hazard`, `feat`, `sys_req`, `sys_arc`).
- `docs/hardware/` — Hardware cabinet, sensors, actuators, Controllino relay control, and hardware watchdog documentation.
- `docs/operations/` — Debian/Raspberry Pi OS deployment, `systemd` setup, MariaDB database, commissioning, and dynamic webpage guides.
- `docs/development/` — Development environment, release procedures, and component-level documentation migrated from MediaWiki.

## Local Build (macOS / Linux)

Requires Python 3.11+ and Graphviz (`dot`).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Render metamodel diagram + build HTML documentation + export needs.json
make html

# Strict build (treat warnings as errors)
sphinx-build -W -E -b html docs docs/_build/html
```

The generated site is written to `docs/_build/html/index.html` and the exported Sphinx-Needs index to `docs/_build/html/needs.json`.
