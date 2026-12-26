.. Migrated from MediaWiki page: Debian_GNU/Linux

======================================
Debian GNU/Linux Operating Environment
======================================

This guide describes the complete end-to-end procedure for building and running
the AquariumControl system from source on a **fresh Raspberry Pi OS (64-bit,
Debian 11/12/13)** installation using the official GitHub repositories.

.. note::
   * For pre-built binary installation on a Raspberry Pi, see
     :doc:`debian_package`.
   * For non-Raspberry Pi development, unit/integration testing, and running
     against the hardware simulator (``aquarium_test_server``), see
     :doc:`/development/dev_environment`.

Hardware Prerequisites
======================

* **Raspberry Pi 4 (or newer) with at least 4 GB RAM:** Required to host both
  the permanent live-telemetry RAM-disk and the temporary RAM-disk used during
  on-device Rust compilation without exhausting memory. Verified reference
  configuration (``free -h``):

  .. code-block:: text

                     total        used        free      shared  buff/cache   available
     Mem:            3.7Gi       404Mi       2.4Gi        38Mi       891Mi       3.2Gi
     Swap:            99Mi          0B        99Mi

* **RAM-disk requirement (mandatory):** Both the live-telemetry exchange with
  Apache/PHP (permanent ``tmpfs``) and on-device Rust compilation (temporary
  ``tmpfs``) must run on RAM-disks to protect the Raspberry Pi SD card from
  excessive write wear.

1. Prepare Raspberry Pi OS & Hardware Interfaces
================================================

Update the base system:

.. code-block:: bash

   sudo apt update && sudo apt full-upgrade -y

Enable the required Raspberry Pi hardware interfaces via ``sudo raspi-config``
(**Interface Options**) or by editing ``/boot/firmware/config.txt`` (older
releases: ``/boot/config.txt``), then reboot:

* **1-Wire** (``dtoverlay=w1-gpio``) — DS18B20 water temperature sensor.
* **I2C** (``dtparam=i2c_arm=on``) — Atlas Scientific pH, conductivity, and
  water temperature probes.
* **SPI** (``dtparam=spi=on``) — optional WS2818 RGB status LED.
* **Hardware Watchdog** (``dtparam=watchdog=on``) — exposes ``/dev/watchdog``
  for stall recovery (see :doc:`/hardware/hw_watchdog`).

If you plan to run ``aquarium_control`` or ``aquarium_commissioning`` as a
non-root user, add that user to the hardware groups and re-login:

.. code-block:: bash

   sudo usermod -aG dialout,gpio,i2c,spi "$USER"

2. Install System Packages & Rust Toolchain
===========================================

Install the build toolchain, runtime services (MariaDB, Apache 2, PHP), and
helper utilities required by the setup scripts:

.. code-block:: bash

   sudo apt install -y \
     build-essential curl git libssl-dev pkg-config libudev-dev \
     apache2 php php-mysql mariadb-server mariadb-client \
     python3 python3-bcrypt acl

Install the Rust toolchain via ``rustup``:

.. code-block:: bash

   curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
   source "$HOME/.cargo/env"
   rustc --version

As of December 2026, the verified Rust toolchain version is
``rustc 1.100.1 (20ddd0171 2026-11-25)``.

3. Clone the GitHub Repositories
================================

Create a workspace directory (for example ``/usr/local/src/aquariumcontrol-workspace``,
owned by your build user) and clone the repositories required for Raspberry Pi
operation. See :doc:`repositories` for the complete multi-repository layout and
the umbrella submodule option.

.. code-block:: bash

   sudo mkdir -p /usr/local/src/aquariumcontrol-workspace
   sudo chown "$USER":"$USER" /usr/local/src/aquariumcontrol-workspace
   cd /usr/local/src/aquariumcontrol-workspace

   git clone https://github.com/aquariumcontrol/aquariumcontrol-core.git
   git clone https://github.com/aquariumcontrol/aquariumcontrol-database.git
   git clone https://github.com/aquariumcontrol/aquariumcontrol-api.git
   git clone https://github.com/aquariumcontrol/aquariumcontrol-website.git

