================
System Test Plan
================

This System Test Plan defines the end-to-end verification strategy, applied
methodologies, test environments, tooling, hazard verification mapping, and
release quality gates across all AquariumControl repositories.

Component-specific execution commands, coverage procedures, limitations, and
traceable test case inventories live in each component's dedicated Test Plan
(``verification.rst``) under :doc:`/components/index`. For end-to-end
instructions on reproducing every test suite from the CLI and recording
version-linked test results into the traceability dashboard, see
:doc:`/development/test_recording`.

.. note::
   Phase 1 (KMP ``:shared`` ↔ PHP REST API ↔ MariaDB) and Phase 2 (full closed
   loop including ``aquarium_control``, ``aquarium_test_server``, and POSIX MQ
   IPC) Level-1 cross-repository system E2E test cases (``TC__sys__*``) are
   integrated below and documented in :doc:`/development/e2e_testing`. Live
   cross-level linkage statistics and per-component test status are aggregated
   on the :doc:`/release_dashboard/index`, with detailed gap tables and
   matrices on :doc:`traceability`.

Verification Architecture & V-Model
===================================

AquariumControl follows a **four-tier verification pyramid** aligned with its
two-level Sphinx-Needs V-model (:doc:`/metamodel/index`):

.. graphviz::
   :caption: AquariumControl verification pyramid mapped to system and component engineering levels.
   :align: center

   digraph verification_vmodel {
       rankdir=TB;
       splines=true;
       nodesep=0.45;
       ranksep=0.45;
       fontname="Helvetica";
       node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=10, margin="0.16,0.09"];
       edge [fontname="Helvetica", fontsize=9, color="#4A5568", arrowsize=0.8];

       subgraph cluster_left {
           label="Specification (Left Side of V)";
           style="rounded,filled";
           color="#93C5FD";
           fillcolor="#EFF6FF";

           haz [label="Operational Hazards & Features\n(HAZ__, FEAT__)", fillcolor="#FEE2E2", color="#DC2626"];
           sys [label="System Requirements & Interfaces\n(SYS_REQ__, SYS_ARC__, INT__)", fillcolor="#DBEAFE", color="#2563EB"];
           sw  [label="Component Specs & Software Reqs\n(MOD__, COMP__, COMP_ARC__, SW_REQ__)", fillcolor="#DCFCE7", color="#16A34A"];
           code [label="Implementation\n(IMPL__ across 7 repositories)", fillcolor="#F1F5F9", color="#475569"];

           haz -> sys -> sw -> code;
       }

       subgraph cluster_right {
           label="Verification (Right Side of V)";
           style="rounded,filled";
           color="#FCD34D";
           fillcolor="#FFFBEB";

           t4 [label="Tier 4: Manual Hardware Bench & UI Smoke\n(Controllino HIL, RPi Watchdog, Browser/DB Setup)", fillcolor="#FFEDD5", color="#EA580C"];
           t3 [label="Tier 3: System & Cross-Repo Contract Checks\n(TCP Simulator HIL, Website/Android API Contracts, CI)", fillcolor="#FEF3C7", color="#D97706"];
           t2 [label="Tier 2: Component Integration & UI Tests\n(Rust tests/, Hurl+Docker, Android Emulator/Screenshots)", fillcolor="#FEF9C3", color="#CA8A04"];
           t1 [label="Tier 1: Automated Unit & Snapshot Tests\n(Rust src/, Android/KMP JUnit, iOS XCTest Snapshots)", fillcolor="#ECFCCB", color="#65A30D"];

           t1 -> t2 -> t3 -> t4;
       }

       code -> t1 [style=dashed, label="verifies"];
       sw -> t1 [dir=back, style=dotted, color="#65A30D", label="utest"];
       sw -> t2 [dir=back, style=dotted, color="#CA8A04", label="itest"];
       sys -> t3 [dir=back, style=dotted, color="#D97706", label="contracts / HIL"];
       haz -> t4 [dir=back, style=dotted, color="#EA580C", label="bench / safety"];
   }

Cross-Repository Strategy & Tool Matrix
=======================================

