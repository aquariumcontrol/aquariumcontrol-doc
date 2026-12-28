==================
Water Level Sensor
==================

The water level sensor is a two-wire binary float switch mounted in the
aquarium sump to detect whether the sump water level is at or below its target
height.

.. figure:: /_assets/images/WaterLevelSensorInOperation.png
   :alt: Water level sensor mounted in the aquarium sump

   Water level sensor (float switch) mounted in operation in the sump

Hardware Overview & Mounting
============================

* **Sensor Type:** Marine-safe vertical mechanical float switch with a
  two-wire dry contact.
* **Mounting Location:** Installed inside the sump compartment where
  evaporation lowers the water level, using a bracket/holder fixed to the sump
  wall so the switch actuates at the nominal operating water height.
* **Cabinet Wiring:** Connected to a dedicated pair of DIN rail mount terminals
  in the :doc:`control_cabinet` and routed directly to a Raspberry Pi GPIO
  input (:doc:`raspberry_pi`).

Electrical Interface
====================

* **GPIO Input:** Connected to a Raspberry Pi GPIO input pin configured with
  its internal pull-up resistor enabled (default BCM GPIO 20, configurable via
  ``[gpio_handler] tank_level_switch`` in ``aquarium_control.toml``).
* **Signal Polarity:** A dry contact open/closed transition drives the input
  between ``HIGH`` (pull-up) and ``LOW`` (ground). By default, ``HIGH``
  represents normal/high water and ``LOW`` represents low water; physical
  switch orientation can be inverted via ``reverse_gpio_logic`` in
  ``aquarium_control.toml``.

Physical Operating Considerations
=================================

Operating a mechanical float switch in a saltwater sump introduces two physical
effects that must be accounted for by the control system:

* **Surface wave chatter:** Water turbulence in the sump can cause rapid
  momentary toggling around the switch threshold.
* **Salt creep and fouling:** Dried salt deposits or bio-fouling can prevent
  the float from moving freely, causing a stuck-low or stuck-high contact
  condition.

Both failure modes are mitigated in software through asymmetric signal
stabilization and refill volume/count safety limits.

Related System & Software Documentation
=======================================

* **GPIO signal contract & asymmetric debouncing:**
  :need:`INT__sensors_tank_level_gpio` (:doc:`/system/interfaces`)
* **Fresh water refill feature & rationale:** :need:`FEAT__water_refill`
  (:doc:`/system/features`)
* **Related operational hazards:** :need:`HAZ__water_overfill` and
  :need:`HAZ__thermal_runaway_heater` (:doc:`/system/hazards`)
* **Metering pump hardware:** :doc:`metering_pump`
* **Core sensor & refill requirements:**
  :doc:`/_components/core/requirements/sensors` and
  :doc:`/_components/core/requirements/water`
