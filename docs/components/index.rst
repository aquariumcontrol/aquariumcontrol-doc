======================
Software Documentation
======================

This section aggregates Level-2 software and firmware component specifications
(``sw_mod`` / ``MOD__``, ``comp`` / ``COMP__``), software requirements
(``sw_req`` / ``SW_REQ__``), and auto-extracted source/test traceability
anchors (``code_impl`` / ``IMPL__``, ``test_case`` / ``TC__``) from the
software and firmware repositories.

Component repositories remain pure native-build projects (no Python or Sphinx
installation inside them); ``scripts/sync_components.py`` copies each repository's
``docs/`` folder into the build-time staging directory ``docs/_components/`` and
extracts code/test trace annotations before ``sphinx-build`` runs.

For physical hardware components, electrical schematics, and ``HW_REQ__``
requirements, see :doc:`/_components/hardware/index`.

.. toctree::
   :maxdepth: 2

   /_components/core/index
   /_components/relayactuator/index
   /_components/database/index
   /_components/api/index
   /_components/website/index
   /_components/android/index
   /_components/ios/index
