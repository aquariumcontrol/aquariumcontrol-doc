===================
System Architecture
===================

High-level system architecture views (``sys_arc`` / ``SYS_ARC__``) describing how
AquariumControl's hardware, Raspberry Pi services, database, and mobile/web clients
interact.

.. sys_arc:: AquariumControl Deployment Overview
   :id: SYS_ARC__system__deployment
   :view_type: deployment
   :status: valid
   :belongs_to: FEAT__remote_ui
   :includes: MOD__core, MOD__relayactuator, MOD__database, MOD__api, MOD__website, MOD__android, MOD__ios, INT__rest_api, INT__posix_mq, INT__ramdisk_live_data, INT__mariadb_schema, INT__controllino_serial, INT__kmp_shared_bridge
   :version: 1

   The Raspberry Pi 4 hosts four collaborating runtime components:

   .. uml:: diagrams/deployment_overview.puml
      :align: center

   1. **aquarium_control** (Rust daemon, ``aquariumcontrol-core``) — real-time sensor
      acquisition, control loops, RAM-disk status files, POSIX message queue IPC, and
      relay actuation via Controllino USB serial or GPIO.
   2. **MariaDB** (``aquariumcontrol-database``) — persistent storage for sensor time
      series, schedules, setpoints, dosing/feed/refill logs, and users.
   3. **Apache HTTP Server** — serves both the static **Dynamic Webpage** assets
      (``aquariumcontrol-website``, executed as a Vue.js/JS client in the user's browser)
      and the authenticated **PHP REST API** (``aquariumcontrol-api`` / ``api.php``),
      which reads RAM-disk live values, queries/updates MariaDB, and forwards remote
      commands via POSIX message queues.
   4. **User Clients** — the browser-executed **Dynamic Webpage**
      (``aquariumcontrol-website``) alongside native **Android (Kotlin/KMP)** and
      **iOS (Swift + KMP)** apps, all communicating exclusively with the PHP REST API
      over HTTPS/JSON.

   In addition, ``aquariumcontrol-core`` ships two on-demand operator tools invoked from
   the Raspberry Pi shell (not persistent daemons):

   * **aquarium_commissioning** (:need:`COMP__core__commissioning`) — interactive TUI
     accessing sensors and the Controllino/GPIO actuators directly for hardware
     commissioning (must not run concurrently with ``aquarium_control``).
   * **aquarium_client** (:need:`COMP__core__cli_client`) — CLI client sharing the POSIX
     message queue binary protocol with ``aquarium_control`` and the PHP REST API to send
     control commands from the shell.

   See :doc:`/_components/hardware/control_cabinet` for physical wiring and :doc:`/operations/commissioning`
   for commissioning usage.

.. sys_arc:: Controllino Relay Actuation & Heartbeat Interaction
   :id: SYS_ARC__relays__controllino_interaction
   :view_type: dynamic
   :status: valid
   :belongs_to: FEAT__relay_actuation
   :includes: COMP__core__relays, COMP__relayactuator__firmware, INT__controllino_serial
   :fulfils: SYS_REQ__relays__control_actuators, SYS_REQ__relays__controllino_heartbeat, SYS_REQ__relays__actuator_max_runtime_guard
   :version: 1

   Dynamic interaction view detailing how ``aquariumcontrol-core``
   (:need:`COMP__core__relays`) communicates with the CONTROLLINO MEGA firmware
   (:need:`COMP__relayactuator__firmware`, ``aquariumcontrol-relayactuator``)
   across :need:`INT__controllino_serial` for reliable relay actuation and
   dead-man's-switch heartbeat supervision.

   .. rubric:: Relay Actuation & Checksum Retry Recovery

   Control subsystems (``Refill``, ``Heating``, ``Ventilation``, ``Balling``,
   ``Feed``) submit high-level ``InternalCommand`` values over Tokio MPSC
   channels to ``RelayManager``, which serializes hardware access and retries
   in case of checksum errors (flushing the serial buffer before
   retrying on ``RelayError::IncorrectChecksum``):

   .. uml:: diagrams/controllino_actuation_sequence.puml
      :align: center

   .. rubric:: Periodic Heartbeat & Silence Watchdog Failsafe

   To mitigate :need:`HAZ__controller_hang_relay_stuck`, ``RelayManager`` emits
   a periodic one-way ``'H'`` keep-alive frame every
   ``heartbeat_interval_seconds`` (no response frame is transmitted by the
   Controllino). On the Controllino, every valid checksummed frame resets
   ``silenceCounter = 0``. If no valid frame arrives for more than
   ``silenceCounterMax`` (~3 minutes), the firmware autonomously executes
   ``initPins()`` to return all relays to their safe default states.

   .. uml:: diagrams/controllino_heartbeat_sequence.puml
      :align: center

   See :need:`INT__controllino_serial` for the 8-byte wire format and
   :doc:`/_components/hardware/arduino_relay_actuation` for relay wiring and default pin
   states.

.. sys_arc:: Safety Defense-in-Depth Architecture
   :id: SYS_ARC__safety__defense_in_depth
   :view_type: static
   :status: valid
   :belongs_to: FEAT__relay_actuation
   :includes: COMP__core__watchmen, COMP__core__water, COMP__core__thermal, COMP__core__food, COMP__core__relays, COMP__relayactuator__firmware, INT__controllino_serial, INT__sensors_tank_level_gpio
   :fulfils: SYS_REQ__watchmen__pet_hardware_watchdog, SYS_REQ__watchmen__reboot_on_stall, SYS_REQ__relays__controllino_heartbeat, SYS_REQ__relays__actuator_max_runtime_guard, SYS_REQ__water__overfill_protection, SYS_REQ__thermal__heater_safety_interlock, SYS_REQ__thermal__distinct_temperature_windows, SYS_REQ__food__max_profile_duration, SYS_REQ__food__max_feeder_on_time
   :version: 1

   Four independent protection layers prevent single software, configuration,
   or communication faults from harming aquarium livestock or household
   property across the operational hazards (:doc:`hazards`):

   .. uml:: diagrams/safety_defense_in_depth.puml
      :align: center

   1. **Startup & Configuration Gates:** Prevents launch if heating and
      ventilation target windows overlap (:need:`HAZ__excessive_evaporation`),
      if the MariaDB schema version mismatches, or if another daemon instance
      already holds the PID lock file.
   2. **Application Control Guards:** Enforces refill single/hourly/24-hour
      limits and stuck-switch detection (:need:`HAZ__water_overfill`), inhibits
      the heater when the sump water level is low
      (:need:`HAZ__thermal_runaway_heater`), monitors water temperature
      gradients (:need:`HAZ__overheating`), enforces configurable maximum feed
      profile duration and cumulative feeder on-time cutoffs
      (:need:`HAZ__feed_prolonged_pump_pause`,
      :need:`HAZ__overfeeding_water_chemistry`), and supervises Tokio
      loop/mutex latencies.
   3. **Raspberry Pi OS Hardware Watchdog:** Forces a hardware reboot via
      ``/dev/watchdog`` if the daemon deadlocks or the kernel hangs
      (:need:`HAZ__controller_hang_relay_stuck`).
   4. **Independent Microcontroller Failsafe (Controllino MEGA):** Returns all
      16 relays to safe defaults after ~3 minutes of serial silence and
      independently cuts off the refill pump (``R4``) and feeder (``R6``) after
      ~1 minute of continuous activation even if host heartbeats continue.

.. sys_arc:: Remote Monitoring & Command Flow
   :id: SYS_ARC__remote_ui__command_and_telemetry_flow
   :view_type: dynamic
   :status: valid
   :belongs_to: FEAT__remote_ui
   :includes: MOD__core, MOD__api, MOD__database, MOD__website, MOD__android, MOD__ios, COMP__api__rest_service, COMP__core__cli_client, COMP__core__dispatch, INT__rest_api, INT__posix_mq, INT__ramdisk_live_data, INT__mariadb_schema, INT__kmp_shared_bridge
   :fulfils: SYS_REQ__api__authenticate_requests, SYS_REQ__api__expose_telemetry_and_config, SYS_REQ__dispatch__receive_posix_messages, SYS_REQ__tools__shell_client, SYS_REQ__water__reset_errors_remotely, SYS_REQ__food__execute_remote_profile
   :version: 1

   End-to-end dynamic flow connecting the Web, Android, and iOS clients through
   the four cross-repository interfaces (:need:`INT__rest_api`,
   :need:`INT__ramdisk_live_data`, :need:`INT__mariadb_schema`, and
   :need:`INT__posix_mq`):

   .. uml:: diagrams/remote_ui_command_telemetry_flow.puml
      :align: center

   * **Live reads** bypass MariaDB completely by reading tmpfs snapshots
     written periodically by ``aquarium_control``.
   * **Configuration writes & historical queries** flow through prepared SQL
     statements against MariaDB, with automatic ``camelCase`` ↔ ``snake_case``
     translation in ``api.php``.
   * **Remote control commands** are authenticated in ``api.php`` and bridged
     to the running daemon by invoking ``/usr/local/bin/aquarium_client``,
     which encodes the 20-byte binary frame onto the POSIX message queue.

.. sys_arc:: System Startup Gating & Graceful Shutdown
   :id: SYS_ARC__system__startup_and_shutdown
   :view_type: dynamic
   :status: valid
   :belongs_to: FEAT__system_infrastructure
   :includes: MOD__core, COMP__core__utilities, COMP__core__database, COMP__core__watchmen, INT__mariadb_schema
   :fulfils: SYS_REQ__utilities__read_configuration, SYS_REQ__utilities__publish_pid_file, SYS_REQ__utilities__verify_version_compatibility, SYS_REQ__utilities__process_os_signals, SYS_REQ__thermal__distinct_temperature_windows
   :version: 1

   Lifecycle sequence of ``aquarium_control`` (``src/launch/run.rs``) showing
   fail-fast startup validation gates prior to actuator activation and
   coordinated task/watchdog teardown on ``SIGINT``/``SIGTERM``:

   .. uml:: diagrams/system_startup_shutdown.puml
      :align: center
