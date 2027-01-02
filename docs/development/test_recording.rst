====================================
Recording & Reproducing Test Results
====================================

This guide describes how to execute each AquariumControl test suite
independently, automatically record version-linked test results via
``aquariumcontrol-doc/scripts/record_test_results.py``, and aggregate those
results into the central :doc:`/release_dashboard/index` and
:doc:`/system/traceability`.

For the overarching verification strategy, test pyramid, and hazard-to-test
mapping, see :doc:`/system/test_plan`.

How Version-Linked Result Recording Works
=========================================

Because the seven AquariumControl repositories use independent native
toolchains and are often tested on different hosts or schedules (Linux/Lima for
Rust Core, macOS for iOS, Docker for REST API, USB bench for Controllino),
each repository stores its latest recorded run in a compact, version-controlled
JSON file:

.. code-block:: text

   <repo>/docs/test_results/latest.json
   <repo>/docs/test_results/v<X.Y.Z>.json   # optional immutable snapshot (--snapshot)

When you invoke ``scripts/record_test_results.py`` after running a test suite,
it automatically records:

* **Tested version:** Read from the repository's native version source
  (``Cargo.toml`` for ``core``, ``app/build.gradle.kts`` for ``android``,
  ``project.pbxproj`` ``MARKETING_VERSION`` for ``ios``, or the latest
  ``vX.Y.Z`` Git tag with optional ``--version vX.Y.Z`` override — see
  :ref:`versioning-and-git-tagging`).
* **Exact Git provenance:** ``git_commit`` (``HEAD``), ``code_commit`` (latest
  commit touching non-``docs/`` files), and ``git_dirty`` (whether uncommitted
  code modifications existed during the run).
* **Environment & timestamp:** Execution host/OS/architecture, UTC timestamp,
  runner command, pass/fail/skip summary, optional coverage metrics, and
  per-test-case outcomes.

During ``make html`` / ``make strict`` in ``aquariumcontrol-doc``,
``scripts/sync_components.py`` automatically discovers every repository's
``docs/test_results/latest.json`` and:

#. Updates every auto-extracted and manual ``TC__*`` need's ``:result:``
   (``passed`` / ``failed`` / ``skipped``).
#. Emits a metamodel-validated ``ver_report`` (``VREP__<repo>__vX_Y_Z``) need
   linked to ``MOD__<repo>``.
#. Compares ``recorded.code_commit`` against the repository's current
   non-``docs/`` commit and displays live freshness (``Up to date``,
   ``Dirty tree at test time``, or ``Stale``) on the
   :doc:`/release_dashboard/index`.
   Editing documentation files alone does **not** mark code test results stale.

IDE Involvement Summary
=======================

**No IDE is required to run or record any automated test suite.** Every
automated suite executes headlessly via CLI:

.. list-table::
   :header-rows: 1
   :widths: 24 22 54

   * - Repository
     - IDE Required?
     - Notes
   * - ``aquariumcontrol-core``
     - No
     - Pure CLI (``cargo nextest`` / ``cargo test``; Linux/Lima for full suite)
   * - ``aquariumcontrol-relayactuator``
     - Flashing only (optional)
     - Tests run via ``pytest`` CLI; Arduino IDE is only used to flash firmware (replaceable by ``arduino-cli``)
   * - ``aquariumcontrol-database``
     - No
     - Pure CLI (MariaDB CLI + consumer suites / manual checklist)
   * - ``aquariumcontrol-api``
     - No
     - Pure CLI (Docker + MariaDB + ``hurl``)
   * - ``aquariumcontrol-website``
     - No
     - Python contract script + browser DevTools for manual smoke checklist
   * - ``aquariumcontrol-android``
     - Optional (AVD / diffs)
     - All builds, lint, JUnit, preview screenshots, and connected tests run via ``./gradlew`` CLI; Android Studio is only helpful to create the Pixel 5 AVD once or visually inspect screenshot diffs
   * - ``aquariumcontrol-ios``
     - Optional (signing / diffs)
     - Tests and ``.xcresult`` export run via ``xcodebuild`` + ``xcrun xcresulttool`` CLI; Xcode GUI is only needed for initial signing, simulator runtime downloads, or visual snapshot diff inspection

Complete Reproduction & Recording Commands
==========================================

All commands below assume the standard sibling workspace layout
(:doc:`repositories`) rooted at ``aquariumcontrol-workspace/``. Each repository
can be tested and recorded completely independently.

