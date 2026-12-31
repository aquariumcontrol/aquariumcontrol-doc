=======================
Architecture Interfaces
=======================

Cross-repository and hardware/software interface contracts (``arc_int`` / ``INT__``)
defining wire formats, protocols, error handling, and safety invariants between
AquariumControl components.

Cross-Repository Software & IPC Interfaces
==========================================

.. arc_int:: Authenticated PHP REST API (HTTP/JSON)
   :id: INT__rest_api
   :protocol: http_json
   :status: valid
   :security: YES
   :belongs_to: FEAT__remote_ui
   :fulfils: SYS_REQ__water__reset_errors_remotely, SYS_REQ__water__start_remotely, SYS_REQ__water__stop_remotely, SYS_REQ__food__execute_remote_profile
   :version: 1

   Authenticated HTTPS/JSON API served by Apache HTTP Server via
   ``aquariumcontrol-api`` (``api.php``) and consumed exclusively by all remote
   clients: the browser-executed **Dynamic Webpage** (``aquariumcontrol-website``),
   the **Android App** (``aquariumcontrol-android``), and the **iOS App**
   (``aquariumcontrol-ios``).

   .. rubric:: Transport, Authentication & Serialization

   * **Routing:** Single entry point ``api.php?action=<action_name>`` supporting
     ``GET`` (reads and selected command triggers), ``POST`` (JSON body for
     configuration mutations), and ``OPTIONS`` (CORS preflight).
   * **Authentication:** Every request (except ``OPTIONS``) requires HTTP Basic
     Authentication (``Authorization: Basic …``), validated against bcrypt
     password hashes stored in MariaDB ``users.password`` via
     ``password_verify()``. Unauthenticated or invalid requests fail with HTTP
     ``401 Unauthorized``.
   * **Key-casing convention:** JSON responses are automatically converted from
     database ``snake_case`` to ``camelCase`` (``convertKeysToCamelCase()``),
     and incoming JSON mutation payloads are normalized back to ``snake_case``
     (``convertKeysToSnakeCase()``).
   * **Error responses:** JSON object ``{"error": "<message>"}`` with standard
     HTTP status codes (``400`` missing/invalid parameter, ``401`` unauthorized,
     ``404`` entity not found, ``405`` wrong HTTP method).

   .. rubric:: Endpoint Groups

   .. list-table::
      :header-rows: 1
      :widths: 20 35 45

      * - Domain
        - Actions
        - Backing Interface
      * - Auth & Diagnostics
        - ``check_auth``, ``test_hash``
        - MariaDB ``users`` (:need:`INT__mariadb_schema`)
      * - Live Overview
        - ``load_overview_signals``, ``load_refill_state``
        - RAM-disk files (:need:`INT__ramdisk_live_data`)
      * - Historical Telemetry
        - ``load_time_data``, ``load_heating_stats``
        - MariaDB ``data``, ``heating_stats``
      * - Balling Dosing
        - ``load_balling_log_start``, ``load_balling_log``,
          ``load_balling_set_vals``, ``update_balling_set_vals``,
          ``execute_balling_profile``
        - MariaDB ``balling_log``, ``balling_set_vals`` + CLI/POSIX MQ
          (:need:`INT__posix_mq`)
      * - Automated Feeding
        - ``load_feed_log_start``, ``load_feed_log``, ``load_feed_profiles``,
          ``create_feed_profile``, ``update_feed_profile``,
          ``delete_feed_profile``, ``load_feed_schedule``,
          ``create_feed_schedule_entry``, ``update_feed_schedule_entry``,
          ``delete_feed_schedule_entry``, ``execute_feed_profile``
        - MariaDB ``feed_*`` + CLI/POSIX MQ (:need:`INT__posix_mq`)
      * - Refill & Thermal Control
        - ``load_refill_log_start``, ``load_refill_log``, ``set_refill_state``,
          ``load_heating_set_vals``, ``update_heating_set_vals``,
          ``load_ventilation_set_vals``, ``update_ventilation_set_vals``
        - MariaDB + CLI/POSIX MQ (:need:`INT__posix_mq`)
      * - Actuator Schedules
        - ``load_actuator_schedule``, ``update_actuator_schedule``
        - MariaDB ``schedule``

   See :doc:`/_components/api/developer_guide` for developer & deployment notes,
   :doc:`/_components/api/requirements/index` for atomic endpoint requirements,
   and :doc:`/_components/api/verification` for the Hurl integration test suite.

