==============================
Documentation Pipeline & Usage
==============================

AquariumControl uses **Option B: Central Sphinx Build over Distributed Component Docs**
rather than Bazel or per-repository Sphinx installations. All Sphinx-Needs types, links,
and validation rules are defined in :doc:`/metamodel/index`.

Why Option B?
=============

* **Single-pass bidirectional links:** ``sys_req`` ↔ ``sw_req`` ↔ ``code_impl`` / ``test_case``
  links resolve natively inside one Sphinx environment without circular ``needs.json``
  two-pass build orchestration.
* **Component repositories stay pure:** ``aquariumcontrol-core`` (Rust/Cargo),
  ``aquariumcontrol-android`` (Kotlin/Gradle), ``aquariumcontrol-ios`` (Swift/Xcode),
  ``aquariumcontrol-api`` (PHP), and ``aquariumcontrol-relayactuator`` (Arduino) do **not**
  need Python or Sphinx installed locally. They author plain Sphinx-Needs RST files under
  their own ``docs/`` directory alongside code so changes stay atomic in one commit.
* **One documentation toolchain:** Only ``aquariumcontrol-doc`` maintains a Python virtual
  environment, Sphinx-Needs configuration, and CI build workflow.

How the Pipeline Works
======================

1. **Author requirements alongside code:**

   * System-level items (``hazard``, ``feat``, ``sys_req``, ``sys_arc``) live in
     ``aquariumcontrol-doc/docs/system/``.
   * Component-level items (``comp``, ``sw_req``) live in each component repository's
     ``docs/`` directory — for example ``aquariumcontrol-core/docs/components.rst`` and
     ``aquariumcontrol-core/docs/requirements/*.rst``.
   * Each ``sw_req`` declares its expected trace coverage via Sphinx-Needs tags
     (``needs_impl``, ``needs_utest``, ``needs_itest``) and optionally records its
     ``:legacy_id: swreq~...~N`` for backwards-compatible Rust tag resolution.

2. **Sync & Rust trace extraction (``scripts/sync_components.py``):**

   * Copies each component repository's ``docs/`` into the gitignored staging directory
     ``aquariumcontrol-doc/docs/_components/<component>/`` (locating the sibling checkout
     automatically in ``aquariumcontrol-workspace``, or via ``AQUARIUMCONTROL_CORE_DIR`` /
     ``--core-dir`` in CI).
   * Scans ``aquariumcontrol-core/src/**/*.rs`` and ``tests/**/*.rs`` for trace comments:

     * Native Sphinx-Needs syntax: ``/// [impl->SW_REQ__watchmen__pet_watchdog]``,
       ``/// [utest->SW_REQ__...]``, ``/// [itest->SW_REQ__...]``
     * Legacy OpenFastTrace syntax: ``/// [impl->swreq~watchmen_pet_watchdog~1]``,
       ``/// [utest->swreq~...]``, ``/// [itest->swreq~...]`` (resolved automatically via
       each ``sw_req``'s ``:legacy_id:``)

   * Resolves each tag to its Rust function/macro symbol, file path, line number, and
     clickable GitHub URL, grouping multiple tags on the same function into a single
     ``code_impl`` (``IMPL__core__*``) or ``test_case`` (``TC__core_utest__*`` /
     ``TC__core_itest__*``) need.
   * Optionally ingests a JUnit XML report (``--junit-xml <path>``, e.g. from
     ``cargo nextest``) so each ``test_case`` records its live ``passed`` / ``failed`` /
     ``skipped`` result.
   * Writes ``docs/_components/core/generated_traces.rst``.

3. **Central Sphinx build & validation (``make html`` / ``make strict``):**

   * Renders ``metamodel/metamodel.dot`` to SVG/PNG and copies it to ``docs/_assets/metamodel/``.
   * Runs ``scripts/sync_components.py``.
   * Runs ``sphinx-build``, computing live coverage percentages, gap tables, and
     traceability graphs on :doc:`/system/traceability` and exporting
     ``docs/_build/html/needs.json``.
   * Runs ``scripts/validate_metamodel.py`` against ``needs.json`` to enforce ID regexes,
     prohibited-word rules, link integrity, and all ``graph_checks`` defined in
     ``metamodel/metamodel.yaml``.

4. **Onboarding additional repositories:**

   * Any sibling repository (``api``, ``database``, ``website``, ``android``, ``ios``,
     ``relayactuator``, ``debian``) plugs into the same pipeline by adding a ``docs/``
     folder with ``components.rst`` and ``requirements/*.rst``, registering a sync entry
     in ``scripts/sync_components.py``, and adding a checkout step in
     ``.github/workflows/docs.yml``.

Local Setup & Build Commands
============================

Prerequisites
-------------

* Python 3.11+
* Graphviz (``dot`` binary — e.g. ``brew install graphviz`` on macOS or ``sudo apt install graphviz`` on Ubuntu/Debian)

One-time virtual environment setup inside ``aquariumcontrol-doc``:

.. code-block:: bash

   cd aquariumcontrol-doc
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt

Common Make Targets
-------------------

The ``Makefile`` automatically uses ``.venv/bin/python`` and ``.venv/bin/sphinx-build``
when ``.venv`` exists, so activating the virtual environment is optional.

.. code-block:: bash

   # Standard build: render metamodel diagram, sync component docs & Rust traces,
   # build HTML + needs.json, and run metamodel validation
   make html

   # Strict build (CI equivalent): full clean rebuild treating all Sphinx warnings as errors
   make strict

   # Enrich test_case entries with live pass/fail results from cargo nextest JUnit XML
   make strict JUNIT_XML=../aquariumcontrol-core/target/nextest/default/junit.xml

   # Override the path to aquariumcontrol-core (default: ../aquariumcontrol-core)
   make html CORE_DIR=/path/to/aquariumcontrol-core

   # Individual pipeline steps
   make metamodel-diagram  # Render metamodel/metamodel.dot -> SVG & PNG
   make sync-components    # Copy component docs & extract Rust traces only
   make validate           # Validate docs/_build/html/needs.json against metamodel.yaml
   make clean              # Remove docs/_build/ and staged docs/_components/

Generated Outputs
-----------------

* **HTML documentation:** ``docs/_build/html/index.html``
* **Traceability dashboard:** ``docs/_build/html/system/traceability.html``
* **Exported Sphinx-Needs index:** ``docs/_build/html/needs.json``

Tagging Rust Code and Tests
===========================

In ``aquariumcontrol-core``, annotate implementation functions and tests with doc or line
comments directly above (or inside) the item:

.. code-block:: rust

   /// [impl->SW_REQ__watchmen__pet_watchdog]
   pub async fn write_heartbeat(&mut self) -> io::Result<()> { ... }

   /// [utest->SW_REQ__watchmen__pet_watchdog]
   #[test]
   fn test_write_heartbeat() { ... }

   /// [itest->SW_REQ__watchmen__pet_watchdog]
   #[tokio::test]
   async fn test_watchdog_execute_petting() { ... }

Legacy OpenFastTrace tags (``[impl->swreq~watchmen_pet_watchdog~1]``, ``[utest->...]``,
``[itest->...]``) remain fully supported as long as the corresponding ``sw_req`` declares
``:legacy_id:``.

GitHub Actions CI
=================

``.github/workflows/docs.yml`` checks out both ``aquariumcontrol-doc`` and
``aquariumcontrol-core``, installs Graphviz and ``requirements.txt``, and runs
``make strict CORE_DIR=../aquariumcontrol-core`` on every push and pull request targeting
``main``.
