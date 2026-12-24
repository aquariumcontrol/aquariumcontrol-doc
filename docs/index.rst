===============
AquariumControl
===============

**AquariumControl** is a full-stack automation and control system for saltwater aquariums
running on a Raspberry Pi, with companion mobile apps (iOS, Android/KMP), a web interface,
a PHP REST API, a MariaDB database, and an Arduino/Controllino relay actuator.

Main Features
=============

* :doc:`Fresh water refill control <hardware/refill_control>` with overfill protection
* :doc:`Water temperature, pH, and conductivity data acquisition <hardware/water_sensors>`
* Ambient temperature and humidity data acquisition (DHT22 / DS18B20)
* Water temperature control via ventilation fans and heater (with :doc:`temperature gradient monitoring <development/temperature_gradient>`)
* Automatic fish feeding
* :doc:`Balling mineral dosing <hardware/metering_pump>`
* Remote monitoring and control via :doc:`Dynamic Webpage <operations/dynamic_webpage>`, :doc:`Android <development/android_application>`, and :doc:`iOS <development/ios_application>`

System Repositories
===================

All software repositories are aggregated as Git submodules under the umbrella repository:

.. code-block:: bash

   git clone --recurse-submodules https://github.com/aquariumcontrol/aquariumcontrol-workspace.git

.. list-table::
   :header-rows: 1
   :widths: 28 34 16 22

   * - Repository
     - Description
     - Language
     - Native Build System
   * - ``aquariumcontrol-core``
     - :doc:`Control application <development/control_application>`, terminal client, commissioning TUI, test server
     - Rust
     - Cargo
   * - ``aquariumcontrol-database``
     - :doc:`SQL database <operations/sql_database>` schema and setup scripts (MariaDB)
     - SQL / Bash
     - Shell scripts
   * - ``aquariumcontrol-api``
     - :doc:`REST API <development/rest_api>` backend
     - PHP
     - Docker / Postman
   * - ``aquariumcontrol-website``
     - :doc:`Dynamic Webpage <operations/dynamic_webpage>` frontend
     - HTML / JavaScript
     - Static assets
   * - ``aquariumcontrol-android``
     - :doc:`Android mobile app <development/android_application>` & :doc:`Shared KMP module <development/shared_kmp_module>`
     - Kotlin / KMP
     - Gradle
   * - ``aquariumcontrol-ios``
     - :doc:`iOS mobile app <development/ios_application>`
     - Swift / KMP
     - Xcode
   * - ``aquariumcontrol-relayactuator``
     - :doc:`Arduino-based relay actuator <hardware/arduino_relay_actuation>` (Controllino)
     - C / Arduino
     - Arduino CLI / IDE
   * - ``aquariumcontrol-debian``
     - :doc:`Debian package <operations/debian_package>` & :doc:`systemd startup <operations/systemd_autostart>`
     - Bash / Debian
     - ``dpkg-deb``
   * - ``aquariumcontrol-doc``
     - System-level documentation hub, metamodel, Level-1 requirements & architecture
     - RST / YAML / DOT
     - Sphinx + Sphinx-Needs

Documentation Contents
======================

.. toctree::
   :maxdepth: 2
   :caption: Documentation & Engineering

   metamodel/index
   system/index
   components/index
   hardware/index
   operations/index
   development/index
