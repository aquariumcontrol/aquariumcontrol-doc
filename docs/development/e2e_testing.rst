=========================================
Cross-Repository End-to-End (E2E) Testing
=========================================

AquariumControl verifies multi-repository interactions through a dedicated
cross-repository E2E harness repository,
`aquariumcontrol-e2e <https://github.com/aquariumcontrol/aquariumcontrol-e2e>`_,
coupled with headless JVM test suites in the shared Kotlin Multiplatform
module (``aquariumcontrol-android/:shared``).

This bridges the gap between component-level tests and full system deployment,
providing Level-1 ``TC__sys__*`` verification against ``SYS_REQ__*``
requirements across both **Phase 1** (Client ↔ REST API ↔ Database) and
**Phase 2** (Full Closed Loop including ``aquarium_control``,
``aquarium_test_server``, and POSIX message queue IPC). See
:doc:`/system/test_plan` and :doc:`/release_dashboard/index` for system-wide
traceability and status.

Architecture & Scope
====================

Phase 1: Client-to-Database Closed Loop
-----------------------------------------------------

Phase 1 exercises the **exact production KMP networking, Basic Auth, DTO
serialization** (``kotlinx.serialization``), **domain mappers, and sanity
checks** shared by both Android and iOS against the live **PHP REST API**
(``aquariumcontrol-api``) and a fresh **MariaDB** instance initialized directly
from ``aquariumcontrol-database/aquarium.sql``:

.. graphviz::
   :caption: Phase 1 cross-repository E2E test topology (KMP :shared JVM ↔ PHP REST API ↔ MariaDB).
   :align: center

   digraph e2e_phase1 {
       rankdir=LR;
       splines=true;
       nodesep=0.45;
       ranksep=0.65;
       pad=0.2;
       fontname="Helvetica";
       node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=10, margin="0.14,0.09"];
       edge [fontname="Helvetica", fontsize=9, color="#334155", arrowsize=0.8];

       kmp [label="KMP :shared\n(:e2eTest)\nJVM + Ktor CIO", fillcolor="#DBEAFE", color="#2563EB"];

       subgraph cluster_docker {
           label="aquariumcontrol-e2e (docker-compose.phase1.yml)";
           style="rounded,dashed";
           color="#64748B";
           fillcolor="#F8FAFC";
           margin=14;

           api [label="Apache / PHP 8.2\naquariumcontrol-api/api.php\n127.0.0.1:18080", fillcolor="#DCFCE7", color="#16A34A"];
           db  [label="MariaDB 11\naquariumcontrol-database/\naquarium.sql", fillcolor="#EDE9FE", color="#7C3AED"];
           ram [label="RAM-Disk Fixture\n/var/local/aquarium-ctrl\n(read-only telemetry)", fillcolor="#FEF3C7", color="#D97706"];

           { rank=same; db; ram; }

           api -> db  [label="SQL (mysqli)"];
           api -> ram [dir=back, label="read"];
       }

       kmp -> api [label="HTTP +\nBasic Auth"];
   }

* **Why JVM instead of Android Emulator / iOS Simulator:** ``:shared`` already
  compiles a native ``jvm()`` target alongside Android and iOS. Adding
  ``ktor-client-cio`` strictly to ``jvmTest`` allows all production KMP
  ``Ktor*ApiService``, ``*Reader``, ``ScheduleRepositoryImpl``, and
  ``*SanityCheck`` classes to execute headlessly in ~14 seconds on macOS,
  Linux, and GitHub Actions CI without an emulator or Xcode.
