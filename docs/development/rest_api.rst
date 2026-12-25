========
REST API
========

Developer, deployment, and local testing reference for the AquariumControl PHP
REST API (``aquariumcontrol-api``).

.. note::

   The formal protocol contract, atomic software requirements, auto-extracted
   PHP implementation traces, and Postman verification mapping have been
   migrated into the Sphinx-Needs traceability model:

   * **Architecture Interface Contract:** :need:`INT__rest_api`
   * **Software Module & Component:** :need:`MOD__api` / :need:`COMP__api__rest_service`
   * **Atomic Software Requirements:** :doc:`/_components/api/requirements/index`
   * **Auto-Extracted PHP Implementation Traces:** :doc:`/_components/api/generated_traces`
   * **Postman Verification Suite:** :doc:`/_components/api/verification`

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
  deterministic baseline prior to Postman collection runs.
* **test_generate_mock_data.php** — Populates synthetic time-series and log
  rows for local development and UI testing.
* **test.php** — Minimal connectivity/diagnostic helper for container setup.
* **Dockerfile** — Local PHP/Apache container definition for standalone API
  testing alongside a test MariaDB instance.

Local Testing with Postman
==========================

Integration tests live under ``aquariumcontrol-api/postman/collections/`` and
are organized into nine domain collections mapped in
:doc:`/_components/api/verification`:

1. **General** (CORS preflight, Basic Auth, ``check_auth``, ``test_hash``, error handling)
2. **Overview** (``load_overview_signals``)
3. **Balling** (logs and dosing volume setpoints)
4. **Feed** (logs, profile CRUD, remote execution, and schedule CRUD)
5. **Heating** (temperature setpoints and daily energy statistics)
6. **Refill** (logs, live RAM-disk state, and ``set_refill_state`` commands)
7. **Actuator schedule** (reading and transactional updates of all 4 windows)
8. **Time data** (24-hour historical telemetry)
9. **Ventilation** (temperature setpoints)

.. important::

   Always execute the Postman collections **sequentially** (never in parallel).
   Each collection invokes ``test_reset_db.php`` to reset the shared test
   database state before asserting endpoint behavior, so concurrent runs will
   interfere with one another.

Tagging PHP Implementation Traces
=================================

Production PHP endpoints and helpers in ``aquariumcontrol-api`` are annotated
with Sphinx-Needs implementation comments:

.. code-block:: php

   // [impl->SW_REQ__api__load_overview_signals]
   case 'load_overview_signals':
       ...

During ``make html`` / ``make strict`` in ``aquariumcontrol-doc``,
``scripts/sync_components.py`` automatically scans ``*.php`` (skipping
``test*.php``) and generates :doc:`/_components/api/generated_traces`.
