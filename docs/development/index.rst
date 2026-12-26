=======================
Developer Documentation
=======================

Development environment setup, release procedures, and component-level architecture &
testing guides migrated from the AquariumControl MediaWiki documentation.

.. note::
   Component-level prose guides migrated from MediaWiki are kept here for convenience,
   while structured Level-2 component specifications (``comp``) and software requirements
   (``sw_req``) live inside each component repository's ``docs/`` directory and are
   aggregated centrally during builds (see :doc:`documentation_pipeline`).

.. toctree::
   :maxdepth: 2

   documentation_pipeline
   dev_environment
   release_procedure
   ram_usage_analysis
   control_application
   core_code_coverage
   controllino_firmware
   async_runtime
   temperature_gradient
   rest_api
   android_application
   shared_kmp_module
   ios_application