.. arc_int:: POSIX Message Queue Binary IPC Protocol
   :id: INT__posix_mq
   :protocol: posix_mq
   :status: valid
   :security: NO
   :belongs_to: FEAT__system_infrastructure
   :fulfils: SYS_REQ__dispatch__receive_posix_messages, SYS_REQ__tools__shell_client
   :version: 1

   Asynchronous local IPC protocol carried over Linux POSIX message queues
   (``/dev/mqueue/aquarium_control.*``) between the CLI client
   (:need:`COMP__core__cli_client`, ``aquarium_client`` — invoked both directly
   from the shell and by ``aquariumcontrol-api`` ``api.php``) and the running
   control daemon's message dispatcher (:need:`COMP__core__dispatch`,
   ``src/dispatch/ipc_message.rs``).

   .. rubric:: Binary Frame Layout (20 Bytes, Little-Endian)

   .. list-table::
      :header-rows: 1
      :widths: 14 20 14 52

      * - Bytes
        - Field
        - Type
        - Description
      * - ``[0..3]``
        - ``padding``
        - ``[u8; 4]``
        - Reserved / unused padding bytes (zero-filled).
      * - ``[4..7]``
        - ``domain``
        - ``i32`` (LE)
        - Target subsystem ID (see domain table below).
      * - ``[8..11]``
        - ``command``
        - ``i32`` (LE)
        - Command code: ``RESET = 1``, ``STOP = 3``, ``START = 4``,
          ``EXEC = 10``.
      * - ``[12..15]``
        - ``command_param1``
        - ``i32`` (LE)
        - Optional first integer parameter (e.g. ``profile_id`` for
          ``EXEC``).
      * - ``[16..19]``
        - ``command_param2``
        - ``i32`` (LE)
        - Optional second integer parameter (e.g. dosing volume).

   .. rubric:: Target Domain Codes (``MessagingDomain``)

   * ``1`` — ``Refill`` | ``3`` — ``Ventilation`` | ``8`` — ``Feed`` |
     ``9`` — ``Heating`` | ``11`` — ``Balling`` | ``12`` — ``Monitors`` |
     ``13`` — ``Watchdog`` (unrecognized values map to ``Unknown = -1`` and are
     discarded with a warning).

   .. rubric:: Queue & Validation Invariants

   * Buffers shorter than 20 bytes are rejected by ``Message::from_bytes()``.
   * Commands targeting subsystems disabled in ``ExecutionConfig`` are ignored
     without causing internal Tokio channel errors.
   * Queue files under ``/dev/mqueue/`` must exist with read/write permissions
     matching the daemon and API/CLI users (provisioned via
     ``create_mqueues.sh``).

