=======================
Developer Documentation
=======================

Development environment setup, release procedures, and component-level architecture &
testing guides migrated from the AquariumControl MediaWiki documentation.

.. note::
   Component-specific pages below are kept here during the initial migration so all
   documentation remains accessible in one place. As each component repository enables
   its own local Sphinx + Sphinx-Needs build, its component-level pages and Level-2
   ``sw_req`` specifications should move into that repository's ``docs/`` folder and be
   linked back here via ``needs_external_needs``.

.. toctree::
   :maxdepth: 2

   dev_environment
   release_procedure
   control_application
   async_runtime
   temperature_gradient
   rest_api
   android_application
   shared_kmp_module
   ios_application
