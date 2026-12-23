.. Migrated from MediaWiki page: Data_acquisition_of_water_temperature,_pH_and_conductivity

===========================================================
Data Acquisition of Water Temperature, pH, and Conductivity
===========================================================

The control system uses a set of sensors and related embedded circuits from Atlas Scientific:

* `Temperature sensor <https://atlas-scientific.com/probes/pt-1000-temperature-probe/>`_ and `related embedded circuit <https://atlas-scientific.com/embedded-solutions/ezo-rtd-temperature-circuit/>`_
* `pH sensor <https://atlas-scientific.com/probes/ph-probe/>`_ and `related embedded circuit <https://atlas-scientific.com/embedded-solutions/ezo-ph-circuit/>`_
* `Conductivity sensor <https://atlas-scientific.com/probes/conductivity-probe-k-1-0/>`_ and `related embedded circuit <https://atlas-scientific.com/embedded-solutions/ezo-conductivity-circuit/>`_

These sensors can be mounted on a `T3 board from whiteboxlabs <https://www.whiteboxes.ch/shop/whitebox-t3-for-raspberry-pi/>`_.
See `related documentation <https://www.whiteboxes.ch/docs/tentacle/t3-mkII/#/?id=introduction>`_ for further details.

The T3 board can be mounted on top of the Raspberry Pi.

The mounting of embedded circuits and T3 board does not require any soldering.

.. figure:: /_assets/images/WhiteBoxLabsT3InstalledOnRaspberryPi.png
   :alt: T3 board from WhiteBoxLabs with assembled circuits from Atlas Scientific mounted on top of a Raspberry Pi

   T3 board from WhiteBoxLabs with assembled circuits from Atlas Scientific mounted on top of a Raspberry Pi

`LEDs light up during communication with embedded circuits <http://laimburggasse.onthewifi.com/resources/ledslightingupduringread.MOV>`_
