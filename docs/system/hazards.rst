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
   :version: 1

   Continuous unmonitored activation of the fresh water refill pump can overflow the sump
   and drastically reduce saltwater salinity, endangering both household property and
   marine livestock.

.. hazard:: Thermal runaway heater
   :id: HAZ__thermal_runaway_heater
   :status: valid
   :severity: property
   :effect: Heating element overheats when dry, damaging the heater or causing burn injuries to humans touching the element.
   :root_cause: Heater remains energized while the sump water level is low or empty.
   :affects: FEAT__thermal_control
   :version: 1

   Operating the heater with an empty sump can damage the heating element or injure
   humans who touch the element.

.. hazard:: Overheating aquarium water
   :id: HAZ__overheating
   :status: valid
   :severity: livestock
   :effect: Water temperature rises above safe biological limits, stressing or killing corals and fish.
   :root_cause: Faulty temperature sensor reading, heater relay stuck ON, or insufficient surface cooling.
   :affects: FEAT__thermal_control
   :version: 1

   Uncontrolled heating or insufficient surface ventilation can raise the aquarium water
   temperature above safe biological limits, endangering marine livestock.

.. hazard:: Excessive evaporation emptying the refill tank
   :id: HAZ__excessive_evaporation
   :status: valid
   :severity: livestock
   :effect: Continuous ventilation causes excessive evaporation, quickly depleting the fresh water refill reservoir and leading to rising salinity or dry-running pumps.
   :root_cause: Overlapping heating and ventilation target temperature windows cause both actuators to work against each other, keeping surface ventilation permanently active.
   :affects: FEAT__thermal_control, FEAT__water_refill
   :version: 1

   If the heating and ventilation target temperature windows overlap, surface ventilation
   remains active continuously while fighting the heater. The resulting excessive
   evaporation can empty the fresh water refill tank rapidly.

.. hazard:: Relay Stuck Active After Controller Hang
   :id: HAZ__controller_hang_relay_stuck
   :status: valid
   :severity: livestock
   :effect: Dosing pump, refill pump, or heater remains active indefinitely if the Raspberry Pi software stalls.
   :root_cause: Process deadlock, kernel panic, or lost serial communication between Raspberry Pi and Controllino.
   :affects: FEAT__relay_actuation
   :version: 1

   If the control daemon stalls while an actuator relay is energized, both the Raspberry Pi
   hardware watchdog and the Controllino silence watchdog ("dead man's switch") must return
   the system to a safe state.

.. hazard:: Electrical Overcurrent, Transient Overvoltage, or Shock Hazard
   :id: HAZ__electrical_fault
   :status: valid
   :severity: electrical
   :effect: Short circuit, conductor overheating/fire, relay contact welding from inductive 230 V AC loads, or electric shock during cabinet maintenance.
   :root_cause: Missing all-pole mains isolation, un-fused actuator circuits, or direct switching of inductive 230 V AC pumps without transient overvoltage protection.
   :affects: FEAT__control_cabinet_hardware, HW_COMP__control_cabinet
   :version: 1

   Faulty actuator wiring, stalled 230 V AC / 12 V DC loads, inductive switching transients
   on mains pumps, or incomplete mains disconnection during service can damage electrical
   components, cause fire, or expose operators to hazardous 230 V AC voltage.
