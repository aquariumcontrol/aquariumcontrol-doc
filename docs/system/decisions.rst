=============================
Architecture Decision Records
=============================

Key technical and architectural decisions (``dec_rec`` / ``ADR__``) capturing
the context, chosen design, and trade-offs across AquariumControl repositories.

.. dec_rec:: External Controllino PLC for Failsafe Relay Actuation
   :id: ADR__001_controllino_failsafe_plc
   :status: accepted
   :context: Direct Raspberry Pi GPIO relays remain stuck in their last electrical state if the Linux kernel freezes or the Rust daemon deadlocks, risking tank overflow, heater runaway, or mineral overdose.
   :decision: Offload production relay switching to an industrial Controllino MEGA PLC over an 8-byte XOR-checksummed USB serial link with an autonomous 3-minute silence watchdog and 1-minute per-relay runtime cutoff for refill pump (R4) and feeder (R6), keeping direct GPIO only as an optional fallback backend.
   :consequences: Adds an external microcontroller and firmware repository (aquariumcontrol-relayactuator), while providing hardware-isolated failsafe recovery independent of Raspberry Pi OS health and staggered 100 ms relay startup to limit inrush currents.
   :affects: FEAT__relay_actuation, MOD__relayactuator, COMP__core__relays, INT__controllino_serial, INT__relay_gpio
   :version: 1

   See :need:`SYS_ARC__relays__controllino_interaction` and
   :need:`SYS_ARC__safety__defense_in_depth` for the resulting runtime behavior.

.. dec_rec:: Decoupled RAM-Disk Live Telemetry and CLI-Bridged POSIX MQ IPC
   :id: ADR__002_ramdisk_and_posix_mq_ipc
   :status: accepted
   :context: Remote web and mobile clients need low-latency live readings and remote actuator control without exposing the real-time Rust control daemon directly to HTTP traffic, adding web-server complexity to Rust, or causing frequent SD-card writes.
   :decision: Serve external HTTPS/JSON traffic through Apache + PHP (aquariumcontrol-api), share live telemetry unidirectionally via tmpfs files under /var/local/aquarium-ctrl/, share persistent configuration and logs via MariaDB, and bridge remote commands via aquarium_client writing 20-byte binary frames to Linux POSIX message queues.
   :consequences: Keeps aquarium_control isolated from external network parsing and avoids SD-card wear for high-frequency snapshots, at the cost of requiring consistent file/queue path provisioning across Apache, MariaDB, and systemd.
   :affects: FEAT__remote_ui, FEAT__system_infrastructure, MOD__api, MOD__database, COMP__core__dispatch, COMP__core__cli_client, INT__rest_api, INT__ramdisk_live_data, INT__posix_mq, INT__mariadb_schema
   :version: 1

   See :need:`SYS_ARC__remote_ui__command_and_telemetry_flow` for the full
   request and telemetry sequence.

.. dec_rec:: Constrained Tokio Async Runtime with Dedicated OS Threads for Timing-Critical I/O
   :id: ADR__003_tokio_runtime_and_dedicated_sensor_threads
   :status: accepted
   :context: On a Raspberry Pi 4, AquariumControl coordinates ~17 concurrent controllers, monitors, and managers alongside microsecond-sensitive DHT22 GPIO bit-banging and blocking USB serial/TCP calls.
   :decision: Run cooperative control tasks inside a resource-bounded Tokio runtime (1 worker thread, up to 4 blocking threads via tokio::task::block_in_place for serial/I2C calls) while isolating timing-critical or blocking drivers (Dht and TcpCommunication) on dedicated OS threads communicating through MPSC channels and Arc<Mutex<...>> containers.
   :consequences: Minimizes thread context-switching overhead and RAM footprint on the Raspberry Pi while preventing DHT22 microsecond pulse measurement from starving or being disrupted by async task scheduling.
   :affects: MOD__core, FEAT__system_infrastructure, COMP__core__sensors, COMP__core__relays
   :version: 1

   See :doc:`/_components/core/async_runtime` for runtime tuning and Tokio console
   diagnostics.

.. dec_rec:: Kotlin Multiplatform Shared Module for Android and iOS Clients
   :id: ADR__004_kmp_shared_mobile_module
   :status: accepted
   :context: Maintaining separate Android (Kotlin) and iOS (Swift) apps risks duplicating REST API serialization, controller profile storage, caching, and domain logic across two codebases.
   :decision: Consolidate the mobile Domain and Data layers (Ktor HTTP client, Room cache, DataStore preferences, reactive StateFlow repositories) into a Kotlin Multiplatform :shared module inside aquariumcontrol-android and export it as a native Apple Framework (SharedAquariumControl) to aquariumcontrol-ios.
   :consequences: Guarantees behavioral parity across Android and iOS while retaining native Jetpack Compose and SwiftUI presentation layers; requires a thin Swift FlowCollector and IosComponentFactory bridge on iOS.
   :affects: FEAT__remote_ui, INT__kmp_shared_bridge, INT__rest_api
   :version: 1

   See :doc:`/_components/android/shared_kmp` for Gradle and Xcode build
   integration details.

.. dec_rec:: Central Sphinx-Needs Build over Distributed Component Docs without Bazel
   :id: ADR__005_central_sphinx_needs_no_bazel
   :status: accepted
   :context: AquariumControl spans heterogeneous repositories (Rust, Arduino C++, SQL, PHP, Vue.js, Kotlin/KMP, Swift) where imposing Bazel or per-repository Python/Sphinx toolchains would complicate native builds.
   :decision: Adopt a Sphinx-Needs metamodel built centrally in aquariumcontrol-doc Each component repo keeps plain RST docs under docs/ alongside native code and source trace comments, and scripts/sync_components.py aggregates them into a single-pass Sphinx build validated by scripts/validate_metamodel.py.
   :consequences: Preserves pure native build systems in every component repo and gives single-pass bidirectional traceability across hazards, requirements, architecture, code, and tests; requires component repo docs changes to be pushed before dependent cross-links in aquariumcontrol-doc for CI.
   :affects: FEAT__system_infrastructure, MOD__core, MOD__relayactuator, MOD__database, MOD__api
   :version: 1

   See :doc:`/development/documentation_pipeline` and :doc:`/metamodel/index`
   for pipeline usage and metamodel rules.
