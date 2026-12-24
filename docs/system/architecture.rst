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

   1. **aquarium_control** (Rust daemon, ``aquariumcontrol-core``) — real-time sensor
      acquisition, control loops, RAM-disk status files, POSIX message queue IPC, and
      relay actuation via Controllino USB serial or GPIO.
   2. **MariaDB** (``aquariumcontrol-database``) — persistent storage for sensor time
      series, schedules, setpoints, dosing/feed/refill logs, and users.
   3. **Apache + PHP REST API** (``aquariumcontrol-api``) — authenticated HTTP/JSON API
      reading RAM-disk live values, querying/updating MariaDB, and forwarding remote
      commands via POSIX message queues.
   4. **Dynamic Webpage** (``aquariumcontrol-website``) — Vue.js browser dashboard served
      by Apache alongside native **Android (Kotlin/KMP)** and **iOS (Swift + KMP)**
      clients communicating with the REST API.

   See :doc:`/hardware/control_cabinet` for physical wiring and hardware assembly details.
