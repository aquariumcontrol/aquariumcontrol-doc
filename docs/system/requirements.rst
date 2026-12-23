===================
System Requirements
===================

Level-1 end-to-end system requirements (``sys_req`` / ``SYS_REQ__``).

.. note::
   The 55 existing OpenFastTrace system requirements currently stored in
   ``aquariumcontrol-core/doc/req/sys/system_requirements.md`` should be migrated here
   incrementally so ``aquariumcontrol-doc`` becomes the single source of truth for
   Level-1 requirements across all 8 repositories. Below are starter examples showing
   the Sphinx-Needs format defined by ``metamodel/metamodel.yaml``.

.. sys_req:: Protect Against Refill Overfill
   :id: SYS_REQ__water__overfill_protection
   :reqtype: Functional
   :safety: property
   :security: NO
   :status: valid
   :satisfied_by: FEAT__water_refill
   :mitigates: HAZ__water_overfill
   :version: 1

   The control system shall protect against faulty tank level switches and excessive fresh
   water refills by enforcing maximum single-refill, hourly, and 24-hour volume and count
   limits and inhibiting further refill operations upon violation.

.. sys_req:: Inhibit Heater on Low Sump Water Level
   :id: SYS_REQ__thermal__heater_safety_interlock
   :reqtype: Functional
   :safety: property
   :security: NO
   :status: valid
   :satisfied_by: FEAT__thermal_control
   :mitigates: HAZ__thermal_runaway_heater
   :version: 1

   The control system shall inhibit the heater if the tank level switch reports a low water
   level for an extended configured period.

.. sys_req:: Abort Startup on Overlapping Heating and Ventilation Windows
   :id: SYS_REQ__thermal__distinct_temperature_windows
   :reqtype: Functional
   :safety: livestock
   :security: NO
   :status: valid
   :satisfied_by: FEAT__thermal_control
   :mitigates: HAZ__excessive_evaporation
   :version: 1

   Upon startup, the control system shall check whether the target temperature windows for
   heating and ventilation overlap, and shall abort startup if an overlap is detected.

.. sys_req:: Guard System Liveness with Hardware Watchdogs
   :id: SYS_REQ__watchmen__hardware_watchdog
   :reqtype: Operational
   :safety: livestock
   :security: NO
   :status: valid
   :satisfied_by: FEAT__relay_actuation
   :mitigates: HAZ__controller_hang_relay_stuck
   :version: 1

   The control system shall periodically pet the Raspberry Pi hardware watchdog and send
   heartbeats to the Controllino relay actuator so that any software stall triggers a safe
   system reboot and returns relays to their safe default states.

Traceability Overview
=====================

.. needtable:: System Requirements Allocation
   :types: sys_req
   :columns: id, title, safety, security, status, satisfied_by, mitigates
   :style: table