.. arc_int:: RAM-Disk Live Telemetry & Status Files
   :id: INT__ramdisk_live_data
   :protocol: ramdisk
   :status: valid
   :security: NO
   :belongs_to: FEAT__sensor_recording
   :fulfils: SYS_REQ__recorder__record_measurements, SYS_REQ__recorder__iir_filter_readings
   :version: 1

   Unidirectional, low-latency shared-file interface backed by a Linux tmpfs
   RAM-disk at ``/var/local/aquarium-ctrl/``. Written periodically by
   ``aquarium_control`` (:need:`MOD__core`) and read on demand by
   ``aquariumcontrol-api`` (``api.php`` → ``getSignalValue()``) without touching
   the Raspberry Pi SD card or locking MariaDB.

   .. rubric:: Signal File Inventory (``/var/local/aquarium-ctrl/``)

   .. list-table::
      :header-rows: 1
      :widths: 36 24 40

      * - Filename
        - Value Format
        - Meaning
      * - ``aquarium-ctrl-ts``
        - Timestamp string
        - Last update timestamp of the live snapshot.
      * - ``atlsscntfc-temp``, ``atlsscntfc-tempfltrd``
        - Float (°C)
        - Raw and IIR-filtered water temperature.
      * - ``atlsscntfc-ph``, ``atlsscntfc-phfltrd``
        - Float (pH)
        - Raw and IIR-filtered aquarium pH.
      * - ``atlsscntfc-conduc``, ``atlsscntfc-conducfltrd``
        - Float (mS/cm or µS/cm)
        - Raw and IIR-filtered water conductivity.
      * - ``ambtemp``, ``ambhum``, ``tempgrad``
        - Float
        - Ambient temperature, humidity, and water temperature gradient.
      * - ``tnklvlswtch``, ``tnklvlswtch_stblzd``, ``tnklvlswtch_invld``
        - String / Boolean
        - Raw, stabilized, and invalid flags for the sump tank level switch.
      * - ``htng``, ``htngctrl``, ``htng_actuator_ineffective``,
          ``htng_actuator_disabled``
        - String / State
        - Heater active status, controller state, and fault/inhibit flags.
      * - ``srfcvntltn``, ``ventctrl``, ``srfcvntltn_actuator_ineffective``,
          ``srfcvntltn_actuator_disabled``
        - String / State
        - Surface ventilation status, controller state, and fault/inhibit flags.
      * - ``refillpump``, ``refillctrl``
        - String / State
        - Refill pump active status and refill controller state machine status.

   .. rubric:: Operational Invariants

   * All filenames are configured in ``aquarium_control.toml`` and must match
     the paths read by ``api.php``.
   * Files must be readable by the Apache web user (``www-data``) and writable
     by the ``aquarium_control`` service user. If a file is absent during
     standalone API testing, ``getSignalValue()`` falls back to deterministic
     CRC32 mock values.

.. arc_int:: Shared MariaDB Relational Database Schema
   :id: INT__mariadb_schema
   :protocol: sql
   :status: valid
   :security: YES
   :belongs_to: FEAT__system_infrastructure
   :fulfils: SYS_REQ__database__low_level_interface, SYS_REQ__utilities__verify_version_compatibility, SYS_REQ__recorder__record_measurements
   :version: 1

   Shared MariaDB relational contract defined by ``aquariumcontrol-database``
   (``aquarium.sql``) and accessed concurrently by ``aquariumcontrol-core``
   (:need:`COMP__core__database`, Rust ``mysql`` crate) and
   ``aquariumcontrol-api`` (``db.php`` / ``api.php``, PHP ``mysqli`` prepared
   statements).

   .. rubric:: Table Groups (``aquarium`` Schema)

   .. list-table::
      :header-rows: 1
      :widths: 28 24 48

      * - Tables
        - Primary Writer(s)
        - Purpose
      * - ``version``
        - Operator / Deployment
        - Major/minor/patch compatibility gate checked by
          ``aquarium_control`` at startup
          (:need:`SYS_REQ__utilities__verify_version_compatibility`).
      * - ``users``
        - Operator / Deployment
        - Bcrypt-hashed API credentials queried by ``api.php`` on every
          authenticated request.
      * - ``data``
        - ``aquariumcontrol-core``
        - Periodic sensor and actuator telemetry time series keyed by
          ``timestamp`` (raw and IIR-filtered water temperature, pH,
          conductivity, ambient temperature/humidity, tank level switch
          raw/stabilized/invalid states, refill, ventilation, and heater
          status; pruned by scheduled MariaDB cleanup events; see
          :doc:`/operations/db_event_cleanup`).
      * - ``heating_stats``
        - ``aquariumcontrol-core``
        - Daily aggregated heating summary keyed by ``date``, recording
          estimated heating ``energy``, mean ambient and water temperatures
          with sample counters, and cumulative ``heating_control_runtime``.
      * - ``refill_log``, ``feed_log``, ``balling_log``
        - ``aquariumcontrol-core``
        - Event audit logs for fresh water refill, automated feeding, and
          Balling mineral dosing. Each table includes an ``aborted``
          (``tinyint(1) NOT NULL DEFAULT 0``) flag indicating whether the
          operation was interrupted prior to normal completion.
      * - ``heating_set_vals``, ``ventilation_set_vals``,
          ``balling_set_vals``
        - ``aquariumcontrol-api``
        - Operator-editable control setpoints: heater and surface-ventilation
          switch-on/switch-off temperatures (°C) and per-pump Balling dosing
          volumes, calibration speeds, and labels.
      * - ``schedule``
        - ``aquariumcontrol-api``
        - Per-actuator daily operational time windows (``schedule_type``,
          ``start_time``, ``stop_time``, ``is_active``) used by
          ``aquariumcontrol-core`` to permit or inhibit fresh water refill,
          Balling dosing, heating, and ventilation outside configured hours.
      * - ``feed_profiles``
        - ``aquariumcontrol-api``
        - Reusable multi-phase feeding definitions (``profile_id``, unique
          ``profile_name``) composed of 10 sequential ``pause_01..10`` and
          ``feed_01..10`` subphases, each specifying duration and ON/OFF states
          for the skimmer, ``main_pump1``/``main_pump2``, and
          ``aux_pump1``/``aux_pump2``.
      * - ``feed_schedule``
        - ``aquariumcontrol-api``
        - Planned automated feeding executions keyed by ``timestamp``,
          linking a ``profile_id`` from ``feed_profiles`` with ``is_daily`` and
          ``is_weekly`` recurrence flags for one-shot, daily, or weekly runs.

   See :doc:`/operations/sql_database` for provisioning and user grant setup.

