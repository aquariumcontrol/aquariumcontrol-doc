==============================
Documentation Pipeline & Usage
==============================

AquariumControl uses **Central Sphinx Build over Distributed Component Docs**.
All Sphinx-Needs types, links,
and validation rules are defined in :doc:`/metamodel/index`.

Rationale
=========

* **Single-pass bidirectional links:** ``sys_req`` ↔ ``sw_req`` ↔ ``code_impl`` / ``test_case``
  links resolve natively inside one Sphinx environment without circular two-pass build orchestration.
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
   * Component-level specifications (``comp``, ``comp_arc``, ``sw_req``),
     component-specific developer/testing/release guides, and component-local
     images (``docs/images/``) live inside each component repository's ``docs/``
     directory — for example ``aquariumcontrol-core/docs/components.rst``,
     ``aquariumcontrol-core/docs/developer_guide.rst``, and
     ``aquariumcontrol-core/docs/requirements/*.rst``.
   * Each ``sw_req`` declares its expected trace coverage via Sphinx-Needs tags
     (``needs_impl``, ``needs_utest``, ``needs_itest``).

2. **Sync & source/test trace extraction** (``scripts/sync_components.py``):

   * Copies each onboarded component repository's ``docs/`` into the gitignored staging
     directory ``aquariumcontrol-doc/docs/_components/<component>/`` (currently
     ``aquariumcontrol-core``, ``aquariumcontrol-relayactuator``,
     ``aquariumcontrol-database``, ``aquariumcontrol-api``,
     ``aquariumcontrol-website``, ``aquariumcontrol-android``, and
     ``aquariumcontrol-ios``, located automatically as siblings in
     ``aquariumcontrol-workspace``, or via ``--core-dir``,
     ``--relayactuator-dir``, ``--database-dir``, ``--api-dir``,
     ``--website-dir``, ``--android-dir``, and ``--ios-dir``).
   * Scans ``aquariumcontrol-core/src/**/*.rs`` and ``tests/**/*.rs`` for Rust trace
     comments, ``aquariumcontrol-relayactuator/**/*.ino`` for C++/Arduino comments,
     ``aquariumcontrol-api/*.php`` (excluding ``test*.php``) plus
     ``aquariumcontrol-api/tests/*.hurl`` for PHP & Hurl comments,
     ``aquariumcontrol-website/*.html`` for JavaScript comments,
     ``aquariumcontrol-android/**/src/**/*.kt`` for Kotlin/KMP implementation and
     JUnit test comments, and ``aquariumcontrol-ios/**/*.swift`` for Swift
     implementation and XCTest comments (``// [impl->SW_REQ__...]`` /
     ``// [utest->SW_REQ__...]``).
   * Resolves each tag to its function, class, struct, switch action, Hurl test
     suite, JS handler, or macro symbol, file path, line number, and clickable
     GitHub URL, grouping multiple tags on the same symbol/file into a single
     ``code_impl`` (``IMPL__core__*`` / ``IMPL__relayactuator__*`` /
     ``IMPL__api__*`` / ``IMPL__website__*`` / ``IMPL__android__*`` /
     ``IMPL__ios__*``) or ``test_case`` (``TC__core_utest__*`` /
     ``TC__core_itest__*`` / ``TC__api_itest__*`` / ``TC__android_utest__*`` /
     ``TC__ios_utest__*``) need.
   * Automatically ingests version-linked test runs recorded in each repository's
     ``docs/test_results/latest.json`` (written by
     ``scripts/record_test_results.py`` — see :doc:`test_recording`), plus
     optional CLI overrides (``--junit-xml``, ``--relayactuator-junit-xml``,
     ``--api-junit-xml``, ``--android-junit-dir``, ``--ios-xcresult-json``),
     populating live ``passed`` / ``failed`` / ``skipped`` results and emitting
     ``VREP__*`` release verification reports and code-freshness status on the
     :doc:`/release_dashboard/index`.
   * Writes ``generated_traces.rst`` into each staged component directory.

3. **Central Sphinx build, rustdoc bundling & validation** (``make html`` / ``make strict``):

   * Renders ``metamodel/metamodel.dot`` to SVG/PNG and copies it to ``docs/_assets/metamodel/``.
   * Runs ``scripts/sync_components.py``, ``scripts/check_website_api_contract.py``,
     and ``scripts/check_android_api_contract.py`` (verifying that every REST API
     action called by ``aquariumcontrol-website`` and ``:shared``'s
     ``WebApiUrls.kt`` exists in ``aquariumcontrol-api/api.php``).
   * Runs ``sphinx-build``, computing live coverage percentages, gap tables, and
     traceability graphs on :doc:`/system/traceability` and exporting
     ``docs/_build/html/needs.json``.
   * Runs ``scripts/sync_rustdoc.py`` (``cargo doc --no-deps --document-private-items``
     in ``aquariumcontrol-core``) and bundles ``target/doc/`` into
     ``docs/_build/html/rustdoc/`` (linked from :doc:`/_components/core/rustdoc`).
   * Runs ``scripts/validate_metamodel.py`` against ``needs.json`` to enforce ID regexes,
     prohibited-word rules, link integrity, and all ``graph_checks`` defined in
     ``metamodel/metamodel.yaml``.

4. **Onboarding additional repositories:**

   * The remaining sibling repository (``debian``)
     plugs into the same pipeline by adding a ``docs/`` folder with ``components.rst``
     and ``requirements/*.rst``, registering a sync entry in
     ``scripts/sync_components.py``, and adding a checkout step in
     ``.github/workflows/docs.yml``.

Local Setup & Build Commands
============================

Prerequisites
-------------

* Python 3.11+ (``sudo apt install python3-venv`` on Ubuntu/Debian)
* Graphviz (``dot`` binary — e.g. ``brew install graphviz`` on macOS or ``sudo apt install graphviz`` on Ubuntu/Debian)
* PlantUML (``plantuml`` binary + JRE — e.g. ``brew install plantuml`` on macOS or ``sudo apt install plantuml`` on Ubuntu/Debian) for architecture views (``.. uml::`` / ``.. needuml::``)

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

   # Enrich test_case entries with live pass/fail results from JUnit XML reports
   make strict JUNIT_XML=../aquariumcontrol-core/target/nextest/default/junit.xml API_JUNIT_XML=../aquariumcontrol-api/junit.xml

   # Override paths to sibling component repositories
   make html CORE_DIR=/path/to/aquariumcontrol-core RELAYACTUATOR_DIR=/path/to/aquariumcontrol-relayactuator

   # Fast Sphinx-only rebuild skipping cargo doc invocation (reuses existing target/doc)
   make html BUILD_RUSTDOC=0

   # Individual pipeline steps
   make metamodel-diagram  # Render metamodel/metamodel.dot -> SVG & PNG
   make sync-components    # Copy component docs & extract Rust/Arduino/PHP/Hurl/JS/Kotlin/Swift traces
   make req-trace-diagram  # Render Graphviz SVG linking Features, System & Software Reqs
   make check-website-api  # Verify website API actions match aquariumcontrol-api/api.php
   make check-android-api  # Verify Android/KMP WebApiUrls.kt actions match api.php
   make rustdoc            # Build cargo doc and bundle into docs/_build/html/rustdoc/
   make validate           # Validate docs/_build/html/needs.json against metamodel.yaml
   make clean              # Remove docs/_build/ and staged docs/_components/

Generated Outputs
-----------------

* **HTML documentation:** ``docs/_build/html/index.html``
* **Release Dashboard:** ``docs/_build/html/release_dashboard/index.html``
* **Bundled Rust API docs (rustdoc):** ``docs/_build/html/rustdoc/aquarium_control/index.html``
* **Traceability & gap analysis:** ``docs/_build/html/system/traceability.html``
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

GitHub Actions CI
=================

``.github/workflows/docs.yml`` checks out ``aquariumcontrol-doc``,
``aquariumcontrol-core``, ``aquariumcontrol-relayactuator``,
``aquariumcontrol-database``, ``aquariumcontrol-api``,
``aquariumcontrol-website``, ``aquariumcontrol-android``, and
``aquariumcontrol-ios``, installs Graphviz,
PlantUML, Rust (for ``cargo doc``), and ``requirements.txt``, and runs
``make strict`` on every push and pull request targeting ``main``.