Because AquariumControl spans seven native language ecosystems without a
monolithic build wrapper (:need:`ADR__005_central_sphinx_needs_no_bazel`), each
repository executes tests with its idiomatic toolchain and feeds trace
annotations (and optional JUnit XML results) into ``aquariumcontrol-doc``:

.. list-table::
   :header-rows: 1
   :widths: 17 17 28 24 14

   * - Repository
     - Test Levels
     - Applied Methodologies
     - Primary Tools & Frameworks
     - Component Test Plan
   * - ``aquariumcontrol-core``
     - Unit, Integration, HIL Simulator, Coverage & Heap Profiling
     - Isolated unit mocking, boundary/fault injection, multi-task Tokio/channel & MariaDB integration, POSIX MQ IPC tests, line coverage & heap leak analysis
     - ``cargo nextest``, ``cargo test``, ``cargo clippy``, ``cargo-tarpaulin``, ``cargo-llvm-cov``, ``heaptrack``, ``aquarium_test_server``
     - :doc:`/_components/core/verification`
   * - ``aquariumcontrol-relayactuator``
     - Automated HIL (``pytest``) + Manual Bench
     - Automated USB serial fault injection (corrupted XOR checksums, unknown command) and opt-in (``--allow-actuation``) 1-min runtime guard & 3-min silence watchdog HIL tests guarded against running ``aquarium_control``; manual bench verification for physical relay/LED outputs
     - ``pytest``, ``pyserial``, Arduino IDE, ``aquarium_commissioning``
     - :doc:`/_components/relayactuator/verification`
   * - ``aquariumcontrol-database``
     - Indirect Integration + Manual Verification
     - Schema & query contract verification via Core/API test suites; manual inspection of interactive setup script and MariaDB scheduled events
     - MariaDB CLI, Core & API test suites
     - :doc:`/_components/database/verification`
   * - ``aquariumcontrol-api``
     - HTTP Integration (Black-Box)
     - Deterministic DB reset per suite, Basic Auth & HTTP method negative testing, JSONPath schema & transactional CRUD assertions
     - `Hurl <https://hurl.dev>`_, Docker (``php:8.2-apache``), MariaDB, JUnit XML export
     - :doc:`/_components/api/verification`
   * - ``aquariumcontrol-website``
     - Static Contract Check + Manual Smoke
     - Zero-dependency static AST/regex action verification against ``api.php``; interactive browser walkthrough checklist
     - ``check_website_api_contract.py`` (CI), Browser DevTools
     - :doc:`/_components/website/verification`
   * - ``aquariumcontrol-android`` (incl. ``:shared`` KMP)
     - Static Lint, Unit, Static Contract Check, Preview Screenshots, Emulator UI
     - Repository & ViewModel mocking, coroutine flow assertions, light/dark & portrait/landscape visual regression, navigation callback UI tests, code coverage
     - ``./gradlew lint``, JUnit, ``MockK``, ``Turbine``, JaCoCo, Compose Preview Screenshot Test, Pixel 5 Emulator, ``check_android_api_contract.py``
     - :doc:`/_components/android/verification`
   * - ``aquariumcontrol-ios``
     - UI Snapshot Tests (via KMP Delegation)
     - Protocol-driven mock providers isolating SwiftUI views; light/dark pixel-diff regression against Git LFS baselines; domain logic verified in ``:shared``
     - ``xcodebuild test``, ``XCTest``, ``PreviewSnapshots``, ``SnapshotTesting``, Git LFS
     - :doc:`/_components/ios/verification`

Hazard-to-Verification Strategy Matrix
======================================

Safety-critical requirements mitigating the five operational hazards
(:doc:`hazards`) use defense-in-depth verification combining automated logic
tests with physical bench validation where hardware failsafes are involved:

