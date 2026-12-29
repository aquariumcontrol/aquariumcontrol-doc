===================
System Requirements
===================

Level-1 end-to-end system requirements (``sys_req`` / ``SYS_REQ__``) owned centrally
by ``aquariumcontrol-doc`` and governed by ``metamodel/metamodel.yaml``.

General
=======

.. sys_req:: Avoid Log Flooding
   :id: SYS_REQ__general__avoid_log_flooding
   :reqtype: Non-Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__system_infrastructure
   :version: 1

   The control system shall inhibit any subsystem from repeatedly logging identical
   warning or error messages.

Water (Fresh Water Refill)
==========================

.. sys_req:: Read Tank Level Switch Position
   :id: SYS_REQ__water__read_level_switch
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__water_refill
   :version: 1

   The control system shall read the pre-processed tank level switch position signal.

.. sys_req:: Determine Refill Trigger
   :id: SYS_REQ__water__determine_refill_trigger
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__water_refill
   :version: 1

   The control system shall use the tank level switch position to determine when to refill
   fresh water.

.. sys_req:: Actuate Fresh Water Refill Pump
   :id: SYS_REQ__water__actuate_refill_pump
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__water_refill
   :version: 1

   The control system shall actuate the fresh water pump to refill the main tank.

.. sys_req:: Log Refill Operation in Database
   :id: SYS_REQ__water__log_refill_database
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__water_refill
   :version: 1

   The control system shall log each fresh water refill operation in the database,
   including an ``aborted`` flag that is ``false`` when the operation completed
   without interruption and ``true`` otherwise (e.g., on system shutdown or
   safety cutoff).

.. sys_req:: Recognize Subsystem Error States
   :id: SYS_REQ__water__recognize_error_states
   :reqtype: Functional
   :safety: property
   :security: NO
   :status: valid
   :satisfied_by: FEAT__water_refill
   :version: 1

   The control system shall recognize error states of database communication, sensor,
   actuator, or main tank.

.. sys_req:: Reset Refill Error States Remotely
   :id: SYS_REQ__water__reset_errors_remotely
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__water_refill
   :version: 1

   The control system shall allow the user to reset refill error states remotely.

.. sys_req:: Start Refill Controller Remotely
   :id: SYS_REQ__water__start_remotely
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__water_refill
   :version: 1

   The control system shall allow the user to start the refill controller remotely.

.. sys_req:: Stop Refill Controller Remotely
   :id: SYS_REQ__water__stop_remotely
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__water_refill
   :version: 1

   The control system shall allow the user to stop the refill controller remotely.

.. sys_req:: Protect Against Faulty Level Switch and Refill Overfill
   :id: SYS_REQ__water__overfill_protection
   :reqtype: Functional
   :safety: property
   :security: NO
   :status: valid
   :satisfied_by: FEAT__water_refill
   :mitigates: HAZ__water_overfill
   :version: 1

   The control system shall protect against a faulty tank level switch sensor causing
   excessive fresh water refill by enforcing maximum single-refill, hourly, and 24-hour
   volume and count limits and inhibiting further refill operations upon violation.

Food (Automated Feeding)
========================

.. sys_req:: Read Feed Schedule Entries
   :id: SYS_REQ__food__read_schedule
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__food_dosing
   :version: 1

   The control system shall repeatedly read feed schedule entries from the database. Each
   feed schedule entry defines when a feed profile is executed and with which frequency it
   is repeated.

.. sys_req:: Read Feed Profiles
   :id: SYS_REQ__food__read_profiles
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__food_dosing
   :version: 1

   The control system shall read the feed profiles from the database. Each feed profile
   consists of ten phases where each phase consists of a pause and a feed subphase
   defining which devices are ON or OFF. At the end of the feed profile, the feeder shall
   be switched off and all other devices shall be switched on.

.. sys_req:: Execute Feed Profile per Schedule
   :id: SYS_REQ__food__execute_scheduled_profile
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__food_dosing
   :version: 1

   The control system shall execute the feed profile as per feed schedule entry.

.. sys_req:: Execute Feed Profile per Remote Request
   :id: SYS_REQ__food__execute_remote_profile
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__food_dosing
   :version: 1

   The control system shall execute the feed profile as per remote user request.