* **Zero drift in component repos:** ``docker-compose.phase1.yml`` mounts
  ``../aquariumcontrol-database/aquarium.sql`` directly into MariaDB's init
  directory and mounts ``../aquariumcontrol-api/*.php`` read-only alongside an
  isolated ``docker/db_e2e.php`` database connection override and deterministic
  ``docker/ramdisk-fixture/`` telemetry files.

Phase 2: Full Closed Loop with Core & Simulator
-------------------------------------------------------------

Phase 2 adds a multi-stage Linux ``core`` container compiled directly from
``../aquariumcontrol-core`` (running ``aquarium_control`` in simulator mode
alongside ``aquarium_test_server`` on ``127.0.0.1:35000``) and connects it to
the live PHP REST API container over the real Linux kernel IPC and filesystem
interfaces:

.. graphviz::
   :caption: Phase 2 full closed-loop E2E topology across all four runtime repositories.
   :align: center

   digraph e2e_phase2 {
       rankdir=LR;
       splines=true;
       nodesep=0.45;
       ranksep=0.65;
       pad=0.2;
       fontname="Helvetica";
       node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=10, margin="0.14,0.09"];
       edge [fontname="Helvetica", fontsize=9, color="#334155", arrowsize=0.8];

       kmp [label="KMP :shared\n(:e2ePhase2Test)\nJVM + Ktor CIO", fillcolor="#DBEAFE", color="#2563EB"];

       subgraph cluster_docker {
           label="aquariumcontrol-e2e (docker-compose.phase2.yml)";
           style="rounded,dashed";
           color="#64748B";
           fillcolor="#F8FAFC";
           margin=14;

           api [label="Apache / PHP 8.2\napi.php + aquarium_client\n127.0.0.1:18081", fillcolor="#DCFCE7", color="#16A34A"];

           mq  [label="Shared POSIX MQ\n/dev/mqueue/aquarium_control.6UXp", fillcolor="#E0F2FE", color="#0284C7"];
           ram [label="Live RAM-Disk Volume\n/var/local/aquarium-ctrl", fillcolor="#FEF3C7", color="#D97706"];
           db  [label="MariaDB 11\naquarium.sql +\n02_seed_phase2_db.sql", fillcolor="#EDE9FE", color="#7C3AED"];

           { rank=same; mq; ram; db; }

           subgraph cluster_core {
               label="core container (ipc: shareable)";
               style="rounded";
               color="#EA580C";
               fillcolor="#FFF7ED";
               margin=12;

               core [label="aquarium_control\n(simulator mode)", fillcolor="#FFEDD5", color="#EA580C"];
               sim  [label="aquarium_test_server\n(TCP 127.0.0.1:35000)", fillcolor="#FEF9C3", color="#CA8A04"];

               core -> sim [dir=both, label="TCP HIL"];
           }

           api -> mq   [label="send"];
           mq  -> core [label="recv"];

           api -> ram  [dir=back, label="read"];
           ram -> core [dir=back, label="write"];

           api -> db   [label="SQL"];
           db  -> core [dir=back, label="SQL"];
       }

       kmp -> api [label="HTTP +\nBasic Auth"];
   }

Key mechanisms verified end-to-end in Phase 2:

* **Shared Linux POSIX Message Queue IPC:** The ``core`` service configures
  ``ipc: shareable`` and the ``api`` service joins ``ipc: "service:core"``,
  exposing the identical ``/dev/mqueue/aquarium_control.6UXp`` queue to Apache
  PHP. ``core_entrypoint.sh`` exports the compiled Linux ``aquarium_client``
  binary via a shared volume so ``api.php`` invokes the real CLI binary rather
  than its dev stub.
* **Live RAM-Disk Telemetry & MariaDB Recording:** ``aquarium_control`` polls
  simulated Atlas Scientific, DHT22, and tank-level-switch readings from
  ``aquarium_test_server``, writes live status files into the shared
  ``/var/local/aquarium-ctrl`` volume, and inserts IIR-filtered frames into
  MariaDB's ``data`` table every 2 seconds.
* **Closed-Loop Actuation & IPC:** Verifies remote refill ``stop``/``start``
  transitions (``ACTIVE`` → ``STOPPED`` → ``ACTIVE``), remote feed profile
  execution through POSIX MQ and TCP relays into ``feed_log``, remote Balling
  dosing profile execution through POSIX MQ and TCP peristaltic relays into
  ``balling_log``, closed-loop heating and ventilation setpoint reactions,
  heating schedule window inhibition, and the overlapping heating/ventilation
  startup abort guard (:need:`HAZ__excessive_evaporation`).

Repository & Test Layout
========================

.. code-block:: text

   aquariumcontrol-e2e/
   ├── docker-compose.phase1.yml          # Phase 1: MariaDB 11 + PHP 8.2 Apache (127.0.0.1:18080)
   ├── docker-compose.phase2.yml          # Phase 2: MariaDB 11 + Rust Core/Simulator + PHP API (127.0.0.1:18081)
   ├── docker/
   │   ├── Dockerfile.core                # Multi-stage rust:1-bookworm build of aquarium_control, test_server, client
   │   ├── Dockerfile.core.dockerignore   # Excludes target/, docs/, reports/ from build context
   │   ├── Dockerfile.api-phase2          # php:8.2-apache + mysqli + libudev1 for aquarium_client
   │   ├── core_entrypoint.sh             # Sets up /dev/mqueue, registers DB version hash, launches simulator + core
   │   ├── 02_seed_phase2_db.sql          # Deterministic Phase 2 MariaDB seed data
   │   ├── aquarium_control_e2e.toml      # Fast-polling simulator config (2s intervals, db_host=mariadb)
   │   ├── aquarium_control_test_server_e2e.toml  # Physics/simulator config (25.0 °C, high sump level)
   │   ├── aquarium_control_overlap_e2e.toml      # Overlapping thermal windows for startup-abort check
   │   ├── db_e2e.php                     # Isolated DB host override (DB_HOST=mariadb)
   │   └── ramdisk-fixture/               # Static telemetry files for Phase 1
   ├── scripts/
   │   ├── run_phase1.sh                  # Phase 1 one-command orchestrator (~25s, no Rust build)
   │   ├── run_phase2.sh                  # Phase 2 full closed-loop orchestrator (~1m15s cached)
   │   └── run_all.sh                     # Runs Phase 1 + Phase 2 and collects both JUnit XML reports
   ├── build/test-results/                # Exported Gradle JUnit XML reports (gitignored)
   └── docs/test_results/latest.json      # Version-linked recorded E2E run for aquariumcontrol-doc

   aquariumcontrol-android/shared/src/jvmTest/kotlin/com/laimburggasse/aquariumcontrol/e2e/
   ├── E2eTestEnvironment.kt              # Ktor CIO client, Basic Auth helper, DB reset & in-memory SessionManager
   ├── SystemE2eTest.kt                   # 10 Phase 1 tests annotated with // [stest->SYS_REQ__*]
   └── SystemE2ePhase2Test.kt             # 7 Phase 2 closed-loop tests annotated with // [stest->SYS_REQ__*]

.. note::
   Normal offline unit tests (``./gradlew :shared:jvmTest`` and
   ``./gradlew testDebugUnitTest``) automatically exclude ``**/e2e/**`` so
   developer unit test runs stay completely offline and fast.

Prerequisites
=============

* **Sibling workspace checkouts** (:doc:`repositories`):
  ``aquariumcontrol-e2e``, ``aquariumcontrol-core``, ``aquariumcontrol-android``,
  ``aquariumcontrol-api``, and ``aquariumcontrol-database`` located side by
  side.
* **Docker** with Compose v2 (``docker compose``).
* **JDK 21** (required by ``aquariumcontrol-android`` Gradle toolchain).

Running E2E Tests
=================

Run the complete combined suite (Phase 1 followed by Phase 2, collecting both
JUnit XML files in ``build/test-results/``):

.. code-block:: bash

   cd aquariumcontrol-e2e
   ./scripts/run_all.sh

Or execute either phase independently:

.. code-block:: bash

   # Phase 1 only (~25s, fast API/DB/KMP loop, no Rust Docker build)
   ./scripts/run_phase1.sh

   # Phase 2 only (full closed loop with aquarium_control + simulator + POSIX MQ)
   # First run compiles Rust binaries in Docker (~3 min); subsequent cached runs take ~1m15s.
   ./scripts/run_phase2.sh

Useful Environment Overrides
----------------------------

* **Custom local port** (Phase 1 default ``18080``, Phase 2 default ``18081``):

  .. code-block:: bash

     E2E_API_PORT=19080 ./scripts/run_phase1.sh
     E2E_API_PORT=19081 ./scripts/run_phase2.sh

* **Keep containers running for interactive debugging:**

  .. code-block:: bash

     KEEP_STACK=1 ./scripts/run_phase2.sh

     # Re-run Gradle directly against the running Phase 2 stack:
     cd ../aquariumcontrol-android
     ./gradlew :shared:e2ePhase2Test --rerun-tasks \
       -De2e.host=127.0.0.1 -De2e.port=18081 \
       -De2e.user=admin -De2e.password=password123

     # Tear down when finished:
     cd ../aquariumcontrol-e2e
     docker compose -p aquariumcontrol_e2e_phase2 -f docker-compose.phase2.yml down -v

Traceability & Recording Results
================================

Every test method in ``SystemE2eTest.kt`` and ``SystemE2ePhase2Test.kt`` is
annotated with one or more Level-1 system trace tags:

.. code-block:: kotlin

   // [stest->SYS_REQ__water__stop_remotely]
   // [stest->SYS_REQ__water__start_remotely]
   // [stest->SYS_REQ__dispatch__receive_posix_messages]
   // [stest->SYS_REQ__tools__shell_client]
   @Test
   fun testRemoteRefillStopAndStartViaPosixMqIpc() = runBlocking { ... }

During ``make html`` / ``make strict``, ``scripts/sync_components.py`` extracts
all ``[stest->SYS_REQ__...]`` tags into ``TC__sys__*`` needs (``test_level:
system``) and ingests pass/fail results from
``aquariumcontrol-e2e/docs/test_results/latest.json``.

Record a completed combined run into ``aquariumcontrol-e2e`` and rebuild the
central :doc:`/release_dashboard/index`:

.. code-block:: bash

   cd aquariumcontrol-doc
   .venv/bin/python scripts/record_test_results.py \
     --repo e2e \
     --junit ../aquariumcontrol-e2e/build/test-results \
     --environment "Docker MariaDB 11 + php:8.2-apache + aquarium_control/simulator + KMP JVM" \
     --runner "./scripts/run_all.sh"

   make strict

System E2E Test Inventory (Phase 1 & Phase 2)
=============================================

.. needtable::
   :filter: type == 'test_case' and test_level == 'system'
   :columns: id; title; result; fully_verifies
   :style: table
