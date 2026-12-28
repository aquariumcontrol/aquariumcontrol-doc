======================
Commissioning Software
======================

.. note::
   This page documents operator usage of ``aquarium_commissioning``. For
   component specifications, software requirements, architecture views, and
   source-level documentation, see :need:`COMP__core__commissioning`,
   :need:`SW_REQ__tools__commissioning_tui`, :doc:`/_components/core/index`,
   and :doc:`/_components/core/rustdoc`.

``aquarium_commissioning`` is an interactive Terminal User Interface (TUI) for
manually testing every sensor and actuator during initial hardware bring-up,
wiring verification, or maintenance — without activating automated control
loops or writing to MariaDB.

.. figure:: /_assets/images/Commissioning_software.png
   :alt: Snapshot of commissioning software

   Snapshot of the ``aquarium_commissioning`` TUI

Prerequisites & Safety Notes
============================

* **Stop the control daemon first:** ``aquarium_commissioning`` shares the
  PID lock file (``/var/local/aquarium-ctrl.pid``) and hardware interfaces
  (USB serial, I2C, GPIO) with ``aquarium_control``. It cannot run concurrently
  with the control daemon.
* **Linux with root privileges:** The tool must be built with the
  ``target_hw`` feature (see :doc:`debian_linux`) and executed on the Raspberry
  Pi via ``sudo``.
* **No software control interlocks:** Automated safety checks (low-water heater
  inhibit, refill volume/time limits, and temperature windows) are **not**
  active while commissioning. Observe physical hardware closely when switching
  actuators on (when using a Controllino MEGA, its independent ~1-minute
  hardware runtime guard for the refill pump and feeder remains active).

Starting the Tool
=================

Stop the running control service, then start ``aquarium_commissioning`` with
``sudo``:

.. code-block:: bash

   # 1. Stop the main control daemon
   sudo systemctl stop aquarium_control.service

   # 2. Launch with the default config (/etc/aquarium_control/aquarium_control.toml)
   sudo aquarium_commissioning

To use an alternative configuration file or print CLI help:

.. code-block:: bash

   sudo aquarium_commissioning /path/to/custom_config.toml
   sudo aquarium_commissioning --help

Screen Layout
=============

On launch, a centered **Usage Instructions** popup summarizes the keyboard
controls. Press any key to dismiss it and reveal the two-pane TUI:

* **Left pane — Actuators** (``Actuators (Space to Toggle)``): Lists all 13
  controllable outputs (``Skimmer``, ``MainPump1``, ``MainPump2``,
  ``AuxPump1``, ``AuxPump2``, ``Heater``, ``Ventilation``, ``RefillPump``,
  ``Feeder``, and ``PeristalticPump1``–``PeristalticPump4``) plus the optional
  RGB status ``Beacon`` when enabled in the ``.toml`` configuration.

  * Relay outputs display ``[ON]`` (green) or ``[OFF]`` (red). On startup,
    normally-on life-support devices (``Skimmer``, ``MainPump1``,
    ``MainPump2``, ``AuxPump1``, ``AuxPump2``) initialize to ``[ON]``;
    ``Ventilation`` initializes to ``[ON]`` for direct GPIO or ``[OFF]`` for
    Controllino; all other outputs start ``[OFF]``.
  * If enabled, ``Beacon`` cycles through ``[OFF]`` → ``[RED]`` → ``[GREEN]``
    → ``[BLUE]`` → ``[OFF]``.

* **Right pane — Sensors** (``Sensors``): Displays live sensor values updated
  continuously for:

  * ``WaterTemperature``
  * ``AmbientTemperature``
  * ``AmbientHumidity``
  * ``pH``
  * ``Conductivity``
  * ``TankLevelSwitchPosition`` (shown as ``High`` or ``Low``)

  Any sensor group disabled in the configuration file is shown as
  ``Disabled``.

Keyboard Controls
=================

.. list-table::
   :header-rows: 1
   :widths: 24 76

   * - Key
     - Action
   * - Any key *(on popup)*
     - Dismiss the startup Usage Instructions popup.
   * - ``↑`` / ``↓``
     - Move selection up or down in the actuator list (wraps around).
   * - ``Space``
     - Toggle the selected actuator between ``[ON]`` and ``[OFF]`` (or cycle
       the RGB ``Beacon`` through ``OFF``, ``RED``, ``GREEN``, and ``BLUE``).
   * - ``q``
     - Exit cleanly, restore the terminal, and clear the PID lock file.

Recommended Commissioning Checklist
===================================

1. Stop ``aquarium_control.service`` and launch ``sudo aquarium_commissioning``.
2. Dismiss the welcome popup and inspect the **Sensors** pane:

   * Verify water temperature, ambient temperature, ambient humidity, pH, and
     conductivity show plausible values.
   * Manually actuate the tank level float switch and confirm
     ``TankLevelSwitchPosition`` transitions cleanly between ``High`` and
     ``Low``.

3. Step through the **Actuators** pane with ``↑`` / ``↓`` and press ``Space``
   to toggle each relay briefly, confirming the physical socket/device matches
   the wiring documented in :doc:`/_components/hardware/control_cabinet`.
4. Return all test outputs (heater, refill pump, feeder, dosing pumps) to
   ``[OFF]``, press ``q`` to exit cleanly, and restart normal operation:

   .. code-block:: bash

      sudo systemctl start aquarium_control.service
