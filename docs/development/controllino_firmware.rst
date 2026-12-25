================================
Controllino Firmware Development
================================

This guide covers setting up the Arduino IDE to verify, build, and upload the
Controllino relay actuator firmware maintained in the
``aquariumcontrol-relayactuator`` repository (:need:`MOD__relayactuator`).

For the serial protocol contract, dynamic sequence views, and hardware overview,
see :need:`INT__controllino_serial`,
:need:`SYS_ARC__relays__controllino_interaction`, and
:doc:`/hardware/arduino_relay_actuation`.

Sketch Layout & Target Board
============================

* **Sketch path:** ``aquariumcontrol-relayactuator/AquariumControllino/AquariumControllino.ino``
  (the Arduino IDE requires the ``.ino`` file to reside inside a folder of the
  same name).
* **Target board:** **CONTROLLINO MEGA** (FQBN:
  ``CONTROLLINO_Boards:avr:controllino_mega``), which provides all 16 relays
  (``R0..R15``) and 24 digital outputs (``D0..D23``) referenced by the sketch.

Arduino IDE Prerequisites
=========================

1. Install the CONTROLLINO Board Package
----------------------------------------

Add the Controllino board index URL in Arduino IDE Preferences and install the
**CONTROLLINO Boards** package via **Boards Manager**
(``Tools → Board → Boards Manager…``), then select **CONTROLLINO MEGA**.

2. Install the ``CONTROLLINO`` Library
--------------------------------------

The board package alone does **not** include the ``Controllino.h`` header;
verifying the sketch without the library fails with:

.. code-block:: text

   fatal error: Controllino.h: No such file or directory
    #include <Controllino.h>

Install the library in the Arduino IDE:

1. Open **Library Manager** (``Tools → Manage Libraries…`` or ``⇧⌘I`` on macOS).
2. Search for **``CONTROLLINO``** (official library by **CONTROLLINO**).
3. Click **Install**.

3. Apple Silicon macOS: Install Rosetta 2
-----------------------------------------

Arduino's bundled AVR toolchain (``avr-gcc`` ``7.3.0-atmel3.6.1-arduino7``) is
shipped as an Intel ``x86_64`` executable. On Apple Silicon (ARM64) Macs without
Rosetta 2 installed, verifying or compiling the sketch fails with:

.. code-block:: text

   fork/exec .../avr-gcc/7.3.0-atmel3.6.1-arduino7/bin/avr-g++: bad CPU type in executable

Install Rosetta 2 once from the macOS terminal:

.. code-block:: bash

   softwareupdate --install-rosetta --agree-to-license

After installation completes, ``avr-g++`` and ``avrdude`` run transparently
under Rosetta 2 from the Arduino IDE.

Verifying & Uploading
=====================

1. Open ``aquariumcontrol-relayactuator/AquariumControllino/AquariumControllino.ino``
   in the Arduino IDE.
2. Confirm **Board** is set to **CONTROLLINO MEGA**.
3. Under **Tools → Port**, select the Controllino USB serial port — on macOS it
   appears as ``/dev/cu.usbmodem…`` (for example ``/dev/cu.usbmodem12201``; you
   can list attached ports with ``ls /dev/cu.*``).

   .. warning::

      Do **not** leave **Port** set to ``/dev/cu.debug-console`` (macOS's
      built-in kernel debug console), which causes ``avrdude`` uploads to fail
      with ``stk500v2_ReceiveMessage(): timeout``.

4. Click **Verify** to compile, then **Upload** to flash the firmware.
5. After flashing, execute the hardware bench verification cases documented
   under :doc:`/_components/relayactuator/verification` (or test relays manually
   using ``aquarium_commissioning`` with ``aquarium_control`` stopped).