.. sys_req:: Stop Feed Operations Indefinitely
   :id: SYS_REQ__food__stop_indefinitely
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__food_dosing
   :version: 1

   The control system shall allow the user to stop feed operations indefinitely.

.. sys_req:: Restart Feed Operations
   :id: SYS_REQ__food__restart_operations
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__food_dosing
   :version: 1

   The control system shall allow the user to restart feed operations.

.. sys_req:: Log Feed Operation in Database
   :id: SYS_REQ__food__log_database
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__food_dosing
   :version: 1

   The control system shall log each feed operation in the database, recording
   the profile ID, execution timestamp, actual elapsed feeder on-time, and an
   ``aborted`` flag set to ``false`` when the operation completed without
   interruption and ``true`` otherwise (on system shutdown, execution error, or
   safety safeguard abort).

.. sys_req:: Enforce Maximum Feed Profile Duration
   :id: SYS_REQ__food__max_profile_duration
   :reqtype: Functional
   :safety: livestock
   :security: NO
   :status: valid
   :satisfied_by: FEAT__food_dosing
   :mitigates: HAZ__feed_prolonged_pump_pause
   :version: 1

   The control system shall provide a configurable maximum total duration for
   executing a feed profile (default 1800 seconds). During feed profile
   execution, the control system shall continuously monitor elapsed duration
   and immediately abort execution if the configured limit is exceeded,
   restoring all circulation pumps and skimmer to ON, switching the feeder OFF,
   recording ``aborted = true`` with the actual elapsed feeder on-time, and
   continuing normal scheduling for subsequent feed operations.

.. sys_req:: Enforce Maximum Feeder On-Time per Profile
   :id: SYS_REQ__food__max_feeder_on_time
   :reqtype: Functional
   :safety: livestock
   :security: NO
   :status: valid
   :satisfied_by: FEAT__food_dosing
   :mitigates: HAZ__overfeeding_water_chemistry
   :version: 1

   The control system shall provide a configurable maximum cumulative feeder
   on-time per feed profile (default 300 seconds). During feed profile
   execution, the control system shall continuously monitor cumulative active
   feeder runtime and immediately abort execution if the configured limit is
   exceeded, switching the feeder OFF, restoring all circulation pumps and
   skimmer to ON, recording ``aborted = true`` with the actual elapsed feeder
   on-time, and continuing normal scheduling for subsequent feed operations.

Mineral (Balling Dosing)
========================

.. sys_req:: Read Balling Dosing Profiles
   :id: SYS_REQ__mineral__read_profiles
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__mineral_dosing
   :version: 1

   The control system shall repeatedly read the Balling pump profiles from the database.

.. sys_req:: Compute Next Mineral Injection Due Time
   :id: SYS_REQ__mineral__compute_next_due_time
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__mineral_dosing
   :version: 1

   The control system shall compute when the next mineral injection is due based on the
   log of previous mineral injections.

.. sys_req:: Calculate Mineral Injection Duration
   :id: SYS_REQ__mineral__calculate_injection_duration
   :reqtype: Functional
   :safety: livestock
   :security: NO
   :status: valid
   :satisfied_by: FEAT__mineral_dosing
   :version: 1

   The control system shall calculate the injection duration of each Balling pump based on
   the volume flow of each pump and the desired mineral dosing quantity.

.. sys_req:: Log Mineral Dosing Operation in Database
   :id: SYS_REQ__mineral__log_database
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__mineral_dosing
   :version: 1

   The control system shall log any mineral dosing operation in the database,
   including an ``aborted`` flag that is ``false`` when the operation completed
   without interruption and ``true`` otherwise (e.g., on system shutdown).

.. sys_req:: Execute Manual Mineral Dosing
   :id: SYS_REQ__mineral__execute_manual_dosing
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__mineral_dosing
   :version: 1

   The control system shall allow the user to execute a mineral dosing for a specific pump.

.. sys_req:: Stop Mineral Dosing Indefinitely
   :id: SYS_REQ__mineral__stop_indefinitely
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__mineral_dosing
   :version: 1

   The control system shall allow the user to stop mineral dosing operations indefinitely.

.. sys_req:: Restart Mineral Dosing
   :id: SYS_REQ__mineral__restart_operations
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__mineral_dosing
   :version: 1

   The control system shall allow the user to restart mineral dosing operations.

Schedule
========