Hardware Actuator Interfaces
============================

.. arc_int:: Controllino USB Serial Binary Protocol
   :id: INT__controllino_serial
   :protocol: serial
   :status: valid
   :security: NO
   :belongs_to: FEAT__relay_actuation
   :fulfils: SYS_REQ__relays__control_actuators, SYS_REQ__relays__controllino_heartbeat
   :version: 1

   Fixed-size **8-byte binary framing protocol** carried over USB serial
   (``9600`` baud, 8N1, e.g. ``/dev/ttyACM0`` or ``/dev/ttyUSB0``) between
   ``aquariumcontrol-core`` (:need:`COMP__core__relays`,
   ``src/relays/actuate_controllino.rs`` and ``src/relays/controllino_message.rs``)
   and the CONTROLLINO MEGA firmware in ``aquariumcontrol-relayactuator``
   (:need:`COMP__relayactuator__firmware`, ``AquariumControllino/AquariumControllino.ino``).

   .. rubric:: Frame Layout (8 Bytes)

   Every request and response uses an 8-byte packet protected by two independent
   XOR checksums covering the header half (bytes ``0..2``) and the payload half
   (bytes ``4..6``):

   .. list-table::
      :header-rows: 1
      :widths: 10 18 72

      * - Byte
        - Field
        - Description
      * - ``[0]``
        - ``Command``
        - ASCII command code in requests (``'S'``, ``'U'``, ``'P'``, ``'G'``,
          ``'H'``, ``'D'``, ``'J'``) or error code in error responses
          (``'C'`` invalid checksum, ``'E'`` unknown command).
      * - ``[1]``
        - ``ID``
        - Target relay index (``0..=15`` on Controllino; validated
          ``0..=64`` in Rust) or digital I/O index (``0..=23``); ``0`` for
          heartbeat and error frames.
      * - ``[2]``
        - ``Reserved1``
        - Reserved byte, always ``0x00``.
      * - ``[3]``
        - ``Checksum1``
        - XOR checksum of bytes ``[0] ^ [1] ^ [2]``.
      * - ``[4]``
        - ``PayloadHi``
        - High byte of big-endian ``u16`` pulse duration (ms) for ``'P'``
          requests, or relay bitmap ``R0..R7`` in ``'G'`` status responses
          (``0x00`` otherwise).
      * - ``[5]``
        - ``PayloadLo``
        - Low byte of big-endian ``u16`` pulse duration (ms) for ``'P'``
          requests, or relay bitmap ``R8..R15`` in ``'G'`` status responses
          (``0x00`` otherwise).
      * - ``[6]``
        - ``Reserved2``
        - Reserved byte (ASCII ``'0'`` / ``0x30`` in Rust requests; ``0x00`` in
          firmware error frames).
      * - ``[7]``
        - ``Checksum2``
        - XOR checksum of bytes ``[4] ^ [5] ^ [6]``.

   .. rubric:: Command & Error Codes

   .. list-table::
      :header-rows: 1
      :widths: 12 18 70

      * - Code
        - Direction
        - Semantics
      * - ``'S'``
        - Host → Controllino
        - Set relay ``ID`` to ``HIGH`` (energize) and echo 8-byte frame.
      * - ``'U'``
        - Host → Controllino
        - Unset relay ``ID`` to ``LOW`` (de-energize) and echo 8-byte frame.
      * - ``'P'``
        - Host → Controllino
        - Pulse relay ``ID``: drive ``HIGH``, delay ``(PayloadHi << 8) | PayloadLo``
          ms, drive ``LOW``, then echo 8-byte frame.
      * - ``'G'``
        - Host → Controllino
        - Query relay states: Controllino fills ``PayloadHi`` (``R0..R7``) and
          ``PayloadLo`` (``R8..R15``), recomputes ``Checksum2``, and replies.
      * - ``'H'``
        - Host → Controllino
        - One-way keep-alive heartbeat: no relay change and no response frame;
          resets Controllino ``silenceCounter = 0``.
      * - ``'D'`` / ``'J'``
        - Host → Controllino
        - Set (``'D'``) or unset (``'J'``) Controllino digital output pin
          ``D0..D23``.
      * - ``'C'``
        - Controllino → Host
        - Request rejected due to invalid XOR checksums
          (``answerChecksumsInvalid``).
      * - ``'E'``
        - Controllino → Host
        - Unknown command code received (``answerError``).

   .. rubric:: Timing, Recovery & Safety Invariants

   * **Startup synchronization:** ``ActuateControllino`` opens the serial port,
     applies ``timeout_millis``, clears DTR (waiting
     ``SLEEP_AFTER_DTR_RESET_MILLIS = 1000 ms``), and flushes serial buffers
     (waiting ``SLEEP_AFTER_CLEAR_BUFFER_MILLIS = 2000 ms``).
   * **Checksum recovery:** Upon ``RelayError::IncorrectChecksum`` on a read
     response, ``RelayManager`` invokes ``flush_buffer()``
     (``ClearBuffer::All`` + ``controllino_processing_millis`` sleep), waits
     ``pause_between_retries_millis``, and retries up to ``actuation_retries``
     times.
   * **Communication silence watchdog:** Any valid checksummed frame resets
     ``silenceCounter = 0`` on the Controllino. Every ``pauseTimeMillis = 10 ms``
     loop tick increments ``silenceCounter``; exceeding
     ``silenceCounterMax = 18,000`` (~3 minutes) triggers ``initPins()``,
     forcing all 16 relays back to their safe default states (with 100 ms
     stagger between relays to limit inrush current).
   * **Per-relay unsafe-state guard:** Independently of the host (see
     :need:`SYS_REQ__relays__actuator_max_runtime_guard` and
     :need:`SW_REQ__relayactuator__unsafe_state_timeout`), the Controllino
     firmware caps active time on the refill pump (``R4``) and feeder (``R6``)
     at ``unsafeStateCounterMax = 6,000`` ticks (~1 minute) and restores their
     safe default state if exceeded.

   See :need:`SYS_ARC__relays__controllino_interaction` for the dynamic
   actuation and heartbeat sequence views, and
   :doc:`/_components/hardware/arduino_relay_actuation` for electrical wiring details.

