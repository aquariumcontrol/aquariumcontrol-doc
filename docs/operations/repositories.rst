======================================
Repository Structure & Workspace Setup
======================================

AquariumControl is split into **nine independent repositories** — one per
deployable runtime or client platform plus the central documentation hub —
grouped together as Git submodules under the umbrella repository
`aquariumcontrol-workspace <https://github.com/aquariumcontrol/aquariumcontrol-workspace>`_.

Using the umbrella workspace preserves the expected **sibling directory
layout**, which several cross-repository workflows rely on:

* ``aquariumcontrol-ios`` builds and embeds ``SharedAquariumControl.framework``
  directly from the sibling ``../aquariumcontrol-android`` repository (``:shared``
  KMP module).
* ``aquariumcontrol-doc`` syncs component ``docs/`` folders and extracts
  source/test traceability tags from sibling checkouts via
  ``scripts/sync_components.py`` (see :doc:`/development/documentation_pipeline`).
* ``aquariumcontrol-core/scripts/prepare_release.sh`` invokes
  ``../aquariumcontrol-doc/Makefile`` during release preparation.

Workspace Directory Layout
==========================

.. code-block:: text

   aquariumcontrol-workspace/        # Umbrella repository (.gitmodules)
   ├── aquariumcontrol-core/         # Rust control daemon, CLI client & commissioning TUI
   ├── aquariumcontrol-relayactuator/# Arduino / Controllino MEGA relay firmware
   ├── aquariumcontrol-database/     # MariaDB schema DDL & event cleanup scripts
   ├── aquariumcontrol-api/          # PHP REST API (api.php) & Hurl test suite
   ├── aquariumcontrol-website/      # Static HTML / Vue 3 browser dashboard
   ├── aquariumcontrol-android/      # Android Compose app & shared KMP (:shared) module
   ├── aquariumcontrol-ios/          # Native SwiftUI iOS app (Git LFS for snapshots)
   ├── aquariumcontrol-debian/       # Debian .deb packaging & systemd unit assets
   └── aquariumcontrol-doc/          # Central Sphinx-Needs documentation hub

Repository Overview
===================

.. list-table::
   :header-rows: 1
   :widths: 24 16 40 20

   * - Repository
     - Technology
     - Role
     - Documentation
   * - ``aquariumcontrol-workspace``
     - Git submodules
     - Umbrella meta-repository pinning all nine component repositories in the
       standard sibling directory layout.
     - This page
   * - ``aquariumcontrol-core``
     - Rust / Cargo
     - Raspberry Pi real-time control daemon (``aquarium_control``), POSIX MQ
       shell client (``aquarium_client``), hardware commissioning TUI
       (``aquarium_commissioning``), and TCP hardware simulator.
     - :doc:`/_components/core/index`
   * - ``aquariumcontrol-relayactuator``
     - C++ / Arduino
     - Controllino MEGA relay controller firmware with USB serial protocol,
       3-minute silence failsafe, and 1-minute per-actuator runtime guard.
     - :doc:`/_components/relayactuator/index`
   * - ``aquariumcontrol-database``
     - MariaDB SQL / Bash
     - Database schema definitions, user setup, and automated time-series
       retention/cleanup SQL events.
     - :doc:`/_components/database/index`
   * - ``aquariumcontrol-api``
     - PHP / Apache / Hurl
     - Authenticated HTTPS/JSON REST API (``api.php``) bridging remote clients
       to RAM-disk live telemetry, MariaDB, and POSIX message queues, plus
       Hurl integration tests.
     - :doc:`/_components/api/index`
   * - ``aquariumcontrol-website``
     - HTML / Vue 3 / JS
     - Browser-executed single-page web interfaces for live telemetry,
       schedules, feeding, dosing, thermal, and refill control.
     - :doc:`/_components/website/index`
   * - ``aquariumcontrol-android``
     - Kotlin / Gradle / KMP
     - Multi-module Jetpack Compose Android application and the cross-platform
       ``:shared`` Kotlin Multiplatform library consumed by both Android and iOS.
     - :doc:`/_components/android/index`
   * - ``aquariumcontrol-ios``
     - Swift / SwiftUI / Xcode
     - Native iOS application consuming ``SharedAquariumControl.framework`` from
       ``../aquariumcontrol-android``, with ``XCTest`` snapshot references
       tracked in Git LFS.
     - :doc:`/_components/ios/index`
   * - ``aquariumcontrol-debian``
     - Bash / ``dpkg-deb``
     - Debian package build scripts, systemd service definitions, and
       Raspberry Pi installation assets.
     - :doc:`debian_package`
   * - ``aquariumcontrol-doc``
     - Python / Sphinx-Needs
     - Central documentation hub aggregating system hazards, requirements,
       architecture views, component docs, rustdoc, and traceability checks.
     - :doc:`/development/documentation_pipeline`

Cloning All Repositories
========================

Prerequisites
-------------

* **Git** (2.20+)
* **Git LFS** (optional, required if you plan to run the iOS snapshot test
  suite in ``aquariumcontrol-ios``):

.. code-block:: bash

   # macOS (Homebrew)
   brew install git-lfs
   git lfs install

   # Debian / Ubuntu
   sudo apt install git-lfs
   git lfs install

Option 1: Clone via the Umbrella Workspace (Recommended)
--------------------------------------------------------

Cloning ``aquariumcontrol-workspace`` with ``--recurse-submodules`` fetches the
umbrella repository and all nine component repositories in one step:

.. code-block:: bash

   git clone --recurse-submodules https://github.com/aquariumcontrol/aquariumcontrol-workspace.git
   cd aquariumcontrol-workspace

If you already cloned ``aquariumcontrol-workspace`` without
``--recurse-submodules``, or want to fetch newly added submodules (such as
``aquariumcontrol-doc``) after pulling:

.. code-block:: bash

   git pull
   git submodule sync --recursive
   git submodule update --init --recursive

.. tip::
   ``git submodule update`` checks out each submodule at its pinned commit in a
   detached ``HEAD`` state. When developing across repositories, switch
   submodules onto their tracking ``main`` branches before committing:

   .. code-block:: bash

      git submodule foreach 'git checkout main && git pull --ff-only'

Option 2: Clone Individual Repositories Manually
------------------------------------------------

If you only need a subset of repositories (for example, deploying only the
Raspberry Pi services or building documentation without the umbrella repo),
clone them side-by-side inside a shared workspace directory so relative paths
still resolve:

.. code-block:: bash

   mkdir -p aquariumcontrol-workspace && cd aquariumcontrol-workspace

   git clone https://github.com/aquariumcontrol/aquariumcontrol-core.git
   git clone https://github.com/aquariumcontrol/aquariumcontrol-relayactuator.git
   git clone https://github.com/aquariumcontrol/aquariumcontrol-database.git
   git clone https://github.com/aquariumcontrol/aquariumcontrol-api.git
   git clone https://github.com/aquariumcontrol/aquariumcontrol-website.git
   git clone https://github.com/aquariumcontrol/aquariumcontrol-android.git
   git clone https://github.com/aquariumcontrol/aquariumcontrol-ios.git
   git clone https://github.com/aquariumcontrol/aquariumcontrol-debian.git
   git clone https://github.com/aquariumcontrol/aquariumcontrol-doc.git
