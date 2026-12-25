========
REST API
========

Developer, deployment, and local testing reference for the AquariumControl PHP
REST API (``aquariumcontrol-api``).

.. note::

   The formal protocol contract, atomic software requirements, auto-extracted
   PHP implementation traces, and Hurl integration test suite have been
   migrated into the Sphinx-Needs traceability model:

   * **Architecture Interface Contract:** :need:`INT__rest_api`
   * **Software Module & Component:** :need:`MOD__api` / :need:`COMP__api__rest_service`
   * **Atomic Software Requirements:** :doc:`/_components/api/requirements/index`
   * **Auto-Extracted PHP & Hurl Traces:** :doc:`/_components/api/generated_traces`
   * **Hurl Verification Guide:** :doc:`/_components/api/verification`

Purpose
=======

The REST API serves as a single authenticated HTTP/JSON gateway deployed under
Apache (``/api/api.php``) for all remote clients (dynamic web interface,
Android app, and iOS app). It isolates external clients from direct MariaDB
access, RAM-disk live telemetry files, and local ``aquarium_client`` IPC calls.

Naming & Coding Conventions
===========================

To keep the SQL schema, PHP router, URL parameters, and JSON payloads
consistent across platforms (PHP, JavaScript, Kotlin, Swift), the repository
follows four casing conventions:

.. list-table::
   :header-rows: 1
   :widths: 30 22 48

   * - Context
     - Convention
     - Examples
   * - API ``action`` names & MariaDB columns
     - ``snake_case``
     - ``load_overview_signals``, ``dosing_volume``, ``feed_profiles``
   * - URL query parameters & JSON keys
     - ``camelCase``
     - ``profileId``, ``dosingVolume``, ``filteredWaterTemperature``
   * - PHP variables & functions
     - ``camelCase``
     - ``$storedHash``, ``sendJson()``, ``convertKeysToSnakeCase()``
   * - Files & RAM-disk signal names
     - ``kebab-case`` / ``snake_case``
     - ``aquarium-ctrl-ts``, ``test_reset_db.php``

``sendJson()`` in ``functions.php`` automatically converts outgoing database
rows from ``snake_case`` to ``camelCase``. Incoming JSON payloads for dynamic
updates (such as ``update_feed_profile``) are translated back with
``convertKeysToSnakeCase()``, which preserves ``pump1`` and ``pump2`` without
inserting an underscore before the trailing digit.

Timestamps across requests and responses use ``YYYY-MM-DD hh:mm:ss`` (for
example ``2025-11-18 19:21:15``).

Repository File Layout & Deployment
===================================

Production Files
----------------

Deploy only the three runtime PHP files to the Apache document root
(``/var/www/html/api/``):

* **api.php** — Entry point handling CORS headers and ``OPTIONS`` preflight,
  HTTP Basic Auth with ``password_verify()`` against MariaDB ``users``, and
  the ``switch ($action)`` router for all endpoints.
* **db.php** — MariaDB connection setup via ``mysqli`` using environment
  variables or configured database credentials.