.. arc_int:: Direct Raspberry Pi GPIO Relay Actuation
   :id: INT__relay_gpio
   :protocol: gpio
   :status: valid
   :security: NO
   :belongs_to: FEAT__relay_actuation
   :fulfils: SYS_REQ__relays__control_actuators
   :version: 1

   Optional direct-GPIO relay backend replacing :need:`INT__controllino_serial`
   when ``use_gpio = true`` in ``aquarium_control.toml``. Implemented by
   :need:`COMP__core__relays` (``src/relays/actuate_gpio.rs`` and
   ``src/relays/device_relay_logic.rs`` via ``rppal::gpio`` under
   ``target_hw``).

   .. rubric:: Electrical Polarity Mapping (``RelayLogic``)

   .. list-table::
      :header-rows: 1
      :widths: 22 44 34

      * - Wiring Type
        - Assigned Devices
        - GPIO Pin Level
      * - **Normally-Closed (NC)**
        - ``Skimmer``, ``MainPump1``, ``MainPump2``, ``AuxPump1``,
          ``AuxPump2``, ``Ventilation``
        - ``SwitchOn`` → ``LOW`` (``false``);
          ``SwitchOff`` → ``HIGH`` (``true``)
      * - **Normally-Open (NO)**
        - ``Heater``, ``RefillPump``, ``Feeder``, ``PeristalticPump1..4``
        - ``SwitchOn`` → ``HIGH`` (``true``);
          ``SwitchOff`` → ``LOW`` (``false``)

   .. rubric:: Constraints

   * Timed ``Pulse`` commands are rejected with
     ``RelayError::PulseNotAllowedForDevice`` (peristaltic pulsing requires
     the Controllino or simulator backend).
   * ``Beacon`` is not wired to a relay and returns
     ``RelayError::DeviceNotConnected``.
   * Unlike :need:`INT__controllino_serial`, direct GPIO does not have an
     external microcontroller silence watchdog; fail-safe recovery relies on
     the Raspberry Pi hardware watchdog and NC/NO physical wiring defaults.