.. sys_req:: Read Actuator Schedule Entries
   :id: SYS_REQ__schedule__read_entries
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__actuator_scheduling
   :version: 1

   The control system shall repeatedly read the actuator schedule entries from the
   database. Each actuator schedule entry has a starting time of day and a stop time of
   day determining the allowed operation window for mineral dosing, fresh water refill,
   ventilation, and heating.

.. sys_req:: Inhibit Refill Operations Outside Operational Window
   :id: SYS_REQ__schedule__inhibit_refill
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__actuator_scheduling
   :version: 1

   The control system shall inhibit fresh water refill operations if the current daytime
   is outside the operation window for the actuator.

.. sys_req:: Inhibit Balling Dosing Outside Operational Window
   :id: SYS_REQ__schedule__inhibit_mineral
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__actuator_scheduling
   :version: 1

   The control system shall inhibit Balling mineral dosing if the current daytime is
   outside the operation window for the actuator.

.. sys_req:: Inhibit Heating Operations Outside Operational Window
   :id: SYS_REQ__schedule__inhibit_heating
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__actuator_scheduling
   :version: 1

   The control system shall inhibit the use of the heater if the current daytime is
   outside the operation window for the actuator.

.. sys_req:: Inhibit Ventilation Operations Outside Operational Window
   :id: SYS_REQ__schedule__inhibit_ventilation
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__actuator_scheduling
   :version: 1

   The control system shall inhibit the use of the ventilation if the current daytime is
   outside the operation window for the actuator.

Relays
======

.. sys_req:: Control Aquarium System Actuators
   :id: SYS_REQ__relays__control_actuators
   :reqtype: Functional
   :safety: livestock
   :security: NO
   :status: valid
   :satisfied_by: FEAT__relay_actuation
   :version: 1

   The control system shall control the following actuators:

   * Protein skimmer
   * Main pump #1
   * Main pump #2
   * Auxiliary pump #1
   * Auxiliary pump #2
   * Heater
   * Feeder

.. sys_req:: Controllino Heartbeat and Safe-State Fallback
   :id: SYS_REQ__relays__controllino_heartbeat
   :reqtype: Operational
   :safety: livestock
   :security: NO
   :status: valid
   :satisfied_by: FEAT__relay_actuation
   :mitigates: HAZ__controller_hang_relay_stuck
   :version: 1

   The control system shall periodically send heartbeats to the Controllino relay actuator
   so that loss of communication or a controller stall triggers the Controllino silence
   watchdog ("dead man's switch") and returns relays to their safe default states.

.. sys_req:: Independent Actuator Maximum Runtime Guard
   :id: SYS_REQ__relays__actuator_max_runtime_guard
   :reqtype: Operational
   :safety: property
   :security: NO
   :status: valid
   :satisfied_by: FEAT__relay_actuation
   :mitigates: HAZ__water_overfill, HAZ__controller_hang_relay_stuck
   :version: 1

   The relay actuator subsystem shall independently limit the continuous active duration of
   high-risk transient actuators (refill pump and feeder) and force them into their safe
   off-state upon timeout, regardless of host controller commands or active heartbeats.

Sensors
=======

.. sys_req:: Read Aquarium Sensors
   :id: SYS_REQ__sensors__read_aquarium_sensors
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__sensor_recording
   :version: 1

   The control system shall read from the following sensors:

   * Atlas Scientific temperature sensor for water temperature
   * Atlas Scientific pH sensor
   * Atlas Scientific conductivity sensor
   * DHT11/DHT22 ambient temperature and humidity sensor
   * DS18B20 temperature sensor for water temperature
   * DS18B20 temperature sensor for ambient temperature
   * Tank level switch

Thermal (Heating & Ventilation)
===============================

.. sys_req:: Reduce Water Temperature via Ventilation
   :id: SYS_REQ__thermal__ventilation_cooling
   :reqtype: Functional
   :safety: livestock
   :security: NO
   :status: valid
   :satisfied_by: FEAT__thermal_control
   :mitigates: HAZ__overheating
   :version: 1

   The control system shall reduce the water temperature by actuating ventilation fans
   depending on the actual water temperature.

.. sys_req:: Read Ventilation Target Temperature Window
   :id: SYS_REQ__thermal__read_ventilation_window
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__thermal_control
   :version: 1

   The control system shall repeatedly read the target temperature window for the
   ventilation control from the database.

