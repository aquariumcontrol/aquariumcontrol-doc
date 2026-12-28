=================================
Raspberry Pi (Main Control Unit)
=================================

The Raspberry Pi serves as the main control unit inside the
:doc:`control_cabinet`. It runs the Rust control daemon
(``aquarium_control``), the MariaDB database, the Apache/PHP REST API, and the
static web frontend, and connects directly to all physical sensors and the
external relay actuator.

Power Supply & Cabinet Integration
==================================

* **Power path:** The control cabinet's 12 V DC power supply feeds the custom
  sensor processing board mounted on the Raspberry Pi, which steps the 12 V DC
  supply down to the 5 V DC required by the Raspberry Pi
  (:doc:`control_cabinet`).
* **Host-to-actuator link:** A USB cable connects one Raspberry Pi USB port
  directly to the CONTROLLINO MEGA relay actuator
  (:doc:`arduino_relay_actuation`).

Hardware Interfaces
===================

AquariumControl uses six hardware/OS interfaces on the Raspberry Pi. Kernel
overlays (``/boot/firmware/config.txt``) and Linux device-group permissions
(``dialout``, ``gpio``, ``i2c``, ``spi``) are configured during OS setup
(:doc:`/operations/debian_linux`).

.. list-table::
   :header-rows: 1
   :widths: 15 24 37 24

   * - Interface
     - Linux Device / Overlay
     - Connected Hardware
     - Interface Spec
   * - **I2C**
     - ``/dev/i2c-1`` (GPIO 2 SDA, GPIO 3 SCL; ``dtparam=i2c_arm=on``)
     - Custom Atlas Scientific sensor carrier board: water temperature RTD
       (default ``0x66`` / 102), pH (``0x63`` / 99), conductivity
       (``0x64`` / 100)
     - :need:`INT__sensors_atlas_i2c`
   * - **1-Wire**
     - ``/sys/bus/w1/devices/28-*`` (default GPIO 4; ``dtoverlay=w1-gpio``)
     - DS18B20 digital temperature probes (water and/or ambient temperature)
     - :need:`INT__sensors_ds18b20_1wire`
   * - **GPIO (Sensors)**
     - ``rppal::gpio`` (BCM numbering)
     - Sump tank level switch input (default BCM GPIO 20;
       :doc:`water_level_sensor`); DHT22 ambient temperature/humidity sensor
       (default data BCM GPIO 11, switchable power-reset VCC BCM GPIO 17)
     - :need:`INT__sensors_tank_level_gpio`, :need:`INT__sensors_dht_gpio`
   * - **GPIO (Optional Relays)**
     - ``rppal::gpio`` (BCM numbering; only when ``use_gpio = true``)
     - Optional direct-GPIO relay fallback replacing the Controllino (default
       BCM GPIOs 4–8, 12–16, 18, 21, 26)
     - :need:`INT__relay_gpio`
   * - **SPI**
     - ``/dev/spidev0.0`` (``dtparam=spi=on``)
     - Optional WS2812B RGB status LED strip (3 LEDs for local visual status)
     - ``[ws2812b]`` in ``aquarium_control.toml``
   * - **USB Serial**
     - ``/dev/ttyACM0`` (9600 baud)
     - CONTROLLINO MEGA relay actuator PLC (:doc:`arduino_relay_actuation`)
     - :need:`INT__controllino_serial`
   * - **Network**
     - Ethernet / Wi-Fi
     - Local LAN connectivity for the REST API, Dynamic Webpage, Android/iOS
       apps, and SSH maintenance
     - :need:`INT__rest_api`

.. note::

   Exact BCM GPIO pin assignments, I2C slave addresses, SPI device paths, and
   1-Wire sensor IDs are not hard-coded; they are configured in
   ``aquarium_control.toml``.

.. _hardware-watchdog:

Hardware Watchdog
=================

The Raspberry Pi SoC includes an on-chip hardware watchdog timer
(``bcm2835_wdt``), enabled via ``dtparam=watchdog=on`` in
``/boot/firmware/config.txt`` and exposed through the standard
`Linux Watchdog API <https://docs.kernel.org/watchdog/watchdog-api.html>`_ at
``/dev/watchdog``.

Hardware Behavior
-----------------

* **Armed on first write:** Opening and writing the first heartbeat byte to
  ``/dev/watchdog`` starts the SoC hardware countdown timer.
* **15-second hardware reset timeout:** If the kernel/application fails to write
  a heartbeat within 15 seconds (e.g., due to a daemon deadlock, OS freeze, or
  unhandled crash), the Broadcom hardware timer forces an immediate hardware
  reboot of the Raspberry Pi.
* **Magic-close deactivation:** Writing the character ``V`` before
  closing ``/dev/watchdog`` disarms the hardware timer cleanly during orderly
  shutdown (``SIGTERM`` / ``SIGINT``). Terminating the daemon without writing
  ``V`` (for example via ``SIGKILL``) leaves the hardware timer armed and
  causes a reboot after 15 seconds.
* **Interaction with the Controllino:** Because the CONTROLLINO MEGA holds its
  current relay states autonomously for up to 3 minutes without host heartbeats
  (:need:`INT__controllino_serial`), a normal Raspberry Pi watchdog reboot
  (~30–60 s) recovers transparently without interrupting life-support pumps as
  long as ``aquarium_control`` restarts via ``systemd`` and resumes heartbeats
  within that window.

Related Software & Operations Documentation
===========================================

* **OS interface overlays, device groups, clean shutdown & manual watchdog
  reboot testing:** :doc:`/operations/debian_linux`
* **Watchdog & monitor software requirements:**
  :doc:`/_components/core/requirements/watchmen`
* **Core watchdog component & runtime task:**
  :doc:`/_components/core/components` (:need:`COMP__core__watchmen`) and
  :doc:`/_components/core/async_runtime`
