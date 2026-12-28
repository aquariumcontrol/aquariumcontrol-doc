===============
AquariumControl
===============

**AquariumControl** is a full-stack automation and control system for saltwater aquariums
running on a Raspberry Pi, with companion mobile apps (iOS, Android/KMP), a web interface,
a PHP REST API, a MariaDB database, and an Arduino/Controllino relay actuator.

Main Features
=============

* Fresh water refill control (:doc:`water level sensor <_components/hardware/water_level_sensor>`) with overfill protection
* Water temperature, pH, and conductivity data acquisition (Atlas Scientific I2C sensors)
* Ambient temperature and humidity data acquisition (DHT22 / DS18B20)
* Water temperature control via ventilation fans and heater (with :doc:`temperature gradient monitoring <_components/core/temperature_gradient>`)
* Automatic fish feeding
* :doc:`Balling mineral dosing <_components/hardware/metering_pump>`
* Remote monitoring and control via :doc:`Dynamic Webpage <operations/dynamic_webpage>`, :doc:`Android <_components/android/index>` (`Google Play Store <https://play.google.com/store/apps/details?id=com.laimburggasse.aquariumcontroller>`_), and :doc:`iOS <_components/ios/index>`

System Repositories
===================

All software repositories are aggregated as Git submodules under the umbrella repository (see :doc:`development/repositories` for workspace layout and cloning instructions):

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
     - :doc:`Control application <_components/core/developer_guide>`, terminal client, commissioning TUI, test server
     - Rust
     - Cargo
   * - ``aquariumcontrol-database``
     - :doc:`SQL database <operations/sql_database>` schema and setup scripts (MariaDB)
     - SQL / Bash
     - Shell scripts
   * - ``aquariumcontrol-api``
     - :doc:`REST API <_components/api/developer_guide>` backend
     - PHP
     - Docker / Hurl
   * - ``aquariumcontrol-website``
     - :doc:`Dynamic Webpage <operations/dynamic_webpage>` frontend
     - HTML / JavaScript
     - Static assets
   * - ``aquariumcontrol-android``
     - :doc:`Android mobile app <_components/android/developer_guide>` & :doc:`Shared KMP module <_components/android/shared_kmp>`
     - Kotlin / KMP
     - Gradle
   * - ``aquariumcontrol-ios``
     - :doc:`iOS mobile app <_components/ios/index>`
     - Swift / KMP
     - Xcode
   * - ``aquariumcontrol-relayactuator``
     - :doc:`Arduino-based relay actuator <_components/hardware/arduino_relay_actuation>` (:doc:`CONTROLLINO MEGA firmware <_components/relayactuator/firmware_build>`)
     - C / Arduino
     - Arduino CLI / IDE
   * - ``aquariumcontrol-hardware``
     - :doc:`Physical hardware documentation <_components/hardware/index>`, control cabinet schematics (draw.io / SVG), and photos
     - RST / draw.io / SVG
     - Synced by ``aquariumcontrol-doc``
   * - ``aquariumcontrol-debian``
     - :doc:`Debian package <operations/debian_package>` & :doc:`systemd startup <operations/systemd_autostart>`
     - Bash / Debian
     - ``dpkg-deb``
   * - ``aquariumcontrol-e2e``
     - :doc:`Cross-repository E2E test harness <development/e2e_testing>` (Docker Compose + KMP JVM)
     - Bash / Docker / Kotlin
     - Docker Compose / Gradle
   * - ``aquariumcontrol-doc``
     - System-level documentation hub, metamodel, Level-1 requirements & architecture
     - RST / YAML / DOT
     - Sphinx + Sphinx-Needs

Documentation Contents
======================

.. toctree::
   :maxdepth: 2
   :caption: Documentation & Engineering

   release_dashboard/index
   metamodel/index
   system/index
   components/index
   _components/hardware/index
   operations/index
   development/index