.. sys_req:: Stop Ventilation Control Remotely
   :id: SYS_REQ__thermal__stop_ventilation_remotely
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__thermal_control
   :version: 1

   The control system shall allow the user to stop the ventilation control remotely.

.. sys_req:: Restart Ventilation Control Remotely
   :id: SYS_REQ__thermal__restart_ventilation_remotely
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__thermal_control
   :version: 1

   The control system shall allow the user to restart the ventilation control remotely.

.. sys_req:: Increase Water Temperature via Heater
   :id: SYS_REQ__thermal__heater_heating
   :reqtype: Functional
   :safety: livestock
   :security: NO
   :status: valid
   :satisfied_by: FEAT__thermal_control
   :mitigates: HAZ__overheating
   :version: 1

   The control system shall increase the water temperature by actuating a heater depending
   on the actual water temperature.

.. sys_req:: Read Heating Target Temperature Window
   :id: SYS_REQ__thermal__read_heating_window
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__thermal_control
   :mitigates: HAZ__overheating
   :version: 1

   The control system shall repeatedly read the target temperature window for the heating
   control from the database.

.. sys_req:: Stop Heating Control Remotely
   :id: SYS_REQ__thermal__stop_heating_remotely
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__thermal_control
   :version: 1

   The control system shall allow the user to stop the heating control remotely.

.. sys_req:: Restart Heating Control Remotely
   :id: SYS_REQ__thermal__restart_heating_remotely
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__thermal_control
   :version: 1

   The control system shall allow the user to restart the heating control remotely.

.. sys_req:: Inhibit Heater on Low Sump Water Level
   :id: SYS_REQ__thermal__heater_safety_interlock
   :reqtype: Functional
   :safety: property
   :security: NO
   :status: valid
   :satisfied_by: FEAT__thermal_control
   :mitigates: HAZ__thermal_runaway_heater
   :version: 1

   The control system shall inhibit the heater if the tank level switch reports a low water
   level for an extended configured period.

.. sys_req:: Abort Startup on Overlapping Heating and Ventilation Windows
   :id: SYS_REQ__thermal__distinct_temperature_windows
   :reqtype: Functional
   :safety: livestock
   :security: NO
   :status: valid
   :satisfied_by: FEAT__thermal_control
   :mitigates: HAZ__excessive_evaporation
   :version: 1

   Upon startup, the control system shall check whether the target temperature windows for
   heating and ventilation overlap, and shall abort startup if an overlap is detected.

.. sys_req:: Temperature Gradient Calculation
   :id: SYS_REQ__thermal__temperature_gradient
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__thermal_control
   :version: 1

   The control system shall calculate the temperature gradient for monitoring purposes.

Watchmen (Self-Monitoring & Watchdog)
=====================================

.. sys_req:: Self Monitoring and Liveness
   :id: SYS_REQ__watchmen__self_monitoring
   :reqtype: Operational
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__relay_actuation
   :version: 1

   The control system shall monitor its own execution liveness and timing health.

.. sys_req:: Pet Hardware Watchdog
   :id: SYS_REQ__watchmen__pet_hardware_watchdog
   :reqtype: Operational
   :safety: livestock
   :security: NO
   :status: valid
   :satisfied_by: FEAT__relay_actuation
   :mitigates: HAZ__controller_hang_relay_stuck
   :version: 1

   The control system shall pet the hardware watchdog at regular intervals to verify
   process liveness.

.. sys_req:: Detect Execution Stalls and Trigger Reboot
   :id: SYS_REQ__watchmen__reboot_on_stall
   :reqtype: Operational
   :safety: livestock
   :security: NO
   :status: valid
   :satisfied_by: FEAT__relay_actuation
   :mitigates: HAZ__controller_hang_relay_stuck
   :version: 1

   The control system shall detect execution stalls or component failures and signal the
   watchdog to trigger a safe system reboot.

Recorder
========

.. sys_req:: Record Measurement Signals in Database
   :id: SYS_REQ__recorder__record_measurements
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__sensor_recording
   :version: 1

   The control system shall regularly record measurement signals in the database.

.. sys_req:: Filter Raw Sensor Readings
   :id: SYS_REQ__recorder__iir_filter_readings
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__sensor_recording
   :version: 1

   The control system shall filter raw sensor readings using an infinite impulse response
   (IIR) filter to eliminate measurement noise.

