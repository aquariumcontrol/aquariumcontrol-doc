===============
System Features
===============

Cross-repository system capabilities of AquariumControl (``feat`` / ``FEAT__``).
Component repositories link their ``comp`` elements to these features via ``:belongs_to:``.

.. feat:: Fresh Water Refill Control
   :id: FEAT__water_refill
   :status: valid
   :safety: property
   :security: NO
   :version: 1

   Monitors the sump tank level switch, automatically refills evaporated water applying a
   hysteresis, enforces safety limits (one-time max refill volume, max hourly and daily
   refill volume and count), logs refill operations to MariaDB, and allows the user to reset
   detected errors.

   .. rubric:: Rationale

   Saltwater aquariums continuously lose significant amounts of pure water to evaporation
   while dissolved salts remain in the tank; without automatic fresh-water top-off,
   salinity rises above natural seawater levels. Maintaining a nearly constant sump water
   level is also required for stable protein skimmer operation and prevents the heating
   element from running dry (see :need:`HAZ__thermal_runaway_heater`).

.. feat:: Water Temperature Control (Heating & Ventilation)
   :id: FEAT__thermal_control
   :status: valid
   :safety: livestock
   :security: NO
   :version: 1

   Regulates aquarium water temperature using low-frequency PWM control of surface
   ventilation fans and heater, with temperature gradient monitoring and low-water heater
   interlocks, and allows the user to switch on/off ventilation and heating separately.

.. feat:: Automated Feeding
   :id: FEAT__food_dosing
   :status: valid
   :safety: livestock
   :security: NO
   :version: 1

   Executes scheduled and manually triggered multi-phase feed profiles while temporarily
   pausing pumps and skimmer, enforces runtime safety limits on total feed profile
   duration and cumulative feeder on-time, and logs feed operations.

.. feat:: Balling Mineral Dosing
   :id: FEAT__mineral_dosing
   :status: valid
   :safety: livestock
   :security: NO
   :version: 1

   Performs scheduled and manually triggered mineral dosing using peristaltic pumps based
   on configured flow rates and logs all dosing events.

.. feat:: Sensor Data Acquisition and Recording
   :id: FEAT__sensor_recording
   :status: valid
   :safety: none
   :security: NO
   :version: 1

   Acquires water temperature, pH, conductivity, ambient temperature, humidity, and tank
   level signals, applies IIR filtering, writes live values to RAM-disk, and archives
   records in MariaDB.

.. feat:: Relay Actuation and Hardware Watchdog
   :id: FEAT__relay_actuation
   :status: valid
   :safety: livestock
   :security: NO
   :version: 1

   Actuates aquarium devices safely via Controllino serial protocol or Raspberry Pi GPIO,
   guarded by both the Raspberry Pi hardware watchdog and the Controllino dead-man's switch.

.. feat:: Remote Monitoring and Control (Web & Mobile)
   :id: FEAT__remote_ui
   :status: valid
   :safety: none
   :security: YES
   :version: 1

   Provides authenticated monitoring and configuration through the PHP REST API, dynamic
   webpage, Android and iOS apps.

.. feat:: Actuator Operational Scheduling
   :id: FEAT__actuator_scheduling
   :status: valid
   :safety: none
   :security: NO
   :version: 1

   Loads per-actuator daily operational time windows from MariaDB and inhibits fresh water
   refill, Balling dosing, heating, or ventilation outside their configured windows.

.. feat:: Core System Infrastructure
   :id: FEAT__system_infrastructure
   :status: valid
   :safety: none
   :security: NO
   :version: 1

   Provides shared platform infrastructure including configuration loading, OS signal
   handling, PID lock files, database connection pooling, version compatibility checks,
   POSIX message queue IPC, and log flood suppression.

.. feat:: Hardware-in-the-Loop Simulator Interface
   :id: FEAT__hardware_simulator
   :status: valid
   :safety: none
   :security: NO
   :version: 1

   Allows replacing physical sensors and actuators with a virtual TCP test server for
   development and automated system testing.

.. feat:: Hardware Commissioning and Local CLI Tools
   :id: FEAT__local_admin_tools
   :status: valid
   :safety: none
   :security: YES
   :version: 1

   Provides on-demand operator tools executed directly in the Raspberry Pi shell: an
   interactive TUI for low-level sensor/actuator hardware commissioning, a CLI client
   for sending control commands to the running control daemon over POSIX message queues,
   and a CLI/TUI utility for managing REST API user accounts in MariaDB.

.. feat:: Control Cabinet Power Distribution & Electrical Protection
   :id: FEAT__control_cabinet_hardware
   :status: valid
   :safety: electrical
   :security: NO
   :version: 1

   Houses the Raspberry Pi, CONTROLLINO MEGA, and 12 V DC power supply inside a DIN-rail
   control cabinet providing all-pole mains isolation, main and per-actuator overcurrent
   protection, transient overvoltage protection relays for 230 V AC pumps, segregated
   230 V AC / 12 V DC power distribution, and external sensor/actuator cable termination.