.. tip::

   Pass ``--snapshot`` to ``record_test_results.py`` during release preparation
   to also archive an immutable ``docs/test_results/v<X.Y.Z>.json`` snapshot
   alongside ``latest.json``.

1. ``aquariumcontrol-core`` (Rust Unit & Integration Suite)
-----------------------------------------------------------

Prerequisites: Linux or Lima Ubuntu VM with MariaDB test databases, RAM-disk
directories, PID files, and POSIX message queues configured
(:doc:`dev_environment`). ``.config/nextest.toml`` automatically writes JUnit
XML to ``target/nextest/default/junit.xml`` on every run.

.. code-block:: bash

   cd aquariumcontrol-core
   cargo nextest run --features test-utils

   cd ../aquariumcontrol-doc
   .venv/bin/python scripts/record_test_results.py \
     --repo core \
     --junit ../aquariumcontrol-core/target/nextest/default/junit.xml \
     --runner "cargo nextest run --features test-utils"
   # Optional: include coverage numbers when recording a release run:
   #   --tarpaulin-percent 54.48 --llvm-cov-percent 71.53 --snapshot

2. ``aquariumcontrol-relayactuator`` (Controllino HIL + Manual Bench)
---------------------------------------------------------------------

Prerequisites: CONTROLLINO MEGA connected via USB with **live pumps, feeder,
and heater physically disconnected** and ``aquarium_control`` stopped
(:doc:`/_components/relayactuator/verification`).

.. code-block:: bash

   cd aquariumcontrol-relayactuator
   python3 -m venv .venv
   .venv/bin/pip install -r tests/requirements.txt

   # Hardware-free protocol & safety-guard self-tests
   .venv/bin/pytest -m "not hil"

   # Full automated HIL suite (replace port with /dev/ttyACM0 on Raspberry Pi)
   .venv/bin/pytest --port=/dev/cu.usbmodem12401 --allow-actuation --junitxml=junit.xml

   # Record automated HIL JUnit results
   cd ../aquariumcontrol-doc
   .venv/bin/python scripts/record_test_results.py \
     --repo relayactuator \
     --junit ../aquariumcontrol-relayactuator/junit.xml \
     --environment "CONTROLLINO MEGA (/dev/cu.usbmodem12401)" \
     --runner "pytest --port=/dev/cu.usbmodem12401 --allow-actuation"

   # Optional: merge remaining manual hardware bench cases into latest.json
   .venv/bin/python scripts/record_test_results.py \
     --repo relayactuator \
     --manual \
     --merge \
     --runner "manual bench checklist"

3. ``aquariumcontrol-database`` (MariaDB Schema & Retention Events)
-------------------------------------------------------------------

Prerequisites: Local MariaDB running (:doc:`dev_environment` and
:doc:`/_components/database/verification`).

.. code-block:: bash

   # 1. Verify schema import and consumer compatibility
   cd aquariumcontrol-database
   sudo mysql < create_databases.sql
   sudo bash import_databases.sh
   sudo mysql < grant_access_rights.sql

   cd ../aquariumcontrol-core
   cargo nextest run --features test-utils --test database

   # 2. Record the 3 manual database verification cases (interactive prompts)
   cd ../aquariumcontrol-doc
   .venv/bin/python scripts/record_test_results.py \
     --repo database \
     --manual \
     --runner "manual MariaDB schema & event verification"

4. ``aquariumcontrol-api`` (PHP REST API Hurl Suite)
----------------------------------------------------

Prerequisites: Local MariaDB running, Docker available, and ``hurl`` installed
(:doc:`/_components/api/verification`).

