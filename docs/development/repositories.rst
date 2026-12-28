======================================
Repository Structure & Workspace Setup
======================================

AquariumControl is split into **eleven independent repositories** — one per
deployable runtime or client platform, physical hardware documentation and
schematics, the cross-repository E2E test harness, and the central
documentation hub — grouped together as Git submodules under the umbrella
repository
`aquariumcontrol-workspace <https://github.com/aquariumcontrol/aquariumcontrol-workspace>`_.

Using the umbrella workspace preserves the expected **sibling directory
layout**, which several cross-repository workflows rely on:

* ``aquariumcontrol-ios`` builds and embeds ``SharedAquariumControl.framework``
  directly from the sibling ``../aquariumcontrol-android`` repository (``:shared``
  KMP module).
* ``aquariumcontrol-doc`` syncs component ``docs/`` folders and extracts
  source/test traceability tags from sibling checkouts via
  ``scripts/sync_components.py`` (see :doc:`documentation_pipeline`).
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
   ├── aquariumcontrol-hardware/     # Physical hardware docs, photos & draw.io schematics
   ├── aquariumcontrol-e2e/          # Cross-repository E2E Docker Compose harness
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
     - :doc:`/operations/debian_package`
   * - ``aquariumcontrol-hardware``
     - RST / draw.io / SVG
     - Physical hardware documentation, control cabinet photographs, and
       editable electrical schematics (``schematics/*.drawio`` + SVG exports).
     - :doc:`/_components/hardware/index`
   * - ``aquariumcontrol-e2e``
     - Docker Compose / Bash / KMP JVM
     - Cross-repository Level-1 system E2E test harness orchestrating MariaDB,
       PHP REST API, and KMP ``:shared`` verification runs.
     - :doc:`e2e_testing`
   * - ``aquariumcontrol-doc``
     - Python / Sphinx-Needs
     - Central documentation hub aggregating system hazards, requirements,
       architecture views, component docs, rustdoc, and traceability checks.
     - :doc:`documentation_pipeline`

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
   git clone https://github.com/aquariumcontrol/aquariumcontrol-hardware.git
   git clone https://github.com/aquariumcontrol/aquariumcontrol-e2e.git
   git clone https://github.com/aquariumcontrol/aquariumcontrol-doc.git

.. _versioning-and-git-tagging:

Versioning & Git Tagging
========================

Every AquariumControl repository is versioned independently using **annotated
Semantic Versioning (SemVer) Git tags** of the form ``v<MAJOR>.<MINOR>.<PATCH>``
(matching the ``ver_report`` and requirement ``valid_from`` / ``valid_until``
format in ``metamodel/metamodel.yaml``).

Version Sources per Repository
------------------------------

.. list-table::
   :header-rows: 1
   :widths: 28 36 36

   * - Repository
     - Primary Version Source
     - Git Tag Convention
   * - ``aquariumcontrol-core``
     - ``Cargo.toml`` (``version = "X.Y.Z"``)
     - ``vX.Y.Z`` (created by ``scripts/prepare_release.sh``)
   * - ``aquariumcontrol-android``
     - ``app/build.gradle.kts`` (``versionName = "X.Y.Z"``)
     - ``vX.Y.Z`` matching ``versionName``
   * - ``aquariumcontrol-ios``
     - ``AquariumControl.xcodeproj/project.pbxproj`` (``MARKETING_VERSION``)
     - ``vX.Y.Z`` (e.g. ``1.1`` → ``v1.1.0``)
   * - ``aquariumcontrol-debian``
     - ``DEBIAN/control`` (``Version: X.Y.Z``)
     - ``vX.Y.Z`` matching ``Version``
   * - ``aquariumcontrol-relayactuator``, ``database``, ``api``, ``website``, ``hardware``, ``e2e``, ``doc``
     - Git tag only (no native manifest version)
     - ``vX.Y.Z`` (starting at ``v1.0.0``)

How Tags Integrate with Test Recording & Documentation
------------------------------------------------------

* When running ``aquariumcontrol-doc/scripts/record_test_results.py`` (see
  :doc:`test_recording`), repositories with a native manifest read their version
  from that manifest, while repositories without one automatically resolve
  their version via ``git describe --tags --abbrev=0`` and normalize it to
  ``vX.Y.Z``.
* The normalized tag becomes ``:release_version:`` and part of the need ID
  (``VREP__<repo>__vX_Y_Z``) displayed on the :doc:`/release_dashboard/index`.
* Avoid moving an existing tag once a release or package has been distributed;
  increment the patch/minor version instead.

Creating & Pushing a Release Tag
--------------------------------

1. Ensure all release changes and updated ``docs/test_results/latest.json``
   files are committed cleanly on ``main``.
2. Create an annotated tag matching the repository's version and push it:

   .. code-block:: bash

      git tag -a v1.0.0 -m "Release v1.0.0"
      git push origin v1.0.0

   For ``aquariumcontrol-core``, ``scripts/prepare_release.sh`` automates pre-flight
   checks, test execution, coverage archiving, and creating the annotated
   ``v<version>`` tag (:doc:`/_components/core/developer_guide`).