4. Build and Install ``aquariumcontrol-core``
=============================================

``aquariumcontrol-core`` contains all three operational Rust binaries in one
repository:

* ``aquarium_control`` — real-time control daemon
* ``aquarium_client`` — POSIX message queue CLI client (also invoked by the PHP
  REST API)
* ``aquarium_commissioning`` — interactive hardware commissioning TUI

Build release binaries with Raspberry Pi and Controllino hardware support
enabled using a **mandatory temporary RAM-disk** for ``CARGO_TARGET_DIR`` so
intermediate Cargo/LLVM build artifacts do not wear out the SD card:

.. code-block:: bash

   # 1. Mount a temporary RAM-disk for Cargo build artifacts
   sudo mkdir -p /mnt/cargo-ramdisk
   sudo mount -t tmpfs -o size=2G,uid="$(id -u)",gid="$(id -g)" tmpfs /mnt/cargo-ramdisk

   # 2. Build release binaries into the temporary RAM-disk
   cd /usr/local/src/aquariumcontrol-workspace/aquariumcontrol-core
   CARGO_TARGET_DIR=/mnt/cargo-ramdisk cargo build --release --features "target_hw controllino_hw"

.. tip::
   * If you drive relays via direct Raspberry Pi GPIO instead of a Controllino
     MEGA over USB serial, omit ``controllino_hw`` and build with
     ``--features target_hw``.
   * If peak compiler memory gets tight on a 4 GB Raspberry Pi, limit parallel
     rustc jobs with ``-j 2``.

Install the compiled binaries and default configuration file, then **unmount
and remove** the temporary compilation RAM-disk so all memory is freed for
normal operation:

.. code-block:: bash

   sudo install -m 0755 /mnt/cargo-ramdisk/release/aquarium_control /usr/local/bin/
   sudo install -m 0755 /mnt/cargo-ramdisk/release/aquarium_client /usr/local/bin/
   sudo install -m 0755 /mnt/cargo-ramdisk/release/aquarium_commissioning /usr/local/bin/

   sudo mkdir -p /etc/aquarium_control
   sudo cp config/aquarium_control.toml /etc/aquarium_control/aquarium_control.toml

   # Release the temporary compilation RAM-disk
   sudo umount /mnt/cargo-ramdisk
   sudo rmdir /mnt/cargo-ramdisk

5. Configure Permanent Telemetry RAM-Disk, Lock File & Message Queue
====================================================================

Live sensor and actuator values exchanged between ``aquarium_control`` and the
Apache/PHP REST API are written continuously to ``/var/local/aquarium-ctrl``.
Configuring this directory as a **permanent RAM-disk** (``tmpfs``) is
mandatory to prevent SD card wear.

1. Create the mount point and add a permanent ``tmpfs`` entry to
   ``/etc/fstab``:

   .. code-block:: bash

      sudo mkdir -p /var/local/aquarium-ctrl
      echo 'tmpfs /var/local/aquarium-ctrl tmpfs defaults,noatime,nosuid,size=16m 0 0' | sudo tee -a /etc/fstab
      sudo mount -a
      sudo chmod 0755 /var/local/aquarium-ctrl

   Verify the mount with ``df -h /var/local/aquarium-ctrl`` (filesystem type
   must be ``tmpfs``).

2. Create the log file, initialized PID lock file, and operational POSIX
   message queue matching ``/etc/aquarium_control/aquarium_control.toml``:

   .. code-block:: bash

      # Application log file (matches [logger])
      sudo touch /var/log/aquarium.log

      # PID lock file — MUST be initialized to 0 (an empty file aborts startup)
      echo 0 | sudo tee /var/local/aquarium-ctrl.pid > /dev/null

      # Operational POSIX message queue (must be writable by www-data for API commands)
      sudo touch /dev/mqueue/aquarium_control.6UXp
      sudo chmod o+rwx /dev/mqueue/aquarium_control.6UXp

