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
   :includes: MOD__core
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
