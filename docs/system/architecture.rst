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
   :includes: MOD__core, MOD__relayactuator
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

   See :doc:`/hardware/control_cabinet` for physical wiring and :doc:`/operations/commissioning`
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
   (:need:`COMP__core__relays`) communicates with the Controllino Maxi firmware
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
   a periodic ``'H'`` keep-alive frame every ``heartbeat_interval_seconds``. On
   the Controllino, every valid checksummed frame resets ``silenceCounter = 0``.
   If no valid frame arrives for more than ``silenceCounterMax`` (~3 minutes),
   the firmware autonomously executes ``initPins()`` to return all relays to
   their safe default states.

   .. uml:: diagrams/controllino_heartbeat_sequence.puml
      :align: center

   .. note::

      In the current implementation, ``AquariumControllino.ino`` echoes the
      8-byte ``'H'`` frame inside ``evalMessage()``, while
      ``ActuateControllino::heartbeat()`` writes the frame without reading back
      the echo. Any unread bytes remaining in the serial receive buffer are
      recovered via ``flush_buffer()`` if a subsequent read encounters a framing
      or checksum mismatch.

   See :need:`INT__controllino_serial` for the 8-byte wire format and
   :doc:`/hardware/arduino_relay_actuation` for relay wiring and default pin
   states.