Hardware Sensor Interfaces
==========================

.. arc_int:: Atlas Scientific I2C Water Sensor Bus (OEM & EZO)
   :id: INT__sensors_atlas_i2c
   :protocol: i2c
   :status: valid
   :security: NO
   :belongs_to: FEAT__sensor_recording
   :fulfils: SYS_REQ__sensors__read_aquarium_sensors
   :version: 1

   Shared Linux I2C bus interface (e.g. ``/dev/i2c-1`` via custom I2C sensor
   carrier board) connecting Atlas Scientific water temperature (RTD), pH, and
   conductivity (EC) sensor circuits to :need:`COMP__core__sensors`
   (``src/sensors/i2c_interface.rs``, ``atlas_scientific_oem.rs``,
   ``atlas_scientific_ezo.rs``).

   .. rubric:: Supported Protocol Modes

   * **OEM binary register mode** (``AtlasScientificOem``): Wakes each module
     via ``REG_WAKEUP`` (``0x06``), verifies hardware identity at startup by
     reading ``REG_DEVICE_TYPE`` (``0x00``: ``0x05`` temperature, ``0x01`` pH,
     ``0x04`` conductivity), and reads 4-byte big-endian measurement registers
     (``0x0E`` temperature, ``0x16`` pH, ``0x18`` conductivity) after a short
     processing wait — decoded as signed ``i32`` for water temperature (handling
     negative calibration/noise safely) and unsigned ``u32`` for pH and
     conductivity, divided by each probe's scale factor.
   * **EZO ASCII command mode** (``AtlasScientificEzo``): Sends ASCII read
     command ``'R'``, sleeps for sensor conversion time, and reads an 8-byte
     frame: ``[0] = 0x01`` (success magic), ``[1..6]`` ASCII numeric payload,
     ``[7] = 0x00`` (null terminator).
   * **Bus arbitration & range validation:** All I2C transactions are serialized
     through the dedicated ``I2cInterface`` task (``rppal::i2c`` under
     ``target_hw``). Parsed readings are validated against plausible physical
     bounds before updating shared mutexes; out-of-range states are reported to
     ``monitors`` via ``AtlasScientificMonitorView``.

   See :need:`COMP_ARC__sensors__atlas_driver_pattern` for the internal
   Strategy/Factory driver architecture.

