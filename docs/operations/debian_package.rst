===========================
Debian Package Installation
===========================

As an alternative to building from source (:doc:`debian_linux`), pre-built
releases can be installed on a Raspberry Pi via the Debian package
(``aquariumcontrol_*.deb``, packaged by ``aquariumcontrol-debian``).

Prerequisites & Dependencies
============================

Before installation, APT checks and installs the required runtime packages:

* Apache 2 with PHP (``apache2``, ``php``, ``php-mysql``)
* MariaDB (``mariadb-server``, ``mariadb-client``)
* ``python3-bcrypt`` (for running the interactive database setup script)

Ensure the hardware interfaces (1-Wire, I2C, SPI, Watchdog) and permanent
``/var/local/aquarium-ctrl`` RAM-disk are configured as described in
:doc:`debian_linux`.

Installing the Package
======================

Install the ``.deb`` file using ``apt`` so dependencies are resolved
automatically:

.. code-block:: bash

   sudo apt install ./aquariumcontrol_<version>_arm64.deb

Installed Components
====================

.. list-table:: Installed runtime artifacts
   :header-rows: 1
   :widths: 34 40 26

   * - Artifact
     - Description
     - Target Directory
   * - ``aquarium_control``, ``aquarium_client``
     - Main control daemon and POSIX MQ CLI client
     - ``/usr/local/bin``
   * - ``aquarium_control.toml``
     - Default control application configuration
     - ``/etc/aquarium_control``
   * - ``aquariumcontrol_database_setup.sh``, ``aquariumcontrol_database_cleanup_setup.sh``
     - Interactive database initialization and retention cleanup scripts
     - ``/usr/local/bin``
   * - ``aquarium.sql``
     - Empty MariaDB schema dump (deleted automatically after import)
     - ``/usr/share/aquarium_control`` *(temporary)*
   * - ``api.php``, ``db.php``, ``functions.php``
     - Production PHP REST API endpoints
     - ``/var/www/html``
   * - ``*.html`` and ``images/*.png``
     - Dynamic webpage pages and icons
     - ``/var/www/html`` & ``/var/www/html/images``

What the Package Installer Configures
=====================================

* **Runtime directories & log file:** Creates the live-telemetry directory and
  files defined under ``[data_logger]`` and the empty log file defined under
  ``[logger]`` in ``/etc/aquarium_control/aquarium_control.toml``.
* **Database creation (interactive):** Prompts whether the MariaDB database
  already exists. If not, asks for the database name, username, and password,
  creates the database and user, imports ``aquarium.sql``, grants privileges,
  and updates both ``aquarium_control.toml`` and ``/var/www/html/db.php``.
* **Version hash registration:** Updates the ``version`` table in MariaDB with
  the installed binary's version and SHA-256 hash (see
  **Registering the Binary Version Hash** in :doc:`sql_database`).
* **Frontend JavaScript libraries:** Downloads the required third-party
  libraries into ``/var/www/html/js/``:

  * ``Chart.min.js`` (``Chart.js 2.9.4``)
  * ``moment.min.js`` (``Moment.js 2.29.1``)
  * ``vue.global.prod.js`` (``Vue 3``)

* **Automatic startup on boot:** Configures the ``aquarium_control.service``
  systemd unit as described in :doc:`systemd_autostart`.

Post-Installation Steps
=======================

If a new database was created during package installation, run the interactive
setup script to create REST API users, Balling dosing parameters, thermal
setpoints, and default actuator schedules (see :doc:`sql_database`), and enable
automatic database retention cleanup (see :doc:`db_event_cleanup`):

.. code-block:: bash

   sudo aquariumcontrol_database_setup.sh
   sudo aquariumcontrol_database_cleanup_setup.sh
