=========================================
Cross-Repository End-to-End (E2E) Testing
=========================================

AquariumControl verifies multi-repository interactions through a dedicated
cross-repository E2E harness repository,
`aquariumcontrol-e2e <https://github.com/aquariumcontrol/aquariumcontrol-e2e>`_,
coupled with a headless JVM test suite in the shared Kotlin Multiplatform
module (``aquariumcontrol-android/:shared``).

This bridges the gap between component-level tests and full system deployment,
providing Level-1 ``TC__sys__*`` verification against ``SYS_REQ__*``
requirements (see :doc:`/system/test_plan` and :doc:`/release_dashboard/index`).

Architecture & Scope
====================

Phase 1 (Implemented): Client-to-Database Closed Loop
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
       fontname="Helvetica";
       node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=10, margin="0.16,0.10"];
       edge [fontname="Helvetica", fontsize=9, color="#334155"];

       kmp [label="KMP :shared (:e2eTest)\nJVM + Ktor CIO\n(aquariumcontrol-android)", fillcolor="#DBEAFE", color="#2563EB"];

       subgraph cluster_docker {
           label="aquariumcontrol-e2e (Docker Compose: docker-compose.phase1.yml)";
           style="rounded,dashed";
           color="#64748B";
           fillcolor="#F8FAFC";

           api [label="Apache / PHP 8.2\n(aquariumcontrol-api/api.php)\n127.0.0.1:18080", fillcolor="#DCFCE7", color="#16A34A"];
           ram [label="RAM-Disk Fixture\n(/var/local/aquarium-ctrl)\nRead-only telemetry", fillcolor="#FEF3C7", color="#D97706"];
           db  [label="MariaDB 11\n(aquariumcontrol-database/\naquarium.sql)", fillcolor="#EDE9FE", color="#7C3AED"];

           api -> db [label="SQL (mysqli)"];
           ram -> api [label="Live files"];
       }

       kmp -> api [label="HTTP + Basic Auth\n(WebApiUrls)"];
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

Phase 2 (Planned): Full Closed Loop with Core & Simulator
---------------------------------------------------------

A subsequent Phase 2 Compose overlay will add a Linux container running
``aquarium_control`` + ``aquarium_test_server`` sharing ``/dev/mqueue`` (POSIX
message queues) and ``/var/local/aquarium-ctrl`` with Apache/PHP to verify
active hardware stimulation (remote feed execution, refill state transitions,
closed-loop thermal setpoint reaction, and low-water heater safety interlocks).

Repository & Test Layout
========================

.. code-block:: text

   aquariumcontrol-e2e/
   ├── docker-compose.phase1.yml       # MariaDB 11 + PHP 8.2 Apache stack (127.0.0.1:18080)
   ├── docker/
   │   ├── db_e2e.php                  # Isolated DB host override (DB_HOST=mariadb)
   │   └── ramdisk-fixture/            # Deterministic telemetry files for Overview & Refill state
   ├── scripts/
   │   └── run_phase1.sh               # One-command orchestrator (up -> reset DB -> e2eTest -> JUnit -> down)
   ├── build/test-results/             # Exported Gradle JUnit XML (gitignored)
   └── docs/test_results/latest.json   # Version-linked recorded E2E run for aquariumcontrol-doc

   aquariumcontrol-android/shared/src/jvmTest/kotlin/com/laimburggasse/aquariumcontrol/e2e/
   ├── E2eTestEnvironment.kt           # Ktor CIO client, Basic Auth helper, DB reset & in-memory SessionManager
   └── SystemE2eTest.kt                # 10 Level-1 tests annotated with // [stest->SYS_REQ__*]

.. note::
   Normal offline unit tests (``./gradlew :shared:jvmTest`` and
   ``./gradlew testDebugUnitTest``) automatically exclude ``**/e2e/**`` so
   developer unit test runs stay completely offline and fast.

Prerequisites
=============

* **Sibling workspace checkouts** (:doc:`repositories`):
  ``aquariumcontrol-e2e``, ``aquariumcontrol-android``, ``aquariumcontrol-api``,
  and ``aquariumcontrol-database`` located side by side.
* **Docker** with Compose v2 (``docker compose``).
* **JDK 21** (required by ``aquariumcontrol-android`` Gradle toolchain).

Running Phase 1 E2E Tests
=========================

Execute the full Phase 1 suite (boot Docker Compose, initialize MariaDB schema,
reset/seed test data, run all 10 KMP E2E tests, export JUnit XML, and tear down
containers) with a single command:

.. code-block:: bash

   cd aquariumcontrol-e2e
   ./scripts/run_phase1.sh

Useful Environment Overrides
----------------------------

* **Custom local port** (default ``18080``):

  .. code-block:: bash

     E2E_API_PORT=19080 ./scripts/run_phase1.sh

* **Keep containers running for interactive debugging:**

  .. code-block:: bash

     KEEP_STACK=1 ./scripts/run_phase1.sh

     # Re-run Gradle directly against the running stack:
     cd ../aquariumcontrol-android
     ./gradlew :shared:e2eTest --rerun-tasks \
       -De2e.host=127.0.0.1 -De2e.port=18080 \
       -De2e.user=admin -De2e.password=password123

     # Tear down when finished:
     cd ../aquariumcontrol-e2e
     docker compose -p aquariumcontrol_e2e_phase1 -f docker-compose.phase1.yml down -v

Traceability & Recording Results
================================

Every test method in ``SystemE2eTest.kt`` is annotated with one or more
Level-1 system trace tags:

.. code-block:: kotlin

   // [stest->SYS_REQ__thermal__read_heating_window]
   // [stest->SYS_REQ__thermal__distinct_temperature_windows]
   @Test
   fun testHeatingSetpointsCrudAndSanityGuard() = runBlocking { ... }

During ``make html`` / ``make strict``, ``scripts/sync_components.py`` extracts
all ``[stest->SYS_REQ__...]`` tags into ``TC__sys__*`` needs (``test_level:
system``) and ingests pass/fail results from
``aquariumcontrol-e2e/docs/test_results/latest.json``.

Record a completed Phase 1 run into ``aquariumcontrol-e2e`` and rebuild the
central :doc:`/release_dashboard/index`:

.. code-block:: bash

   cd aquariumcontrol-doc
   .venv/bin/python scripts/record_test_results.py \
     --repo e2e \
     --junit ../aquariumcontrol-e2e/build/test-results \
     --environment "Docker MariaDB 11 + php:8.2-apache + KMP JVM" \
     --runner "./scripts/run_phase1.sh"

   make strict

Phase 1 System E2E Test Inventory
=================================

.. needtable::
   :filter: type == 'test_case' and test_level == 'system'
   :columns: id; title; result; fully_verifies
   :style: table