.. arc_int:: DS18B20 1-Wire Temperature Bus (Linux Sysfs)
   :id: INT__sensors_ds18b20_1wire
   :protocol: onewire
   :status: valid
   :security: NO
   :belongs_to: FEAT__sensor_recording
   :fulfils: SYS_REQ__sensors__read_aquarium_sensors
   :version: 1

   Linux 1-Wire ``w1-gpio`` sysfs interface connecting DS18B20 digital
   temperature probes (water temperature and ambient temperature) to
   :need:`COMP__core__sensors` (``src/sensors/ds18b20.rs``).

   .. rubric:: File Contract & Validation

   * **Sysfs path:** ``/sys/bus/w1/devices/28-<sensor_id>/w1_slave`` (configured
     per probe in ``aquarium_control.toml``; duplicate or empty sensor IDs are
     rejected at startup).
   * **Validation & resilience:** Parses the kernel 1-Wire text output
     (verifying ``YES`` CRC status and millidegree ``t=<value>`` field), checks
     plausibility bounds (``0.0 °C .. 100.0 °C``), and retries transient CRC or
     bus read errors with configurable backoff.

.. arc_int:: DHT11/DHT22 Single-Wire GPIO Timing Protocol
   :id: INT__sensors_dht_gpio
   :protocol: gpio
   :status: valid
   :security: NO
   :belongs_to: FEAT__sensor_recording
   :fulfils: SYS_REQ__sensors__read_aquarium_sensors
   :version: 1

   Timing-critical single-wire bidirectional GPIO protocol connecting the
   ambient temperature and relative humidity sensor (DHT11/DHT22) to a
   dedicated Raspberry Pi GPIO pin managed by :need:`COMP__core__sensors`
   (``src/sensors/dht.rs`` via ``rppal::gpio`` interrupts under ``target_hw``).

   .. rubric:: Wire Timing & 40-Bit Frame

   * **Handshake:** Host pulls the data line ``LOW`` (~1 ms) then ``HIGH``
     (~40 µs); sensor responds with ``LOW``/``HIGH`` acknowledgment pulses.
   * **Bit encoding:** 40 data bits, each preceded by a ~50 µs ``LOW`` pulse,
     with subsequent ``HIGH`` pulse width encoding ``0`` (~26–28 µs) or ``1``
     (~70 µs).
   * **Frame layout & checksum:** 5 bytes — 2 bytes humidity, 2 bytes
     temperature, and 1-byte checksum equal to ``(b0 + b1 + b2 + b3) & 0xFF``.
     Failed checksums or timeouts are retried automatically in a dedicated
     thread to isolate microsecond timing from the Tokio runtime.

.. arc_int:: Sump Tank Level Switch Digital GPIO Input
   :id: INT__sensors_tank_level_gpio
   :protocol: gpio
   :status: valid
   :security: NO
   :belongs_to: FEAT__water_refill
   :fulfils: SYS_REQ__water__read_level_switch, SYS_REQ__sensors__read_aquarium_sensors, SYS_REQ__thermal__heater_safety_interlock
   :version: 1

   Safety-relevant binary GPIO input interface connecting the physical sump
   water level switch to :need:`COMP__core__sensors`
   (``src/sensors/tank_level_switch.rs``, ``rppal::gpio::InputPin`` under
   ``target_hw``).

   .. rubric:: Signal Semantics & Safety Role

   * **Asymmetric stabilization:** Transitions to high water (``true``) take
     effect immediately, whereas transitions to low water (``false``) require
     the raw signal to remain continuously low for a configured debounce cycle
     count to reject wave chatter.
   * **Safety consumers:** Feeds both :need:`FEAT__water_refill` (evaporation
     refill triggering and stuck-switch overfill detection mitigating
     :need:`HAZ__water_overfill`) and :need:`FEAT__thermal_control` (heater
     low-water dry-run interlock mitigating
     :need:`HAZ__thermal_runaway_heater`).
   * **Simulator bypass:** When ``use_simulator = true``, raw switch states and
     fault-injection flags are fetched over :need:`INT__simulator_tcp` instead
     of GPIO.

   See :doc:`/_components/hardware/water_level_sensor` for physical switch mounting and wiring.