6. Install & Initialize the MariaDB Database
============================================

Ensure MariaDB is enabled and running, and increase ``wait_timeout`` in
``/etc/mysql/mariadb.conf.d/50-server.cnf`` under ``[mysqld]`` so long-lived
daemon connections do not time out (see :doc:`sql_database`):

.. code-block:: ini

   [mysqld]
   wait_timeout = 100000

Restart MariaDB, create the operational database and user, and import the empty
schema from ``aquariumcontrol-database``:

.. code-block:: bash

   sudo systemctl enable --now mariadb
   sudo systemctl restart mariadb

   cd /usr/local/src/aquariumcontrol-workspace/aquariumcontrol-database
   sudo mysql -e "CREATE DATABASE IF NOT EXISTS aquarium;"
   sudo mysql aquarium < aquarium.sql
   sudo mysql -e "CREATE USER IF NOT EXISTS 'aquarium'@'localhost' IDENTIFIED BY '<strong_password>';"
   sudo mysql -e "GRANT ALL PRIVILEGES ON aquarium.* TO 'aquarium'@'localhost';"
   sudo mysql -e "FLUSH PRIVILEGES;"

Update ``db_name``, ``db_user``, and ``db_password`` in
``/etc/aquarium_control/aquarium_control.toml`` to match the credentials above.

Register the Binary Version Hash
--------------------------------

On startup, ``aquarium_control`` compares its semantic version and SHA-256
executable hash against the lowercase ``version`` table in MariaDB (issuing a
warning or aborting startup on mismatch depending on configuration). Retrieve
the values and insert them into the database:

.. code-block:: bash

   aquarium_control --version

Using the ``Major``, ``Minor``, ``Build``, and ``Hash`` values printed above:

.. code-block:: bash

   sudo mysql aquarium -e "DELETE FROM version; INSERT INTO version (major, minor, build, hash) VALUES (<major>, <minor>, <build>, '<sha256_hash>');"

Populate Initial Data & Retention Events
----------------------------------------

Run the interactive database setup script to create API users, Balling pump
configurations, heating/ventilation setpoints, and default actuator schedules
(see :doc:`sql_database`), and install the automated retention cleanup events
(see :doc:`db_event_cleanup`):

.. code-block:: bash

   sudo bash /usr/local/src/aquariumcontrol-workspace/aquariumcontrol-database/aquariumcontrol_database_setup.sh
   sudo bash /usr/local/src/aquariumcontrol-workspace/aquariumcontrol-database/aquariumcontrol_database_cleanup_setup.sh

7. Install the REST API & Dynamic Webpage
=========================================

Deploy the PHP REST API (``aquariumcontrol-api``) and the browser dashboard
(``aquariumcontrol-website``) into Apache's document root ``/var/www/html``:

