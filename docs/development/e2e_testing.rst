=========================================
Cross-Repository End-to-End (E2E) Testing
=========================================

AquariumControl verifies multi-repository interactions through a dedicated
cross-repository E2E harness repository,
`aquariumcontrol-e2e <https://github.com/aquariumcontrol/aquariumcontrol-e2e>`_,
coupled with headless JVM test suites in the shared Kotlin Multiplatform
module (``aquariumcontrol-android/:shared``).

This bridges the gap between component-level tests and full system deployment,
providing Level-1 ``TC__sys__*`` verification against ``SYS_REQ__*``
requirements across **Phase 1** (Client ↔ REST API ↔ Database), **Phase 2**
(Full Closed Loop including ``aquarium_control``, ``aquarium_test_server``, and
POSIX message queue IPC), and **Virtual Raspberry Pi 4B Deployment Testing**
(QEMU ``raspi4b`` + Ansible end-to-end OS and Debian package deployment). See
:doc:`/system/test_plan` and :doc:`/release_dashboard/index` for system-wide
traceability and status.

Architecture & Scope
====================

Phase 1: Client-to-Database Closed Loop
-----------------------------------------------------

Phase 1 exercises the **exact production KMP networking, Basic Auth, DTO
serialization** (``kotlinx.serialization``), **domain mappers, and sanity
checks** shared by both Android and iOS against the live **PHP REST API**
(``aquariumcontrol-api``) and a fresh **MariaDB** instance initialized directly
from ``aquariumcontrol-database/aquarium.sql``:

.. graphviz::
   :caption: Phase 1 cross-repository E2E test topology (KMP :shared JVM ↔ PHP REST API ↔ MariaDB).
   :align: center

   digraph e2e_phase1 {
       rankdir=LR;
       splines=true;
       nodesep=0.45;
       ranksep=0.65;
       pad=0.2;
       fontname="Helvetica";
       node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=10, margin="0.14,0.09"];
       edge [fontname="Helvetica", fontsize=9, color="#334155", arrowsize=0.8];

       kmp [label="KMP :shared\n(:e2eTest)\nJVM + Ktor CIO", fillcolor="#DBEAFE", color="#2563EB"];

       subgraph cluster_docker {
           label="aquariumcontrol-e2e (docker-compose.phase1.yml)";
           style="rounded,dashed";
           color="#64748B";
           fillcolor="#F8FAFC";
           margin=14;

           api [label="Apache / PHP 8.2\naquariumcontrol-api/api.php\n127.0.0.1:18080", fillcolor="#DCFCE7", color="#16A34A"];
           db  [label="MariaDB 11\naquariumcontrol-database/\naquarium.sql", fillcolor="#EDE9FE", color="#7C3AED"];
           ram [label="RAM-Disk Fixture\n/var/local/aquarium-ctrl\n(read-only telemetry)", fillcolor="#FEF3C7", color="#D97706"];

           { rank=same; db; ram; }

           api -> db  [label="SQL (mysqli)"];
           api -> ram [dir=back, label="read"];
       }

       kmp -> api [label="HTTP +\nBasic Auth"];
   }

* **Why JVM instead of Android Emulator / iOS Simulator:** ``:shared`` already
  compiles a native ``jvm()`` target alongside Android and iOS. Adding
  ``ktor-client-cio`` strictly to ``jvmTest`` allows all production KMP
  ``Ktor*ApiService``, ``*Reader``, ``ScheduleRepositoryImpl``, and
  ``*SanityCheck`` classes to execute headlessly in ~14 seconds on macOS,
  Linux, and GitHub Actions CI without an emulator or Xcode.