Mobile & Hardware-in-the-Loop Interfaces
========================================

.. arc_int:: Kotlin Multiplatform (KMP) Shared Mobile Bridge
   :id: INT__kmp_shared_bridge
   :protocol: ffi_kmp
   :status: valid
   :security: NO
   :belongs_to: FEAT__remote_ui
   :version: 1

   Cross-platform library boundary exporting the shared **Domain** and **Data**
   layers (Ktor REST client, Room local cache, DataStore preferences, and
   reactive ``StateFlow`` repositories) from ``aquariumcontrol-android``
   (``:shared`` Gradle module) to both the Android presentation layer and the
   native SwiftUI app in ``aquariumcontrol-ios``.

   .. rubric:: Platform Integration Contract

   * **Android consumer:** Direct Gradle project dependency
     (``implementation(project(":shared"))``) wired via compile-time
     ``kotlin-inject`` (``AppComponent : SharedModule``); ViewModels collect
     ``StateFlow`` streams directly.
   * **iOS consumer:** Built as an Apple Framework
     (``SharedAquariumControl``) via the KMP Gradle task
     ``embedAndSignAppleFrameworkForXcode`` during Xcode builds. Exposed to
     Swift through ``IosComponentFactoryKt.createIosComponent()`` (wrapped in
     ``DependencyInjection.shared``) and consumed via a custom
     ``FlowCollector`` bridge updating SwiftUI ``@Observable`` state.
   * **Functional domains exposed:** Overview, Controller Profile & Session,
     Schedule, TimeData, Heating, Ventilation, Feed, Balling, and Refill — all
     communicating with the controller exclusively via :need:`INT__rest_api`.

   See :doc:`/_components/android/shared_kmp` for integration details.

.. arc_int:: Hardware-in-the-Loop TCP Simulator Protocol
   :id: INT__simulator_tcp
   :protocol: tcp
   :status: valid
   :security: NO
   :belongs_to: FEAT__hardware_simulator
   :fulfils: SYS_REQ__simulator__virtual_sensor_readings, SYS_REQ__simulator__virtual_actuator_commands
   :version: 1

   Whitespace-delimited ASCII TCP request/response protocol between
   :need:`COMP__core__simulator` (``src/simulator/tcp_communication.rs`` and
   ``tcp_data.rs``) and the virtual aquarium test server
   (``aquarium_test_server`` / ``src/test_server/command_parser.rs``), enabling
   deterministic hardware-in-the-loop and automated integration testing without
   physical sensors or a Controllino.

   .. rubric:: Message Grammar & Categories

   Requests follow ``<seq> <CATEGORY> <COMMAND> [arg1] [arg2]`` and return
   ``<seq> <value>`` (or no reply for one-way ``HEARTBEAT``):

   .. list-table::
      :header-rows: 1
      :widths: 22 30 48

      * - Category
        - Commands
        - Signals / Semantics
      * - ``CONTROLLINO``
        - ``SETSINGLE``, ``UNSETSINGLE``, ``PULSE``, ``GETSTATUS``,
          ``HEARTBEAT``
        - Virtual relay actuation, timed dosing pulses, relay bitmap query,
          and one-way keep-alive (returns ``None``).
      * - ``ATLSSCNTFC``
        - ``READ``
        - Signals: ``temperature`` (°C), ``pH``, ``conductivity`` (µS/cm).
      * - ``DHT22``
        - ``READ``
        - Signals: ``AmbTemp`` (°C), ``AmbHum`` (%).
      * - ``TNKLVLSWTCH``
        - ``READ``
        - Signals: ``TnkLvlSwtch`` (position), ``TnkLvlSwtchInvld`` (fault
          injection).
      * - ``REFILLCTRL``
        - Control / Reset
        - External refill error-state reset hooks during test scenarios.
