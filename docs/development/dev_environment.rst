.. Migrated from MediaWiki page: Setup_of_the_development_environment

====================================
Setup of the Development Environment
====================================

Major parts of the AquariumControl system can be developed, tested, and
simulated on a standard Linux workstation, virtual machine (e.g. Lima Ubuntu),
or macOS host without target Raspberry Pi hardware.

All repositories are hosted on GitHub under the ``aquariumcontrol``
organization. Follow :doc:`/operations/repositories` to clone the complete
workspace via ``aquariumcontrol-workspace`` (or individual repositories).

Rust Core Development & Testing (Linux)
=======================================

Prerequisites & Toolchain
-------------------------

Install the native build dependencies and Rust toolchain on Debian/Ubuntu
Linux:

.. code-block:: bash

   sudo apt update
   sudo apt install -y build-essential curl git libssl-dev pkg-config libudev-dev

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

Test Environment Setup
----------------------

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

Set up the MariaDB test databases using the scripts in
``aquariumcontrol-database`` (``create_databases.sql``, ``import_databases.sh``,
``grant_access_rights.sql`` — see :doc:`/operations/sql_database`).

Running Unit & Integration Tests
--------------------------------

.. code-block:: bash

   cd aquariumcontrol-core

   # Fast unit tests only
   cargo test

   # Full unit + integration test suite (required for database/food/launch/mineral/sensors/thermal/watchmen/water tests)
   cargo test --features test-utils

Note that all eight integration test targets in ``Cargo.toml`` declare
``required-features = ["test-utils"]``; omitting ``--features test-utils``
skips them.

Starting a Simulation Run
-------------------------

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

3. To register the development binary hash in the local database (avoiding
   version-hash mismatch warnings or startup aborts):

   .. code-block:: bash

      cargo run --bin aquarium_control -- --version
      # Insert the printed Major, Minor, Build, and Hash into the lowercase `version` table:
      mysql -u aquarium -p aquarium -e "DELETE FROM version; INSERT INTO version (major, minor, build, hash) VALUES (<major>, <minor>, <build>, '<sha256_hash>');"

Other Component Development Environments
========================================

* **Controllino Firmware:** Arduino IDE / AVR toolchain — see
  :doc:`controllino_firmware`.
* **PHP REST API:** Apache 2 / PHP 8.2 via Docker + Hurl test suite — see
  :doc:`rest_api`.
* **Dynamic Webpage:** Static HTML / Vue 3 + static API contract check — see
  :doc:`/operations/dynamic_webpage`.
* **Android & Shared KMP Module:** Android Studio / Gradle — see
  :doc:`android_application` and :doc:`shared_kmp_module`.
* **iOS Application:** Xcode / SwiftUI + ``PreviewSnapshots`` — see
  :doc:`ios_application`.
* **Documentation Pipeline:** Python / Sphinx-Needs / Graphviz / PlantUML — see
  :doc:`documentation_pipeline`.
