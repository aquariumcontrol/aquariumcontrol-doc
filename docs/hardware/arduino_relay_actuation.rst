.. Migrated from MediaWiki page: Arduino-based_relay_actuation

===========================================
Arduino-Based Relay Actuation (Controllino)
===========================================

AquariumControl offloads physical relay switching from the Raspberry Pi to an
external DIN-rail industrial PLC, the
`CONTROLLINO MEGA <https://www.controllino.com>`_ (Beans & Bits GmbH).

.. note::

   According to the manufacturer, Controllino is an industry-grade PLC based on
   open-source hardware/software (ATmega2560 / Arduino-compatible ecosystem). It
   is a derivative product and is not affiliated with Arduino. Technical support
   for the Controllino hardware must be directed to Beans & Bits GmbH.
   **This project is not affiliated with either Controllino or Arduino.**

Hardware Overview
=================

Key hardware characteristics of the CONTROLLINO MEGA used in the AquariumControl
cabinet:

* **Microcontroller:** AVR ATmega2560 (Arduino-compatible toolchain).
* **Power Supply:** 12 V DC supplied from the control cabinet's 12 V power
  supply unit.
* **Host Interface:** On-board USB-to-serial port connected to a Raspberry Pi
  USB port (typically enumerated as ``/dev/ttyACM0`` on Linux).
* **Outputs:**

  * **16 internal relay outputs** (``R0``–``R15``) with status LEDs, supporting
    both 12 V DC and 230 V AC switching circuits.
  * **24 digital outputs** (``D0``–``D23``) available for auxiliary low-voltage
    signaling.

* **USB DTR Reset Behavior:** As with standard AVR/Arduino USB-serial boards,
  opening the serial port from a host toggles DTR and triggers a hardware reset
  of the microcontroller. Any maintenance or test tool opening the USB port will
  therefore reset the board and cycle the outputs to their configured power-up
  states.

Electrical Integration in the Control Cabinet
=============================================

The Controllino is DIN-rail mounted inside the :doc:`control_cabinet` and acts
as the physical switching boundary between the Raspberry Pi and all 12 V DC and
230 V AC aquarium actuators.

Voltage Domains & Load Separation
---------------------------------

.. list-table::
   :header-rows: 1
   :widths: 24 38 38

   * - Voltage Domain
     - Connected Actuators
     - Cabinet Wiring Path
   * - **12 V DC**
     - Balling mineral dosing pumps (×4), fresh-water refill pump, ventilation
       fans (shared relay output, individual fuses)
     - 12 V DC supply → Controllino relay inputs → relay outputs → per-actuator
       fuses → DIN rail mount terminals
   * - **230 V AC (direct)**
     - Heater, fish feeder
     - 230 V AC supply → Controllino relay inputs → relay outputs → actuator
       fuse → power socket (heater) / DIN rail mount terminals (feeder)
   * - **230 V AC (via external overvoltage-protection relays)**
     - Protein skimmer, main pumps #1 and #2, auxiliary pumps #1 and #2
     - Controllino relay output → external transient-overvoltage-protection
       relay control coil → per-actuator fuse → power socket

See :doc:`control_cabinet` for the complete list of cabinet power, fusing,
terminal, and cable-routing requirements.

Switching Polarity & Default Pin States
---------------------------------------

Whether driving a Controllino relay output ``HIGH`` switches a connected
aquarium device **ON** or **OFF** depends on the physical wiring in the control
cabinet—specifically, whether the load is switched directly by an internal
Controllino relay or through a secondary external relay (and whether normally
open or normally closed contacts are used).

To align with this cabinet wiring during power-up, hardware reset, or
communication-loss fallback, the Controllino outputs initialize to the following
default electrical pin levels:

* ``R0``–``R9`` and ``R15`` → ``LOW``
* ``R10``–``R14`` → ``HIGH``

Relay-to-device channel assignments are configured in ``aquarium_control.toml``
(``[controllino_relay]``) rather than hard-coded in the relay hardware.

Related Software & Interface Documentation
==========================================

All serial protocol, firmware behavior, safety timers, build instructions, and
verification procedures are maintained in the component and interface
documentation:

* **Serial protocol, frame checksums, error codes & timing:**
  :need:`INT__controllino_serial` (:doc:`/system/interfaces`)
* **Firmware requirements (safe defaults, silence watchdog, runtime limiter):**
  :doc:`/_components/relayactuator/requirements/index`
* **Firmware compilation & flashing:**
  :doc:`/_components/relayactuator/firmware_build`
* **Hardware-in-the-loop (HIL) & bench verification:**
  :doc:`/_components/relayactuator/verification`