.. code-block:: bash

   sudo mkdir -p /var/www/html/images /var/www/html/js

   # PHP REST API
   sudo cp /usr/local/src/aquariumcontrol-workspace/aquariumcontrol-api/{api.php,db.php,functions.php} /var/www/html/

   # Dynamic Webpage assets
   sudo cp /usr/local/src/aquariumcontrol-workspace/aquariumcontrol-website/*.html /var/www/html/
   sudo cp /usr/local/src/aquariumcontrol-workspace/aquariumcontrol-website/images/*.png /var/www/html/images/

   # Third-party frontend JavaScript libraries
   sudo curl -sL https://cdnjs.cloudflare.com/ajax/libs/Chart.js/2.9.4/Chart.min.js -o /var/www/html/js/Chart.min.js
   sudo curl -sL https://cdnjs.cloudflare.com/ajax/libs/moment.js/2.29.1/moment.min.js -o /var/www/html/js/moment.min.js
   sudo curl -sL https://unpkg.com/vue@3/dist/vue.global.prod.js -o /var/www/html/js/vue.global.prod.js

   sudo chown -R www-data:www-data /var/www/html
   sudo chmod -R 0755 /var/www/html

Update ``$db_name``, ``$db_user``, and ``$db_pass`` in ``/var/www/html/db.php``
to match your MariaDB credentials, then enable and restart Apache:

.. code-block:: bash

   sudo systemctl enable --now apache2
   sudo systemctl restart apache2

See :doc:`dynamic_webpage` and :doc:`/development/rest_api` for browser usage
and endpoint details.

8. Commission Hardware & Start the System
=========================================

1. **Flash the Controllino firmware** (if using a Controllino MEGA) following
   :doc:`/development/controllino_firmware`.
2. **Verify sensors and relays** using the interactive commissioning tool
   (with ``aquarium_control`` stopped — see :doc:`commissioning`):

   .. code-block:: bash

      sudo aquarium_commissioning /etc/aquarium_control/aquarium_control.toml

3. **Smoke-test the control daemon** interactively:

   .. code-block:: bash

      sudo aquarium_control /etc/aquarium_control/aquarium_control.toml

   Verify that ``/var/local/aquarium-ctrl/`` is populated, no startup errors
   appear in ``/var/log/aquarium.log``, and the dashboard loads at
   ``http://<raspberry-pi-ip>/index.html``.
4. **Enable automatic startup on boot** via ``systemd`` as described in
   :doc:`systemd_autostart` (which resets ``/var/local/aquarium-ctrl.pid`` to
   ``0`` and recreates ``/dev/mqueue/aquarium_control.6UXp`` on every boot).

9. Stopping the System
======================

To stop a running ``aquarium_control`` daemon cleanly (for example before
running ``aquarium_commissioning``, updating the binary, or performing
maintenance), use ``systemd``:

.. code-block:: bash

   sudo systemctl stop aquarium_control.service

``systemd`` sends ``SIGTERM`` to the service's control group and waits until
the process has exited. ``aquarium_control``'s signal handler intercepts
``SIGTERM`` to execute a coordinated, phased shutdown:

* All control tasks and worker threads are stopped in dependency order,
  bringing actuators into their defined shutdown state and flushing pending
  daily heating statistics to MariaDB.
* The watchdog deactivation sequence (``V``) is written to ``/dev/watchdog``
  so the Raspberry Pi does not perform an unintended watchdog reboot after
  the daemon exits.
* The PID lock file (``/var/local/aquarium-ctrl.pid``) is reset to ``0``.

If ``aquarium_control`` was started **manually** outside ``systemd`` (for
example during smoke testing or debugging), stop it with ``Ctrl+C``
(``SIGINT``) in the foreground terminal, or send ``SIGTERM`` with ``killall``
if it was launched in the background:

.. code-block:: bash

   sudo killall aquarium_control

After stopping the daemon (wait a few seconds when using ``killall``, which
returns before shutdown finishes), verify that no instance remains running and
the lock file was cleared:

.. code-block:: bash

   pgrep -a aquarium_control
   cat /var/local/aquarium-ctrl.pid

``pgrep`` should produce no output and ``/var/local/aquarium-ctrl.pid`` should
contain ``0``.

.. warning::
   Do **not** force-kill the daemon with ``killall -9 aquarium_control``
   (``SIGKILL``). Bypassing the signal handler prevents watchdog deactivation
   (triggering a Raspberry Pi reboot if ``/dev/watchdog`` is active), skips
   orderly actuator shutdown, and leaves a stale PID in
   ``/var/local/aquarium-ctrl.pid`` that must be reset to ``0`` before the next
   start.

.. note::
   If ``killall`` is not installed on a minimal Debian image, install it via
   ``sudo apt install -y psmisc``.