Utilities
=========

.. sys_req:: Process OS Shutdown Signals
   :id: SYS_REQ__utilities__process_os_signals
   :reqtype: Operational
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__system_infrastructure
   :version: 1

   The control system shall receive signals from the operating system and react
   accordingly.

.. sys_req:: Read Configuration File on Startup
   :id: SYS_REQ__utilities__read_configuration
   :reqtype: Operational
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__system_infrastructure
   :version: 1

   The control system shall read all configuration parameters from a local configuration
   file on startup.

.. sys_req:: Verify Version Hash Compatibility
   :id: SYS_REQ__utilities__verify_version_compatibility
   :reqtype: Operational
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__system_infrastructure
   :version: 1

   The control system shall verify that its internal version information and hash are
   compatible with the database schema on startup.

.. sys_req:: Publish Process ID File
   :id: SYS_REQ__utilities__publish_pid_file
   :reqtype: Operational
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__system_infrastructure
   :version: 1

   The control system shall publish its process ID (PID) to a file on startup to prevent
   duplicate running instances.

Dispatch (IPC Messaging)
========================

.. sys_req:: Receive POSIX Queue Messages
   :id: SYS_REQ__dispatch__receive_posix_messages
   :reqtype: Interface
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__system_infrastructure
   :version: 1

   The control system shall receive POSIX messages from the operating system and react
   accordingly.

Simulator
=========

.. sys_req:: Simulator Interface for Virtual Sensor Readings
   :id: SYS_REQ__simulator__virtual_sensor_readings
   :reqtype: Interface
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__hardware_simulator
   :version: 1

   If configured to do so, the control system shall allow replacing the sensor readings
   with artificial values generated by a test server application.

.. sys_req:: Simulator Interface for Virtual Actuator Commands
   :id: SYS_REQ__simulator__virtual_actuator_commands
   :reqtype: Interface
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__hardware_simulator
   :version: 1

   If configured to do so, the control system shall communicate actuator commands to a
   test server application instead of the real actuators.

Database
========

.. sys_req:: Low-Level Database Communication Interface
   :id: SYS_REQ__database__low_level_interface
   :reqtype: Interface
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__system_infrastructure
   :version: 1

   The control system shall provide a reliable low-level database communication interface
   supporting connection pooling, startup schema and timeout validation, connection
   keep-alive checks, and typed query and timestamp helpers shared across all subsystems.

.. sys_req:: Automated Database Retention Cleanup
   :id: SYS_REQ__database__automated_retention_cleanup
   :reqtype: Operational
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__system_infrastructure
   :version: 1

   The database subsystem shall automatically prune aged telemetry and operational log
   records on a daily schedule to prevent unbounded storage growth on the Raspberry Pi.

Remote Monitoring & Control API
===============================

.. sys_req:: Authenticate Remote REST API Requests
   :id: SYS_REQ__api__authenticate_requests
   :reqtype: Non-Functional
   :safety: none
   :security: YES
   :status: valid
   :satisfied_by: FEAT__remote_ui
   :version: 1

   The REST API shall authenticate every request (excluding CORS preflight ``OPTIONS``)
   using HTTP Basic Authentication verified against salted bcrypt password hashes stored in
   the MariaDB ``users`` table and reject invalid credentials with HTTP ``401``.

.. sys_req:: Expose Authenticated Telemetry, Configuration, and Control Endpoints
   :id: SYS_REQ__api__expose_telemetry_and_config
   :reqtype: Interface
   :safety: none
   :security: YES
   :status: valid
   :satisfied_by: FEAT__remote_ui
   :version: 1

   The REST API shall provide authenticated HTTPS/JSON endpoints allowing web and mobile
   clients to read live RAM-disk telemetry, query historical logs, update setpoints,
   schedules, and feed profiles in MariaDB, and trigger remote actuator commands.

Local Admin & Commissioning Tools
=================================

.. sys_req:: Interactive Hardware Commissioning Tool
   :id: SYS_REQ__tools__hardware_commissioning
   :reqtype: Operational
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__local_admin_tools
   :version: 1

   The system shall provide an interactive terminal tool allowing an operator to inspect
   live sensor readings and manually actuate individual relays directly against hardware
   during installation and maintenance when the main control daemon is stopped.