.. code-block:: bash

   brew services start mariadb   # or: sudo systemctl start mariadb

   cd aquariumcontrol-api
   docker build -t aquarium-api .
   docker run --rm -d --name aquarium-api -p 8080:80 -v "$PWD":/var/www/html aquarium-api

   hurl --test --jobs 1 --variables-file tests/vars.env --report-junit junit.xml tests/*.hurl
   docker stop aquarium-api

   cd ../aquariumcontrol-doc
   .venv/bin/python scripts/record_test_results.py \
     --repo api \
     --junit ../aquariumcontrol-api/junit.xml \
     --environment "Docker php:8.2-apache + MariaDB" \
     --runner "hurl --test --jobs 1 --variables-file tests/vars.env tests/*.hurl"

5. ``aquariumcontrol-website`` (Static Contract Check + Browser Smoke Tests)
----------------------------------------------------------------------------

Prerequisites: Static contract check requires only Python 3; manual smoke tests
require a browser pointing at a local Docker API container or Raspberry Pi
(:doc:`/_components/website/verification`).

.. code-block:: bash

   # 1. Static Website-to-API contract check
   cd aquariumcontrol-doc
   make check-website-api

   # 2. Record manual browser smoke-test checklist results (interactive prompts)
   .venv/bin/python scripts/record_test_results.py \
     --repo website \
     --manual \
     --runner "make check-website-api + manual browser smoke checklist"

6. ``aquariumcontrol-android`` (Android App & ``:shared`` KMP)
--------------------------------------------------------------

Prerequisites: JDK + Android SDK. For ``connectedDebugAndroidTest``, the
Android emulator must be started up manually prior to execution (as of
January 2027, the project utilizes the **Pixel 5** emulator for instrumented
snapshot testing; see :doc:`/_components/android/verification`).

.. code-block:: bash

   cd aquariumcontrol-android
   ./gradlew lint
   ./gradlew testDebugUnitTest
   ./gradlew validateDebugScreenshotTest
   # Optional (with Pixel 5 emulator running):
   # ./gradlew connectedDebugAndroidTest

   # Static Mobile-to-API contract check + record Gradle JUnit XML reports
   cd ../aquariumcontrol-doc
   make check-android-api
   .venv/bin/python scripts/record_test_results.py \
     --repo android \
     --junit ../aquariumcontrol-android \
     --runner "./gradlew lint testDebugUnitTest validateDebugScreenshotTest"

7. ``aquariumcontrol-ios`` (SwiftUI Snapshot Suite)
---------------------------------------------------

Prerequisites: macOS with Xcode CLI tools, Git LFS checked out
(``git lfs pull``), and sibling ``../aquariumcontrol-android`` present
(:doc:`/_components/ios/verification`).

.. code-block:: bash

   cd aquariumcontrol-ios
   rm -rf TestResults.xcresult
   xcodebuild test \
     -project AquariumControl.xcodeproj \
     -scheme "AquariumControl" \
     -destination "platform=iOS Simulator,name=iPhone 17,OS=27.2" \
     -parallel-testing-enabled NO \
     -resultBundlePath TestResults.xcresult

   cd ../aquariumcontrol-doc
   .venv/bin/python scripts/record_test_results.py \
     --repo ios \
     --xcresult ../aquariumcontrol-ios/TestResults.xcresult \
     --environment "macOS Xcode iPhone 17 Simulator (iOS 27.2)" \
     --runner "xcodebuild test -scheme AquariumControl -destination 'platform=iOS Simulator,name=iPhone 17,OS=27.2' -parallel-testing-enabled NO"

8. ``aquariumcontrol-e2e`` (Cross-Repository System E2E Suite)
--------------------------------------------------------------

Prerequisites: Docker with Compose v2, JDK 21, and sibling checkouts of
``aquariumcontrol-core``, ``aquariumcontrol-database``, ``aquariumcontrol-api``,
and ``aquariumcontrol-android`` (:doc:`e2e_testing`).

.. code-block:: bash

   cd aquariumcontrol-e2e
   # Run both Phase 1 (Client <-> DB) and Phase 2 (Full Closed Loop with Core + Simulator)
   ./scripts/run_all.sh
   # Or run a single phase: ./scripts/run_phase1.sh  |  ./scripts/run_phase2.sh

   cd ../aquariumcontrol-doc
   .venv/bin/python scripts/record_test_results.py \
     --repo e2e \
     --junit ../aquariumcontrol-e2e/build/test-results \
     --environment "Docker MariaDB 11 + php:8.2-apache + aquarium_control/simulator + KMP JVM" \
     --runner "./scripts/run_all.sh"

9. Rebuild & Verify Central Documentation Dashboard
---------------------------------------------------

After recording results for one or more repositories (and committing each
updated ``<repo>/docs/test_results/latest.json``), rebuild the documentation to
refresh all ``TC__*`` statuses, ``VREP__*`` reports, and the freshness table on
the :doc:`/release_dashboard/index`:

.. code-block:: bash

   cd aquariumcontrol-doc
   make strict

Non-Interactive Manual Recording
================================

For scripted or repeatable manual test recording without interactive prompts,
pass repeated ``--set TC__<id>=<passed|failed|skipped>[:optional note]`` flags:

.. code-block:: bash

   .venv/bin/python scripts/record_test_results.py \
     --repo database \
     --manual \
     --set TC__database_manual__schema_definition=passed \
     --set TC__database_manual__version_table=passed \
     --set TC__database_manual__daily_retention_events=passed \
     --runner "manual MariaDB schema & event verification"
