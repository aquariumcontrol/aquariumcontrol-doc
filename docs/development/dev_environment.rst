.. Migrated from MediaWiki page: Setup_of_the_development_environment

====================================
Setup of the Development Environment
====================================

Major parts of the AquariumControl system can be developed, tested, and
simulated on a standard Linux workstation, a **Lima Linux VM on macOS**, or
natively on **macOS** without target Raspberry Pi hardware.

All repositories are hosted on GitHub under the ``aquariumcontrol``
organization. Follow :doc:`repositories` to clone the complete
workspace via ``aquariumcontrol-workspace`` (or individual repositories).

Platform Overview for ``aquariumcontrol-core``
==============================================

.. list-table::
   :header-rows: 1
   :widths: 22 30 48

   * - Environment
     - Test Coverage
     - Notes
   * - **Native Linux** (Debian / Ubuntu)
     - Full unit + integration suite (incl. POSIX MQ ``dispatch``)
     - Supports ``/dev/mqueue``, ``cargo-tarpaulin``, and ``prepare_release.sh``.
   * - **Lima on macOS** *(Recommended on Mac)*
     - Full unit + integration suite (incl. POSIX MQ ``dispatch``)
     - Lightweight Linux VM on Apple Silicon / Intel Macs with full Linux
       kernel parity and fast native Linux disk I/O for Cargo builds.
   * - **Native macOS**
     - Platform-independent unit + integration tests
     - Fast local feedback loop, but Linux-only ``posixmq`` / ``/dev/mqueue``
       tests (``#[cfg(target_os = "linux")]``) are skipped.

Rust Core Development & Testing on Linux
========================================

Prerequisites & Toolchain
-------------------------

Install the native build dependencies, MariaDB, and Rust toolchain on
Debian/Ubuntu Linux:

.. code-block:: bash

   sudo apt update
   sudo apt install -y \
     build-essential curl git libssl-dev pkg-config libudev-dev \
     mariadb-server mariadb-client

   curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
   source "$HOME/.cargo/env"
   rustc --version

As of December 2026, the verified Rust toolchain version is
``rustc 1.100.1 (20ddd0171 2026-11-25)``.

Building ``aquariumcontrol-core`` (Simulator / Host Mode)
---------------------------------------------------------

Inside ``aquariumcontrol-core``, a default Cargo build compiles all four binary
targets (``aquarium_control``, ``aquarium_client``, ``aquarium_commissioning``,
and ``aquarium_test_server``) without Raspberry Pi GPIO/SPI hardware
dependencies:

.. code-block:: bash

   cd aquariumcontrol-core
   cargo build

Check that API documentation builds cleanly (``aquariumcontrol-core`` enforces
``#![deny(missing_docs)]``):

.. code-block:: bash

   cargo doc --no-deps --document-private-items

Test Environment Setup (Linux)
------------------------------

Integration tests and local simulator runs require POSIX message queues, a
live-telemetry output folder, an initialized PID lock file, a dummy watchdog
file, and the MariaDB test databases:

.. code-block:: bash

   cd aquariumcontrol-core

   # Create all 6 POSIX message queues used by operation & parallel tests
   sudo bash scripts/create_mqueues.sh

   # Create a dummy watchdog log file for hosts without /dev/watchdog
   sudo bash scripts/create_temp_watchdog_file.sh

   # Create output directory and initialized PID lock file
   sudo mkdir -p /var/local/aquarium-ctrl
   sudo chown "$USER":"$USER" /var/local/aquarium-ctrl
   echo 0 | sudo tee /var/local/aquarium-ctrl.pid > /dev/null
   sudo chown "$USER":"$USER" /var/local/aquarium-ctrl.pid

``scripts/create_mqueues.sh`` creates six POSIX message queues
(``/dev/mqueue/aquarium_control.4UXp`` through ``.9UXp`` with ``o+rwx``
permissions): only ``.6UXp`` is used during normal production operation, while
the other five enable parallel integration test execution.

Start MariaDB and set up the dedicated test databases from
``aquariumcontrol-database`` (test databases are emptied and repopulated
programmatically before each test case so integration tests can run in
parallel; consider using a separate database account from production):

.. code-block:: bash

   sudo systemctl enable --now mariadb
   cd ../aquariumcontrol-database
   sudo mysql < create_databases.sql
   sudo bash import_databases.sh
   sudo mysql < grant_access_rights.sql

Ensure the database credentials configured in your ``aquariumcontrol-core``
test ``.toml`` files match the MariaDB account created above.

Running ``aquariumcontrol-core`` Tests on macOS
===============================================

Option A: Lima Linux VM on macOS (Recommended)
----------------------------------------------

Because macOS does not support Linux POSIX message queues (``/dev/mqueue``),
running a lightweight **Lima** Linux VM on macOS is the recommended way to run
the full Linux test suite, coverage tools, and Raspberry Pi cross-builds
(``scripts/prepare_release.sh`` with ``cargo-zigbuild``).

1. **Install Lima and create an Ubuntu VM** on macOS:

   .. code-block:: bash

      brew install lima
      limactl start --name=ubuntu24 template://ubuntu-24.04

2. **Open a shell inside the VM:**

   .. code-block:: bash

      limactl shell ubuntu24

3. **Clone the workspace on the VM's native Linux filesystem** (compiling Cargo
   artifacts inside the VM home directory avoids slow virtiofs/9p file-sync
   overhead across the macOS host mount):

   .. code-block:: bash

      git clone --recurse-submodules https://github.com/aquariumcontrol/aquariumcontrol-workspace.git ~/aquariumcontrol-workspace
      cd ~/aquariumcontrol-workspace

4. Follow the **Linux** toolchain, MariaDB, message-queue, and test-environment
   steps in the previous section inside the Lima shell, then run the full test
   suite with ``cargo nextest`` or ``cargo test`` (below).

.. tip::
   If you prefer editing source files on your macOS host while running tests in
   Lima, mount your workspace directory into Lima and redirect build artifacts
   to native VM storage via ``export CARGO_TARGET_DIR="$HOME/.cargo-target"``.

Option B: Native macOS
----------------------

You can also compile and run all platform-independent unit and integration
tests directly on macOS (without a VM).

1. **Install prerequisites on macOS:**

   .. code-block:: bash

      xcode-select --install
      brew install mariadb pkg-config openssl@3
      brew services start mariadb

      curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
      source "$HOME/.cargo/env"

2. **Prepare local test paths and MariaDB test databases:**

   .. code-block:: bash

      cd aquariumcontrol-core

      # Dummy watchdog file, live-telemetry directory, and initialized PID lock file
      sudo bash scripts/create_temp_watchdog_file.sh
      sudo mkdir -p /var/local/aquarium-ctrl
      sudo chown "$USER" /var/local/aquarium-ctrl
      echo 0 | sudo tee /var/local/aquarium-ctrl.pid > /dev/null
      sudo chown "$USER" /var/local/aquarium-ctrl.pid

   Import the test databases from ``aquariumcontrol-database`` into your local
   Homebrew MariaDB instance (see :doc:`/operations/sql_database`).

   .. note::
      Skip ``scripts/create_mqueues.sh`` on macOS — ``/dev/mqueue`` is
      Linux-specific, and all ``posixmq`` / ``dispatch`` IPC tests are gated
      with ``#[cfg(target_os = "linux")]``. Use **Lima** (Option A) whenever
      you modify IPC, signal handling, or release packaging.

3. **Run the native macOS test suite** using ``cargo nextest`` or
   ``cargo test`` (below).

Running Unit & Integration Tests
================================

All eight integration test targets in ``aquariumcontrol-core/Cargo.toml``
(``database``, ``food``, ``launch``, ``mineral``, ``sensors``, ``thermal``,
``watchmen``, and ``water``) declare ``required-features = ["test-utils"]``.
Omitting ``--features test-utils`` runs only library unit tests and silently
skips all integration suites.

Recommended: ``cargo nextest`` (Faster & Process-Isolated)
----------------------------------------------------------

`cargo-nextest <https://nexte.st/>`_ is strongly recommended over the default
``cargo test`` runner for ``aquariumcontrol-core``:

* **Significantly faster execution:** Schedules all 530+ unit and integration
  tests across CPU cores using dynamic work-stealing instead of per-binary
  barriers.
* **Per-test process isolation:** Each test executes in its own process,
  preventing global logger or static-state leakage between parallel tests.
* **Clearer diagnostics & JUnit XML export:** Reports per-test timings,
  retries, and structured JUnit XML that can be ingested directly by
  ``aquariumcontrol-doc`` (``make strict JUNIT_XML=...`` — see
  :doc:`documentation_pipeline`).

Install ``cargo-nextest`` once (on Linux, Lima, or macOS):

.. code-block:: bash

   cargo install cargo-nextest --locked

Run the test suite with ``cargo nextest``:

.. code-block:: bash

   cd aquariumcontrol-core

   # Fast unit tests only
   cargo nextest run

   # Full unit + integration test suite (recommended)
   cargo nextest run --features test-utils

   # Optional: run rustdoc doctests (nextest skips doctests by design)
   cargo test --doc --features test-utils

Standard Runner: ``cargo test``
-------------------------------

If ``cargo-nextest`` is not installed, you can run the built-in Cargo test
harness directly:

.. code-block:: bash

   cd aquariumcontrol-core

   # Unit tests only
   cargo test

   # Full unit + integration test suite
   cargo test --features test-utils

Starting a Simulation Run
=========================

You can run ``aquarium_control`` locally against the built-in TCP hardware
simulator (``aquarium_test_server``) without physical sensors or a Controllino
board.

1. Start the test server in a first terminal:

   .. code-block:: bash

      cd aquariumcontrol-core
      cargo run --bin aquarium_test_server

2. Start the control application in a second terminal with a simulator
   configuration file:

   .. code-block:: bash

      cd aquariumcontrol-core
      cargo run --bin aquarium_control -- config/aquarium_control_demo_server.toml

   Ensure that all ``use_simulator`` flags in the chosen ``.toml`` file
   (including ``[relay_manager]``) are set to ``true``, and on hosts without
   ``/dev/watchdog`` either set ``[watchdog] active = false`` or point
   ``watchdog_filename`` to ``/var/log/watchdog.log`` (created by
   ``scripts/create_temp_watchdog_file.sh``). Alternatively, copy and adapt the
   default ``config/aquarium_control.toml`` with all ``use_simulator`` options
   set to ``true``.

3. To avoid version-hash mismatch warnings or startup aborts against your local
   database, print the development binary's version and SHA-256 hash via
   ``cargo run --bin aquarium_control -- --version`` and insert them into the
   ``version`` table as documented in :doc:`/operations/sql_database`.

Other Component Development Environments
========================================

* **Rust Core Application:** Internal architecture, pre-commit hooks, Tokio
  diagnostics, code coverage, RAM profiling, and release script — see
  :doc:`/_components/core/developer_guide`.
* **Controllino Firmware:** Arduino IDE / AVR toolchain — see
  :doc:`/_components/relayactuator/firmware_build`.
* **PHP REST API:** Apache 2 / PHP 8.2 via Docker + Hurl test suite — see
  :doc:`/_components/api/developer_guide` and
  :doc:`/_components/api/verification`.
* **Dynamic Webpage:** Static HTML / Vue 3 + static API contract check — see
  :doc:`/_components/website/verification`.
* **Android & Shared KMP Module:** Android Studio / Gradle — see
  :doc:`/_components/android/developer_guide`,
  :doc:`/_components/android/shared_kmp`, and
  :doc:`/_components/android/verification`.
* **iOS Application:** Xcode / SwiftUI + ``PreviewSnapshots`` + release script — see
  :doc:`/_components/ios/verification` and :doc:`/_components/ios/release`.
* **Documentation Pipeline:** Python / Sphinx-Needs / Graphviz / PlantUML — see
  :doc:`documentation_pipeline`.