* **Zero drift in component repos:** ``docker-compose.phase1.yml`` mounts
  ``../aquariumcontrol-database/aquarium.sql`` directly into MariaDB's init
  directory and mounts ``../aquariumcontrol-api/*.php`` read-only alongside an
  isolated ``docker/db_e2e.php`` database connection override and deterministic
  ``docker/ramdisk-fixture/`` telemetry files.

Phase 2: Full Closed Loop with Core & Simulator
-------------------------------------------------------------

Phase 2 adds a multi-stage Linux ``core`` container compiled directly from
``../aquariumcontrol-core`` (running ``aquarium_control`` in simulator mode
alongside ``aquarium_test_server`` on ``127.0.0.1:35000``) and connects it to
the live PHP REST API container over the real Linux kernel IPC and filesystem
interfaces:

.. graphviz::
   :caption: Phase 2 full closed-loop E2E topology across all four runtime repositories.
   :align: center

   digraph e2e_phase2 {
       rankdir=LR;
       splines=true;
       nodesep=0.45;
       ranksep=0.65;
       pad=0.2;
       fontname="Helvetica";
       node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=10, margin="0.14,0.09"];
       edge [fontname="Helvetica", fontsize=9, color="#334155", arrowsize=0.8];

       kmp [label="KMP :shared\n(:e2ePhase2Test)\nJVM + Ktor CIO", fillcolor="#DBEAFE", color="#2563EB"];

       subgraph cluster_docker {
           label="aquariumcontrol-e2e (docker-compose.phase2.yml)";
           style="rounded,dashed";
           color="#64748B";
           fillcolor="#F8FAFC";
           margin=14;

           api [label="Apache / PHP 8.2\napi.php + aquarium_client\n127.0.0.1:18081", fillcolor="#DCFCE7", color="#16A34A"];

           mq  [label="Shared POSIX MQ\n/dev/mqueue/aquarium_control.6UXp", fillcolor="#E0F2FE", color="#0284C7"];
           ram [label="Live RAM-Disk Volume\n/var/local/aquarium-ctrl", fillcolor="#FEF3C7", color="#D97706"];
           db  [label="MariaDB 11\naquarium.sql +\n02_seed_phase2_db.sql", fillcolor="#EDE9FE", color="#7C3AED"];

           { rank=same; mq; ram; db; }

           subgraph cluster_core {
               label="core container (ipc: shareable)";
               style="rounded";
               color="#EA580C";
               fillcolor="#FFF7ED";
               margin=12;

               core [label="aquarium_control\n(simulator mode)", fillcolor="#FFEDD5", color="#EA580C"];
               sim  [label="aquarium_test_server\n(TCP 127.0.0.1:35000)", fillcolor="#FEF9C3", color="#CA8A04"];

               core -> sim [dir=both, label="TCP HIL"];
           }

           api -> mq   [label="send"];
           mq  -> core [label="recv"];

           api -> ram  [dir=back, label="read"];
           ram -> core [dir=back, label="write"];

           api -> db   [label="SQL"];
           db  -> core [dir=back, label="SQL"];
       }

       kmp -> api [label="HTTP +\nBasic Auth"];
   }

Key mechanisms verified end-to-end in Phase 2:

* **Shared Linux POSIX Message Queue IPC:** The ``core`` service configures
  ``ipc: shareable`` and the ``api`` service joins ``ipc: "service:core"``,
  exposing the identical ``/dev/mqueue/aquarium_control.6UXp`` queue to Apache
  PHP. ``core_entrypoint.sh`` exports the compiled Linux ``aquarium_client``
  binary via a shared volume so ``api.php`` invokes the real CLI binary rather
  than its dev stub.
* **Live RAM-Disk Telemetry & MariaDB Recording:** ``aquarium_control`` polls
  simulated Atlas Scientific, DHT22, and tank-level-switch readings from
  ``aquarium_test_server``, writes live status files into the shared
  ``/var/local/aquarium-ctrl`` volume, and inserts IIR-filtered frames into
  MariaDB's ``data`` table every 2 seconds.
* **Closed-Loop Actuation & IPC:** Verifies remote refill ``stop``/``start``
  transitions (``ACTIVE`` → ``STOPPED`` → ``ACTIVE``), remote feed profile
  execution through POSIX MQ and TCP relays into ``feed_log``, remote Balling
  dosing profile execution through POSIX MQ and TCP peristaltic relays into
  ``balling_log``, closed-loop heating and ventilation setpoint reactions,
  heating schedule window inhibition, and the overlapping heating/ventilation
  startup abort guard (:need:`HAZ__excessive_evaporation`).

Virtual Raspberry Pi 4B Deployment Test (Stage 1)
-------------------------------------------------

To verify the complete real-world Raspberry Pi installation lifecycle—from a
fresh **Raspberry Pi OS (64-bit Trixie)** image through OS preparation,
``aquarium-control`` ARM64 Debian package installation, interactive database
setup, and live webserver access—``aquariumcontrol-e2e`` includes a
cross-platform (macOS and Linux) **QEMU RasPi4b + Ansible + pytest** test
harness:

.. graphviz::
   :caption: Virtualized Raspberry Pi 4B Stage 1 deployment test topology (QEMU raspi4b + Ansible + pytest).
   :align: center

   digraph e2e_rpi_stage1 {
       rankdir=LR;
       splines=true;
       nodesep=0.45;
       ranksep=0.7;
       pad=0.22;
       fontname="Helvetica";
       node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=10, margin="0.14,0.09"];
       edge [fontname="Helvetica", fontsize=9, color="#334155", arrowsize=0.8];

       subgraph cluster_host {
           label="Host (macOS or Linux PC)";
           style="rounded,dashed";
           color="#64748B";
           fillcolor="#F8FAFC";
           margin=14;

           runner  [label="pytest + Ansible\n(scripts/run_rpi_stage1.sh)", fillcolor="#DBEAFE", color="#2563EB"];
           browser [label="Browser / curl\n(--keep-alive mode)", fillcolor="#E0E7FF", color="#4F46E5"];
           assets  [label="Local Prerequisites (gitignored)\nimages/*.img.xz\npackages/aquarium-control_*_arm64.deb", fillcolor="#FEF9C3", color="#CA8A04"];

           assets -> runner [label="input"];
       }

       subgraph cluster_vm {
           label="QEMU raspi4b (qcow2 overlay over RPi OS Trixie ARM64)";
           style="rounded";
           color="#0D9488";
           fillcolor="#F0FDFA";
           margin=14;

           ssh [label="OpenSSH + cloud-init\n(port 22)\nOS config & .deb install", fillcolor="#CCFBF1", color="#0D9488"];
           web [label="Apache 2 / PHP\nDynamic Webpage +\napi.php (port 80)", fillcolor="#DCFCE7", color="#16A34A"];
           db  [label="MariaDB\naquarium schema,\nversion hash & events", fillcolor="#EDE9FE", color="#7C3AED"];
           ram [label="tmpfs RAM-Disk\n/var/local/aquarium-ctrl\n(16 MB)", fillcolor="#FEF3C7", color="#D97706"];
           svc [label="aquarium_control.service\n(enabled, stopped in Stage 1)\n+ CLI binaries", fillcolor="#FFEDD5", color="#EA580C"];

           web -> db  [label="SQL"];
           web -> ram [label="read"];
           ssh -> svc [style=dashed, label="dpkg + setup"];
       }

       runner  -> ssh [label="SSH\n127.0.0.1:12222"];
       runner  -> web [label="HTTP API\n127.0.0.1:18082"];
       browser -> web [style=dashed, label="HTTP UI\nlocalhost:18082"];
   }

Key mechanisms verified in Stage 1:

* **Zero-Mutation Image Handling (macOS & Linux):** ``vm/fat32_boot.py`` parses
  the MBR/FAT32 boot partition in pure Python (no ``sudo`` or ``mtools``),
  extracts ``kernel8.img``, ``initramfs8``, ``bcm2711-rpi-4-b.dtb``, and
  ``cmdline.txt``, and patches Trixie's ``cloud-init`` files (``user-data`` and
  ``network-config``) inside a cached 16 GiB copy under ``build/vm/base/``.
  Each test run boots a disposable ``qcow2`` overlay so the original
  ``images/*.img.xz`` is never modified.
* **Headless QEMU RasPi4b Execution:** Boots with ``console=ttyAMA1,115200``
  (PL011 UART on Linux 6.18), ``systemd.unit=multi-user.target`` (skipping
  Wayland GUI overhead on desktop images), and ``bcm2838-genet`` user-mode
  networking forwarding SSH (``12222 -> 22``) and HTTP (``18082 -> 80``).
* **End-to-End Ansible + Interactive pexpect Provisioning:**
  ``vm/ansible/deploy_stage1.yml`` expands the root ext4 partition online,
  enables I2C, SPI, 1-Wire, and Watchdog in ``/boot/firmware/config.txt``,
  configures the permanent ``/var/local/aquarium-ctrl`` ``tmpfs`` RAM-disk,
  installs the user-supplied ARM64 ``.deb`` via ``apt-get`` while driving the
  interactive ``DEBIAN/postinst`` prompts, and runs both
  ``aquariumcontrol_database_setup.sh`` (creating user ``demo`` / ``demo1234``,
  Balling pumps 1–3, heating/ventilation setpoints, and default schedules) and
  ``aquariumcontrol_database_cleanup_setup.sh``.
* **Stage 1 Scope Boundary:** Verifies deployment artifacts, native ARM64
  execution of ``aquarium_control --version`` and ``aquarium_users verify``,
  MariaDB schema/version-hash/events, and live Apache/PHP + REST API responses
  while keeping ``aquarium_control.service`` **enabled but stopped**.

Virtual Raspberry Pi 4B Closed-Loop Hardware Test (Stage 2)
-----------------------------------------------------------

Stage 2 extends Stage 1 on the same virtualized Raspberry Pi 4B by deploying
controllable virtual hardware mocks (``vm/ansible/deploy_stage2.yml``) and
starting the **unmodified production ARM64 aquarium_control.service** in
hardware mode (``use_simulator = false`` across all modules):

.. graphviz::
   :caption: Virtualized Raspberry Pi 4B Stage 2 closed-loop hardware-mocked topology and virtual stimuli (I2C, DS18B20, GPIO, Controllino serial, watchdog).
   :align: center

   digraph e2e_rpi_stage2 {
       rankdir=LR;
       splines=true;
       nodesep=0.35;
       ranksep=0.65;
       pad=0.22;
       fontname="Helvetica";
       node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=9.5, margin="0.12,0.08"];
       edge [fontname="Helvetica", fontsize=8.5, color="#334155", arrowsize=0.75];

       subgraph cluster_host {
           label="Host (macOS or Linux PC)";
           style="rounded,dashed";
           color="#64748B";
           fillcolor="#F8FAFC";
           margin=14;

           runner  [label="pytest + Ansible\n(scripts/run_rpi_stage2.sh)", fillcolor="#DBEAFE", color="#2563EB"];
           browser [label="Browser / curl\n(--keep-alive mode)", fillcolor="#E0E7FF", color="#4F46E5"];
       }

       subgraph cluster_vm {
           label="QEMU raspi4b (RPi OS Trixie ARM64)";
           style="rounded";
           color="#0D9488";
           fillcolor="#F0FDFA";
           margin=14;

           mockd [label="aquarium_hw_mock.service\n(HTTP JSON :19100)\n/i2c  /ds18b20  /gpio/tank_level\n/controllino  /state", fillcolor="#FEF3C7", color="#D97706"];

           subgraph cluster_hw {
               label="Virtual Hardware Interfaces & Stimuli";
               style="rounded,dashed";
               color="#D97706";
               fillcolor="#FFFBEB";
               margin=10;

               hw_i2c  [label="I2C (/dev/i2c-1)\nAtlas Scientific OEM\nTemp 0x66, pH 0x63, EC 0x64\n(LD_PRELOAD -> i2c_state.bin)", fillcolor="#FFFFFF", color="#0284C7"];
               hw_w1   [label="1-Wire DS18B20\n/run/aquarium-hw-mock/w1/\nWater & Ambient w1_slave", fillcolor="#FFFFFF", color="#0284C7"];
               hw_gpio [label="GPIO 20 (/dev/gpiomem)\nTank Level Switch (GPLEV0)\n(LD_PRELOAD -> gpiomem.bin)", fillcolor="#FFFFFF", color="#0284C7"];
               hw_tty  [label="Controllino (/dev/ttyACM0)\n8-byte XOR PTY protocol\nRelays (S/U/P/G) & Heartbeat (H)", fillcolor="#FFFFFF", color="#DC2626"];
               hw_wdt  [label="Watchdog\n/run/aquarium-hw-mock/watchdog\nHeartbeat ('1') / Stop ('V')", fillcolor="#FFFFFF", color="#7C3AED"];
           }

           core  [label="aquarium_control.service\n(production ARM64 binary,\nuse_simulator = false,\nLD_PRELOAD interposer)", fillcolor="#FFEDD5", color="#EA580C"];
           ram   [label="tmpfs RAM-Disk\n/var/local/aquarium-ctrl", fillcolor="#FEF9C3", color="#CA8A04"];
           db    [label="MariaDB\naquarium DB\n(data, refill_log, ...)", fillcolor="#EDE9FE", color="#7C3AED"];
           web   [label="Apache 2 / PHP\napi.php + Web UI (:80)", fillcolor="#DCFCE7", color="#16A34A"];

           // Sensor stimuli: mock daemon -> virtual hardware -> aquarium_control
           mockd   -> hw_i2c  [label="write"];
           mockd   -> hw_w1   [label="write"];
           mockd   -> hw_gpio [label="write"];
           hw_i2c  -> core    [label="read"];
           hw_w1   -> core    [label="read"];
           hw_gpio -> core    [label="mmap"];

           // Actuator & watchdog feedback: keep left-to-right column rank with dir=both / dir=back
           mockd  -> hw_tty  [dir=both, label="PTY"];
           hw_tty -> core    [dir=both, label="cmd / echo"];
           mockd  -> hw_wdt  [dir=back, style=dashed, label="inspect"];
           hw_wdt -> core    [dir=back, label="pet"];

           // Telemetry & persistence loop
           core -> ram [label="write"];
           core -> db  [label="SQL"];
           ram  -> web [label="read"];
           db   -> web [label="SQL"];
       }

       runner  -> mockd [dir=both, label="Inject & inspect\n127.0.0.1:19100"];
       runner  -> web   [label="Verify REST API\n127.0.0.1:18082"];
       browser -> web   [style=dashed, label="Web UI\nlocalhost:18082"];
       browser -> mockd [style=dashed, label="curl stimuli\nlocalhost:19100"];
   }

Mocked hardware interfaces controlled from the host (port ``19100``):

* **Atlas Scientific OEM I2C (/dev/i2c-1):** ``libaquarium_hw_mock.so``
  interposes ``open``/``ioctl``/``read``/``write`` on ``/dev/i2c-1`` and reads
  live water temperature (``0x66``), pH (``0x63``), and conductivity (``0x64``)
  from shared memory updated by ``aquarium_hw_mockd.py``.
* **DS18B20 1-Wire (/run/aquarium-hw-mock/w1/):** Standard two-line
  ``w1_slave`` sysfs files for water and ambient temperature (no
  ``LD_PRELOAD`` required). DHT22 is disabled as unsupported in virtualized
  execution.
* **Tank Level Switch GPIO (/dev/gpiomem, BCM GPIO 20):**
  ``libaquarium_hw_mock.so`` maps ``/dev/gpiomem`` to a 4 KiB shared-memory
  register file where ``aquarium_hw_mockd.py`` toggles ``GPLEV0`` bit 20
  (``reverse_gpio_logic = true``), exercising ``rppal::gpio::Gpio`` directly.
* **Controllino Mega Serial (/dev/ttyACM0):** PTY daemon implementing the
  exact 8-byte XOR-checksummed serial protocol from
  ``AquariumControllino.ino`` (``S``, ``U``, ``P``, ``G``, ``H``, ``C``, ``E``)
  with PTY DTR ioctl pass-through so ``serialport`` opens and resets the port
  identically to physical hardware.
* **Closed-Loop Verification:** Confirms watchdog heartbeats, Controllino
  ``'H'`` heartbeats with zero checksum errors, live propagation of I2C and
  DS18B20 measurements to RAM-disk, MariaDB ``data``, and
  ``api.php?action=load_overview_signals``, closed-loop heating/ventilation
  relay switching on Controllino, and GPIO-triggered water refill logging
  (including ``aborted = false``) in ``refill_log`` and
  ``api.php?action=load_refill_log``.

Repository & Test Layout
========================

.. code-block:: text

   aquariumcontrol-e2e/
   ├── docker-compose.phase1.yml          # Phase 1: MariaDB 11 + PHP 8.2 Apache (127.0.0.1:18080)
   ├── docker-compose.phase2.yml          # Phase 2: MariaDB 11 + Rust Core/Simulator + PHP API (127.0.0.1:18081)
   ├── docker/
   │   ├── Dockerfile.core                # Multi-stage rust:1-bookworm build of aquarium_control, test_server, client
   │   ├── Dockerfile.core.dockerignore   # Excludes target/, docs/, reports/ from build context
   │   ├── Dockerfile.api-phase2          # php:8.2-apache + mysqli + libudev1 for aquarium_client
   │   ├── core_entrypoint.sh             # Sets up /dev/mqueue, registers DB version hash, launches simulator + core
   │   ├── 02_seed_phase2_db.sql          # Deterministic Phase 2 MariaDB seed data
   │   ├── aquarium_control_e2e.toml      # Fast-polling simulator config (2s intervals, db_host=mariadb)
   │   ├── aquarium_control_test_server_e2e.toml  # Physics/simulator config (25.0 °C, high sump level)
   │   ├── aquarium_control_overlap_e2e.toml      # Overlapping thermal windows for startup-abort check
   │   ├── db_e2e.php                     # Isolated DB host override (DB_HOST=mariadb)
   │   └── ramdisk-fixture/               # Static telemetry files for Phase 1
   ├── scripts/
   │   ├── run_phase1.sh                  # Phase 1 one-command orchestrator (~25s, no Rust build)
   │   ├── run_phase2.sh                  # Phase 2 full closed-loop orchestrator (~1m15s cached)
   │   ├── run_all.sh                     # Runs Phase 1 + Phase 2 and collects both JUnit XML reports
   │   ├── run_rpi_stage1.sh              # Stage 1 virtualized Raspberry Pi 4B deployment test runner
   │   └── run_rpi_stage2.sh              # Stage 2 virtualized Raspberry Pi 4B closed-loop hardware runner
   ├── vm/
   │   ├── requirements.txt               # Local .venv dependencies (ansible-core, pytest, requests, pexpect)
   │   ├── fat32_boot.py                  # Pure-Python MBR/FAT32 extractor & cloud-init patcher
   │   ├── qemu_rpi4b.py                  # QEMU raspi4b VM lifecycle manager & qcow2 overlay cache
   │   ├── hw_mock/
   │   │   ├── libaquarium_hw_mock.c      # Stage 2 LD_PRELOAD interposer (/dev/i2c-1, /dev/gpiomem, PTY DTR)
   │   │   └── aquarium_hw_mockd.py       # Stage 2 Controllino PTY + I2C/DS18B20/GPIO mock & HTTP :19100 API
   │   ├── ansible/
   │   │   ├── ansible.cfg                # Non-interactive SSH & pipelining config
   │   │   ├── deploy_stage1.yml          # Stage 1 OS prep, .deb install & DB setup playbook
   │   │   ├── deploy_stage2.yml          # Stage 2 HW mock compile/deploy & control daemon startup playbook
   │   │   ├── configure_stage2_toml.py   # Section-aware TOML updater for Stage 2 hardware mode
   │   │   ├── run_interactive_install.py # pexpect driver for apt-get + DEBIAN/postinst prompts
   │   │   ├── run_interactive_db_setup.py      # pexpect driver for aquariumcontrol_database_setup.sh
   │   │   └── run_interactive_cleanup_setup.py # pexpect driver for aquariumcontrol_database_cleanup_setup.sh
   │   └── tests/
   │       ├── conftest.py                # pytest CLI options (--keep-alive, --deb, --image, ports) & VM fixtures
   │       ├── test_stage1_deployment.py  # Stage 1 OS, .deb, MariaDB, CLI & webserver assertions
   │       └── test_stage2_hardware_control.py  # Stage 2 closed-loop I2C/DS18B20/GPIO/Controllino assertions
   ├── images/                            # User-provided Raspberry Pi OS .img / .img.xz (gitignored)
   ├── packages/                          # User-provided aquarium-control_*_arm64.deb (gitignored)
   ├── build/test-results/                # Exported Gradle & pytest JUnit XML reports (gitignored)
   └── docs/test_results/latest.json      # Version-linked recorded E2E run for aquariumcontrol-doc

   aquariumcontrol-android/shared/src/jvmTest/kotlin/com/laimburggasse/aquariumcontrol/e2e/
   ├── E2eTestEnvironment.kt              # Ktor CIO client, Basic Auth helper, DB reset & in-memory SessionManager
   ├── SystemE2eTest.kt                   # 10 Phase 1 tests annotated with // [stest->SYS_REQ__*]
   └── SystemE2ePhase2Test.kt             # 7 Phase 2 closed-loop tests annotated with // [stest->SYS_REQ__*]

.. note::
   Normal offline unit tests (``./gradlew :shared:jvmTest`` and
   ``./gradlew testDebugUnitTest``) automatically exclude ``**/e2e/**`` so
   developer unit test runs stay completely offline and fast.

Prerequisites
=============

Phase 1 & Phase 2 (Docker + KMP JVM)
------------------------------------

* **Sibling workspace checkouts** (:doc:`repositories`):
  ``aquariumcontrol-e2e``, ``aquariumcontrol-core``, ``aquariumcontrol-android``,
  ``aquariumcontrol-api``, and ``aquariumcontrol-database`` located side by
  side.
* **Docker** with Compose v2 (``docker compose``).
* **JDK 21** (required by ``aquariumcontrol-android`` Gradle toolchain).

Virtual Raspberry Pi 4B Deployment (Stage 1)
--------------------------------------------

* **Host virtualization tools** (works on macOS and Linux):

  * **macOS:** ``brew install qemu xz``
  * **Debian/Ubuntu:** ``sudo apt install qemu-system-arm qemu-utils xz-utils openssh-client python3-venv``

* **Local Raspberry Pi OS Trixie ARM64 image** (gitignored, not committed):
  place your ``.img`` or ``.img.xz`` file in ``aquariumcontrol-e2e/images/``
  (e.g., ``images/2026-12-07-raspios-trixie-arm64.img.xz``).
* **Local AquariumControl ARM64 Debian package** (gitignored, not committed):
  place your built ``.deb`` (see :doc:`/operations/debian_package`) in
  ``aquariumcontrol-e2e/packages/`` (e.g.,
  ``packages/aquarium-control_1.0.1_arm64.deb``). Either path can also be
  overridden via ``--image`` / ``--deb`` or ``RPI_IMAGE_PATH`` /
  ``RPI_DEB_PATH``.

Running E2E Tests
=================

Phase 1 & Phase 2
-----------------

Run the complete combined suite (Phase 1 followed by Phase 2, collecting both
JUnit XML files in ``build/test-results/``):

.. code-block:: bash

   cd aquariumcontrol-e2e
   ./scripts/run_all.sh

Or execute either phase independently:

.. code-block:: bash

   # Phase 1 only (~25s, fast API/DB/KMP loop, no Rust Docker build)
   ./scripts/run_phase1.sh

   # Phase 2 only (full closed loop with aquarium_control + simulator + POSIX MQ)
   # First run compiles Rust binaries in Docker (~3 min); subsequent cached runs take ~1m15s.
   ./scripts/run_phase2.sh

Virtual Raspberry Pi 4B Deployment (Stage 1)
--------------------------------------------

``scripts/run_rpi_stage1.sh`` automatically bootstraps ``aquariumcontrol-e2e/.venv``
from ``vm/requirements.txt`` on first run, boots the virtual Raspberry Pi 4B
(~4 min first boot under QEMU TCG), deploys via Ansible, runs the ``pytest``
verification suite, and writes JUnit XML to
``build/test-results/TEST-rpi-stage1-deployment.xml``:

.. code-block:: bash

   cd aquariumcontrol-e2e

   # Automated deployment test (tears down VM automatically on completion)
   ./scripts/run_rpi_stage1.sh

   # Keep the virtual Raspberry Pi running after tests to explore http://localhost:18082/
   # (login: demo / demo1234) or SSH into the guest until Ctrl+C
   ./scripts/run_rpi_stage1.sh --keep-alive

   # Bind port forwards to 0.0.0.0 so Android/iOS apps on your LAN can also reach the VM
   ./scripts/run_rpi_stage1.sh --bind-host 0.0.0.0 --keep-alive

   # Override default HTTP port (18082), SSH port (12222), image, or .deb path
   ./scripts/run_rpi_stage1.sh --http-port 18090 --deb /path/to/aquarium-control_1.0.1_arm64.deb

Virtual Raspberry Pi 4B Closed-Loop Control (Stage 2)
-----------------------------------------------------

``scripts/run_rpi_stage2.sh`` executes the full Stage 1 deployment followed by
Stage 2 virtual hardware provisioning and closed-loop ``pytest`` verification,
writing JUnit XML to ``build/test-results/TEST-rpi-stage2-hardware.xml``:

.. code-block:: bash

   cd aquariumcontrol-e2e

   # Automated Stage 1 + Stage 2 closed-loop hardware verification
   ./scripts/run_rpi_stage2.sh

   # Keep the VM running afterwards with live aquarium_control.service + HW Mock API (:19100)
   ./scripts/run_rpi_stage2.sh --keep-alive

   # Inject live sensor inputs while watching http://localhost:18082/ react:
   curl http://localhost:19100/state
   curl -X POST http://localhost:19100/i2c -H 'Content-Type: application/json' -d '{"water_temp": 22.0}'
   curl -X POST http://localhost:19100/gpio/tank_level -H 'Content-Type: application/json' -d '{"high": false}'

Useful Environment Overrides
----------------------------

* **Custom local port** (Phase 1 default ``18080``, Phase 2 default ``18081``):

  .. code-block:: bash

     E2E_API_PORT=19080 ./scripts/run_phase1.sh
     E2E_API_PORT=19081 ./scripts/run_phase2.sh

* **Keep containers running for interactive debugging:**

  .. code-block:: bash

     KEEP_STACK=1 ./scripts/run_phase2.sh

     # Re-run Gradle directly against the running Phase 2 stack:
     cd ../aquariumcontrol-android
     ./gradlew :shared:e2ePhase2Test --rerun-tasks \
       -De2e.host=127.0.0.1 -De2e.port=18081 \
       -De2e.user=admin -De2e.password=password123

     # Tear down when finished:
     cd ../aquariumcontrol-e2e
     docker compose -p aquariumcontrol_e2e_phase2 -f docker-compose.phase2.yml down -v

Traceability & Recording Results
================================

Every test method in ``SystemE2eTest.kt`` and ``SystemE2ePhase2Test.kt`` is
annotated with one or more Level-1 system trace tags:

.. code-block:: kotlin

   // [stest->SYS_REQ__water__stop_remotely]
   // [stest->SYS_REQ__water__start_remotely]
   // [stest->SYS_REQ__dispatch__receive_posix_messages]
   // [stest->SYS_REQ__tools__shell_client]
   @Test
   fun testRemoteRefillStopAndStartViaPosixMqIpc() = runBlocking { ... }

During ``make html`` / ``make strict``, ``scripts/sync_components.py`` extracts
all ``[stest->SYS_REQ__...]`` tags into ``TC__sys__*`` needs (``test_level:
system``) and ingests pass/fail results from
``aquariumcontrol-e2e/docs/test_results/latest.json``.

Record a completed combined run into ``aquariumcontrol-e2e`` and rebuild the
central :doc:`/release_dashboard/index`:

.. code-block:: bash

   cd aquariumcontrol-doc
   .venv/bin/python scripts/record_test_results.py \
     --repo e2e \
     --junit ../aquariumcontrol-e2e/build/test-results \
     --environment "Docker MariaDB 11 + php:8.2-apache + aquarium_control/simulator + KMP JVM" \
     --runner "./scripts/run_all.sh"

   make strict

System E2E Test Inventory (Phase 1 & Phase 2)
=============================================

.. needtable::
   :filter: type == 'test_case' and test_level == 'system'
   :columns: id; title; result; fully_verifies
   :style: table
