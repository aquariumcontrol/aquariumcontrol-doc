===================
Operational Hazards
===================

This register captures the primary operational risks to aquarium livestock, household
property, and system security using the ``hazard`` need type defined in
``metamodel/metamodel.yaml``.

.. hazard:: Tank Overflow or Salinity Crash from Stuck Refill Pump
   :id: HAZ__water_overfill
   :status: valid
   :severity: property
   :effect: Sump overflow causing household water damage and/or freshwater dilution crashing tank salinity.
   :root_cause: Tank level switch stuck in LOW position or relay failure leaving refill pump permanently energized.
   :affects: FEAT__water_refill
   :mitigated_by: SYS_REQ__water__overfill_protection
   :version: 1

   Continuous unmonitored activation of the fresh water refill pump can overflow the sump
   and drastically reduce saltwater salinity, endangering both household property and
   marine livestock.

.. hazard:: Thermal Runaway Overheating Aquarium Water
   :id: HAZ__thermal_overheating
   :status: valid
   :severity: livestock
   :effect: Water temperature rises above safe biological limits, killing corals and fish, or heater runs dry in low sump level.
   :root_cause: Faulty temperature reading, heater relay stuck ON, or heater energized while sump water level is low.
   :affects: FEAT__thermal_control
   :mitigated_by: SYS_REQ__thermal__heater_safety_interlock
   :version: 1

   Uncontrolled heating or operating the heater with an empty sump can overheat the
   aquarium or damage the heating element.

.. hazard:: Relay Stuck Active After Controller Hang
   :id: HAZ__controller_hang_relay_stuck
   :status: valid
   :severity: livestock
   :effect: Dosing pump, refill pump, or heater remains active indefinitely if the Raspberry Pi software stalls.
   :root_cause: Process deadlock, kernel panic, or lost serial communication between Raspberry Pi and Controllino.
   :affects: FEAT__relay_actuation
   :mitigated_by: SYS_REQ__watchmen__hardware_watchdog
   :version: 1

   If the control daemon stalls while an actuator relay is energized, both the Raspberry Pi
   hardware watchdog and the Controllino silence watchdog ("dead man's switch") must return
   the system to a safe state.