.. sys_req:: Local Shell Control Client
   :id: SYS_REQ__tools__shell_client
   :reqtype: Operational
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__local_admin_tools
   :version: 1

   The system shall provide a command-line client allowing an operator to send remote
   control commands from the shell to the running control daemon via POSIX message queues.

.. sys_req:: Local User Account Management Tool (CLI & TUI)
   :id: SYS_REQ__tools__user_management
   :reqtype: Operational
   :safety: none
   :security: YES
   :status: valid
   :satisfied_by: FEAT__local_admin_tools
   :version: 1

   The system shall provide a local user management tool offering both a scriptable
   command-line interface and an interactive terminal user interface (TUI) to list,
   create, change passwords for, verify, and delete REST API user accounts in the
   MariaDB ``users`` table using salted bcrypt password hashes.

Hardware & Control Cabinet
==========================

.. sys_req:: All-Pole Mains Isolation and Overcurrent Protection
   :id: SYS_REQ__hardware__mains_isolation_and_protection
   :reqtype: Operational
   :safety: electrical
   :security: NO
   :status: valid
   :satisfied_by: FEAT__control_cabinet_hardware
   :mitigates: HAZ__electrical_fault
   :version: 1

   The control cabinet shall allow all-pole disconnection of the 230 V AC mains supply and
   limit both total mains current and individual actuator circuit currents via circuit
   breakers and fuses.

.. sys_req:: Transient Overvoltage Protection for 230 V AC Pumps
   :id: SYS_REQ__hardware__transient_overvoltage_protection
   :reqtype: Operational
   :safety: electrical
   :security: NO
   :status: valid
   :satisfied_by: FEAT__control_cabinet_hardware
   :mitigates: HAZ__electrical_fault
   :version: 1

   The control cabinet shall protect relay actuation circuits against switching transients
   from inductive 230 V AC pump loads via dedicated external overvoltage protection relays.

.. sys_req:: Segregated 230 V AC and 12 V DC Power Distribution and Terminals
   :id: SYS_REQ__hardware__power_distribution_and_terminals
   :reqtype: Functional
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__control_cabinet_hardware
   :version: 1

   The control cabinet shall provide segregated 230 V AC and 12 V DC power distribution,
   internal controller power supplies, dedicated mains power sockets, and DIN rail mount
   terminals for all low-voltage actuators, the fish feeder, and the sump tank level switch.

.. sys_req:: Cabinet Enclosure Interconnects and Cable Routing
   :id: SYS_REQ__hardware__enclosure_and_interconnects
   :reqtype: Interface
   :safety: none
   :security: NO
   :status: valid
   :satisfied_by: FEAT__control_cabinet_hardware
   :version: 1

   The control cabinet shall provide internal USB connectivity between the Raspberry Pi and
   CONTROLLINO MEGA and structured external cable routing for all power, actuator, and
   sensor lines.

Traceability Overview
=====================

.. needtable:: System Requirements Allocation
   :types: sys_req
   :columns: id, title, reqtype, safety, status, satisfied_by, mitigates
   :style: table

Requirements Traceability Diagram
=================================

The Graphviz diagram below is automatically generated during the documentation
build (``scripts/generate_req_trace_diagram.py``) and illustrates how
:doc:`System Features <features>` (left), **System Requirements** (middle,
clustered by domain), and **Software & Hardware Requirements** across all
onboarded repositories (right, clustered by repository and domain) are linked.

* **Amber arrows** (``SYS_REQ__`` → ``FEAT__``): ``satisfied_by``
* **Blue arrows** (``SW_REQ__`` / ``HW_REQ__`` → ``SYS_REQ__``): ``derived_from``
* **Red node border:** safety-relevant requirement (``livestock``, ``property``, or ``electrical``)
* **Interactive:** hover any node to read its full title, click any node to
  jump to its definition, or
  `open the full-size SVG in a new tab <../_static/diagrams/req_traceability.svg>`_.

.. raw:: html

   <div style="overflow: auto; max-height: 75vh; border: 1px solid #d0d7de; border-radius: 6px; padding: 8px; background: #ffffff; margin: 1em 0;">
     <object type="image/svg+xml"
             data="../_static/diagrams/req_traceability.svg"
             style="display: block; max-width: none;">
       Requirements traceability diagram (SVG)
     </object>
   </div>