.. list-table::
   :header-rows: 1
   :widths: 20 36 44

   * - Operational Hazard
     - Automated Verification (Software & Integration)
     - Simulator (HIL) & Hardware Bench Verification
   * - :need:`HAZ__water_overfill`
     - Rust unit & integration tests in ``aquariumcontrol-core`` (``tests/water.rs``, ``src/water/``) verify refill hysteresis, stuck-low/stuck-high detection, 1 h & 24 h volume/count limits, startup history recovery, and DB-failure inhibition.
     - **Simulator:** Closed-loop evaporation and sump-level simulation (``aquarium_test_server`` + active ``aquarium_control``) verifies refill triggering, hysteresis, and overfill limit latching.

       **Hardware Bench (Automated HIL):** Controllino ``pytest`` HIL test :need:`TC__relayactuator_itest__test_failsafe_timers_test_unsafe_state_timeout` verifies the independent 1-minute hardware cutoff on refill pump relay ``R4`` (and feeder ``R6``) even while host heartbeats continue.
   * - :need:`HAZ__thermal_runaway_heater`
     - Rust unit & integration tests in ``aquariumcontrol-core`` (``tests/thermal.rs``, ``src/thermal/``) verify :need:`SW_REQ__thermal__inhibit_heating_low_water` — inhibiting heater actuation whenever the stabilized tank level switch reports LOW or invalid.
     - **Simulator:** Closed-loop sump-level and thermal simulation with active ``aquarium_control`` verifies that dropping the simulated sump level inhibits the heater relay even when water temperature is below the heating threshold.

       **Hardware Bench:** Cannot be verified with ``aquarium_commissioning`` alone because the interlock requires ``aquarium_control`` to be running; commissioning (:doc:`/operations/commissioning`) verifies float-switch wiring/polarity, while end-to-end hardware verification requires running ``aquarium_control`` with the float switch manually lowered.
   * - :need:`HAZ__overheating`
     - Rust unit & integration tests verify Atlas Scientific OEM signed ``i32`` decoding, pre-mutex range validation (rejecting out-of-range spikes), DS18B20 bounds/CRC rejection, heating switch-off thresholds, and ventilation cooling control.
     - **Simulator:** Closed-loop thermal simulation with active ``aquarium_control`` verifies that rising simulated water temperature switches off the heater and engages surface ventilation cooling.

       **Hardware Bench:** Sensor calibration and physical heater/ventilation relay polarity are verified via ``aquarium_commissioning`` (:doc:`/operations/commissioning`).
   * - :need:`HAZ__excessive_evaporation`
     - Rust unit & integration tests in ``aquariumcontrol-core`` (``tests/thermal.rs``, ``src/thermal/``) verify :need:`SW_REQ__thermal__distinct_interval_check` — confirming that heating and ventilation target temperature windows are disjoint on startup and aborting startup if they overlap.
     - **Simulator:** Starting ``aquarium_control`` in simulator mode against a test database with overlapping ``heating_set_vals`` and ``ventilation_set_vals`` rows verifies that startup aborts cleanly before actuators activate.

       **Scope note:** Client UIs (Android/KMP ``SetValsSanityCheckResult`` and ``aquariumcontrol-website``) only enforce valid bounds and minimum hysteresis within each individual domain; they do **not** check cross-window overlap between heating and ventilation (enforced solely by ``aquariumcontrol-core``).
   * - :need:`HAZ__controller_hang_relay_stuck`
     - Rust unit & integration tests verify periodic Controllino ``'H'`` heartbeat transmission, ``RelayManager`` checksum retry/flush, and ``/dev/watchdog`` petting + clean ``'V'`` deactivation on ``SIGTERM``.
     - **Simulator:** Not applicable for autonomous hardware timers (the TCP simulator's ``ControllinoEmulator`` does not emulate the AVR silence watchdog or Linux ``/dev/watchdog`` reboots).

       **Hardware Bench:** Manual Controllino bench test :need:`TC__relayactuator_manual__safe_default_init` (staggered safe defaults), automated ``pytest`` HIL test :need:`TC__relayactuator_itest__test_failsafe_timers_test_silence_watchdog` (>3-minute heartbeat hold & 3-minute silence fallback), plus a physical Raspberry Pi ``/dev/watchdog`` stall/reboot test.
   * - :need:`HAZ__feed_prolonged_pump_pause`
     - Rust unit & integration tests in ``aquariumcontrol-core`` (``src/food/food_injection.rs``, ``src/food/feed.rs``, ``tests/food/test_food_injection.rs``) verify :need:`SW_REQ__food__max_profile_duration` — aborting feed profile execution when elapsed duration exceeds ``max_feed_profile_duration`` (default 1800 s), restoring all pumps ON and feeder OFF, logging ``aborted = true``, and continuing normal scheduling.
     - **Simulator / HIL:** Executing a feed profile exceeding ``max_feed_profile_duration`` against ``aquarium_test_server`` verifies early termination and guaranteed pump restoration.
   * - :need:`HAZ__overfeeding_water_chemistry`
     - Rust unit & integration tests in ``aquariumcontrol-core`` (``src/food/food_injection.rs``, ``src/food/feed.rs``, ``tests/food/test_food_injection.rs``) verify :need:`SW_REQ__food__max_feeder_on_time` — aborting feed profile execution when cumulative feeder on-time exceeds ``max_feeder_on_time`` (default 300 s), switching the feeder OFF, restoring all pumps ON, and logging actual elapsed feeder runtime with ``aborted = true``.
     - **Hardware Bench (Automated HIL):** Independent Controllino ``pytest`` HIL test :need:`TC__relayactuator_itest__test_failsafe_timers_test_unsafe_state_timeout` additionally verifies the 1-minute hardware cutoff on feeder relay ``R6``.

Test Environments & Execution Modes
===================================

Environment provisioning steps are maintained centrally in
:doc:`/development/dev_environment`. Five execution environments are used
across the project:

#. **Native Linux / Lima Ubuntu VM on macOS (Full Core Parity):** Supports the
   entire ``aquariumcontrol-core`` unit and integration suite including Linux
   POSIX message queues (``/dev/mqueue/aquarium_control.4UXp``–``.9UXp``),
   ``cargo-tarpaulin``, ``cargo-llvm-cov``, and ``scripts/prepare_release.sh``.
#. **Native macOS (Fast Local Feedback & iOS):** Supports platform-independent
   Rust core tests (skipping ``#[cfg(target_os = "linux")]`` IPC tests),
   Android/KMP Gradle tests, iOS ``xcodebuild`` snapshot tests, and Sphinx doc
   builds.
#. **Local Docker + MariaDB (REST API Testing):** Runs ``aquariumcontrol-api``
   in a ``php:8.2-apache`` container against local MariaDB so the 9-file Hurl
   suite executes deterministically with ``--jobs 1`` and per-file DB resets.
#. **Hardware-in-the-Loop TCP Simulator** (``aquarium_test_server``): Replaces
   physical sensors and Controllino relays with a local TCP simulator
   (:need:`INT__simulator_tcp`) to test full daemon startup, control loops,
   logging, and memory behavior without aquarium hardware.
#. **Raspberry Pi & Controllino Target Bench:** Physical Raspberry Pi 4 +
   CONTROLLINO MEGA + custom Atlas Scientific I2C carrier board + DS18B20/DHT22/float switch used
   for firmware flashing, hardware watchdog verification, and commissioning
   (:doc:`/operations/commissioning`).

Quality Gates & Release Criteria
================================

Verification is enforced at three checkpoints:

1. Pre-Commit (Developer Workstation)
-------------------------------------

* ``aquariumcontrol-core/.githooks/pre-commit`` blocks commits on conflict
  markers/whitespace issues, ``cargo fmt`` drift, ``cargo clippy -D warnings``
  across feature matrices, or failing pure unit tests (``cargo test --lib``).
* Static checks and unit tests in other repositories are run locally prior to
  pushing.

2. Continuous Integration (GitHub Actions)
------------------------------------------

Every push and pull request on ``aquariumcontrol-doc`` runs
``make strict`` across all seven onboarded component repositories
(``.github/workflows/docs.yml``), enforcing:

* **Zero Sphinx warnings or broken cross-references** (``sphinx-build -W -E``).
* **100% static API contract consistency** across both web and mobile clients
  (``make check-website-api`` and ``make check-android-api``).
* **100% metamodel & traceability validation** (``scripts/validate_metamodel.py``:
  valid IDs, zero prohibited words, 100% hazard mitigation, 100% ``sys_req``
  derivation, and 100% ``sw_req`` implementation/unit/integration trace
  coverage for tagged requirements).

3. Pre-Release & Live Deployment Gates
--------------------------------------

All repositories record version-linked test outcomes into
``<repo>/docs/test_results/latest.json`` via ``scripts/record_test_results.py``
(generating ``VREP__*`` verification reports and freshness checks on the
:doc:`/release_dashboard/index` — see :doc:`/development/test_recording` for
the complete command reference). Before tagging a release or deploying to the
live aquarium:

* **Core release gate** (``aquariumcontrol-core/scripts/prepare_release.sh``):
  Must pass all Linux test preconditions, the full ``cargo nextest run --features test-utils``
  suite, ``tarpaulin`` & ``llvm-cov`` coverage measurement, automated
  ``record_test_results.py --snapshot`` recording, Sphinx-Needs ``make strict``
  traceability archival, ARM64 cross-compilation, and release tagging.
* **REST API release gate:** All 9 Hurl suites (56 requests) pass sequentially
  (``--jobs 1``) with optional JUnit XML ingestion into ``aquariumcontrol-doc``
  (``make strict API_JUNIT_XML=...``).
* **Mobile release gates:** Android passes ``./gradlew lint``,
  ``testDebugUnitTest``, ``validateDebugScreenshotTest``, and
  ``connectedDebugAndroidTest``; iOS passes all 13 ``XCTest`` snapshot suites
  and ``scripts/prepare_release.sh`` archive verification.
* **Firmware & live hardware changes:** Execute the manual Controllino bench
  checklist (:doc:`/_components/relayactuator/verification`) and hardware
  commissioning checks (:doc:`/operations/commissioning`) before reconnecting
  live pumps and heaters.

Known Limitations & Accepted Risks
==================================

* **Platform-gated IPC tests on macOS:** Linux POSIX message queue tests
  (``dispatch``) are compiled out on macOS; full release verification therefore
  mandates Linux (native or Lima VM).
* **Physical failsafes require bench testing:** Autonomous Controllino timeouts
  (3-minute silence watchdog, 1-minute refill/feeder runtime cutoff) and
  Raspberry Pi ``/dev/watchdog`` kernel reboots cannot be proven purely in unit
  tests and are covered by manual bench verification cases.
* **Thin CLI/TUI binaries excluded from automated coverage:**
  ``aquarium_commissioning`` (interactive TUI), ``aquarium_client``, and
  ``aquarium_test_server`` report 0% automated line coverage and are verified
  through manual commissioning and integration runs.
* **Dynamic third-party UI libraries:** Android's ``:info`` screen
  (``LibrariesContainer``) is excluded from deterministic screenshot and
  instrumented tests; two ``:feed`` preview screenshot suites run in landscape
  mode only due to JVM heap limits.
* **Browser UI testing is smoke-tested manually:** Because
  ``aquariumcontrol-website`` is a zero-build thin Vue 3 client whose backend
  logic is exhaustively covered by Hurl and whose endpoints are checked
  statically by ``check_website_api_contract.py``, heavyweight browser
  automation (e.g. Playwright/Cypress) is intentionally omitted in favor of the
  manual browser smoke checklist.

Level-1 Cross-Repository System E2E Test Cases (``TC__sys__``)
==============================================================

Automated cross-repository end-to-end tests orchestrated by
``aquariumcontrol-e2e`` (Phase 1: KMP ``:shared`` JVM ↔ PHP REST API ↔ MariaDB;
Phase 2: full closed loop with ``aquarium_control``, ``aquarium_test_server``,
and live POSIX MQ IPC — see :doc:`/development/e2e_testing` for architecture
and execution commands).

.. needtable::
   :filter: type == 'test_case' and test_level == 'system'
   :columns: id; title; result; fully_verifies
   :style: table

Auto-Extracted System E2E Traces
--------------------------------

.. include:: /_components/system_e2e_traces.inc