* **functions.php** — Shared helpers: ``convertKeysToCamelCase()``,
  ``convertKeysToSnakeCase()``, ``sendJson()``, ``getSignalValue()`` (with
  deterministic CRC32 mock fallback when ``/var/local/aquarium-ctrl/*`` files
  are absent), ``executeCommand()`` (with simulation fallback when
  ``/usr/local/bin/aquarium_client`` is absent), and ``requireParams()``.

Development & Test-Only Files
-----------------------------

.. warning::

   **Do NOT deploy the test helper scripts below to the production Raspberry Pi!**
   They truncate tables, insert synthetic records, or expose diagnostics
   without the normal production safeguards.

* **test_reset_db.php** — Truncates and repopulates test database tables to a
  deterministic baseline at the start of each Hurl integration test file.
* **test_generate_mock_data.php** — Populates synthetic time-series and log
  rows for local development and UI testing.
* **test.php** — Minimal connectivity/diagnostic helper for container setup.
* **Dockerfile** — Local PHP/Apache container definition for standalone API
  testing alongside a test MariaDB instance.

Local Testing with Hurl
=======================

Integration tests live under ``aquariumcontrol-api/tests/`` as nine plain-text
`Hurl <https://hurl.dev>`_ files (with shared default variables in
``tests/vars.env``), tracked in :doc:`/_components/api/verification`:

1. **01_general.hurl** (CORS preflight, Basic Auth 401/200, ``check_auth``, ``test_hash``, invalid action 400)
2. **02_overview.hurl** (``load_overview_signals`` — all 12 fields & types)
3. **03_balling.hurl** (log start, trailing period & date filtering, setpoint read/update, 405/400 checks)
4. **04_feed.hurl** (logs, profile CRUD + 409 duplicate check, remote execution + 404, schedule CRUD + transactional update)
5. **05_heating.hurl** (temperature setpoints read/update, 405 check, daily energy statistics)
6. **06_refill.hurl** (logs, live RAM-disk state, ``set_refill_state`` allowlist & 400 check)
7. **07_actuator_schedule.hurl** (reading and transactional updates of all 4 windows + 400 check)
8. **08_time_data.hurl** (24-hour historical telemetry — all 15 fields)
9. **09_ventilation.hurl** (temperature setpoints read/update + 405 check)

Starting the Local Docker & MariaDB Environment
-----------------------------------------------

``db.php`` automatically detects Docker (``/.dockerenv``) and connects to
MariaDB on ``host.docker.internal`` (database and user ``aquarium``). Before
running the Hurl suite locally on macOS:

1. Ensure the local MariaDB service is running (with the schema imported from
   ``aquariumcontrol-database``):

   .. code-block:: bash

      brew services start mariadb

2. Build and start the PHP/Apache container from ``aquariumcontrol-api``
   (mounts the repository live into ``/var/www/html`` on port ``8080``):

   .. code-block:: bash

      cd aquariumcontrol-api
      docker build -t aquarium-api .
      docker run --rm -d --name aquarium-api -p 8080:80 -v "$PWD":/var/www/html aquarium-api

3. When finished testing, stop and remove the temporary container:

   .. code-block:: bash

      docker stop aquarium-api

Running the Hurl Suite
----------------------

Run all nine suites sequentially against ``http://localhost:8080``:

.. code-block:: bash

   cd aquariumcontrol-api
   hurl --test --jobs 1 --variables-file tests/vars.env tests/*.hurl

To target a different host or port without editing ``tests/vars.env``, pass
``--variable base_url=http://<host>:<port>``.

Export a JUnit XML report for live pass/fail ingestion by ``aquariumcontrol-doc``:

.. code-block:: bash

   hurl --test --jobs 1 --variables-file tests/vars.env --report-junit junit.xml tests/*.hurl
   cd ../aquariumcontrol-doc
   make strict API_JUNIT_XML=../aquariumcontrol-api/junit.xml

.. important::

   Always run Hurl with ``--jobs 1`` (sequential execution). Each ``.hurl``
   file invokes ``test_reset_db.php`` to reset the shared test database state
   before asserting endpoint behavior, so parallel execution will interfere
   between test files.

Tagging PHP Implementation & Hurl Test Traces
=============================================

Production PHP endpoints and helpers in ``aquariumcontrol-api`` are annotated
with implementation comments, and Hurl test files carry integration test
comments:

.. code-block:: php

   // [impl->SW_REQ__api__load_overview_signals]
   case 'load_overview_signals':
       ...

.. code-block:: text

   # [itest->SW_REQ__api__load_overview_signals]
   GET {{base_url}}/api.php?action=load_overview_signals

During ``make html`` / ``make strict`` in ``aquariumcontrol-doc``,
``scripts/sync_components.py`` automatically scans ``*.php`` (skipping
``test*.php``) and ``tests/*.hurl`` and generates
:doc:`/_components/api/generated_traces`.
