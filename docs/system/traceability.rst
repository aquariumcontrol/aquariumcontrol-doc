=====================================
Traceability & Coverage Statistics
=====================================

Live end-to-end traceability statistics aggregated across ``aquariumcontrol-doc``
(Level 1: ``hazard``, ``sys_req``, ``feat``, ``sys_arc``, ``arc_int``, ``dec_rec``)
and onboarded component repositories — ``aquariumcontrol-core``,
``aquariumcontrol-relayactuator``, ``aquariumcontrol-database``,
``aquariumcontrol-api``, ``aquariumcontrol-website``,
``aquariumcontrol-android``, ``aquariumcontrol-ios``, and
``aquariumcontrol-hardware`` (Level 2: ``sw_mod``, ``comp``, ``comp_arc``,
``sw_req``, ``hw_comp``, ``hw_req``, ``code_impl``, and ``test_case``).

All counts and percentages below are computed dynamically by Sphinx-Needs on every
documentation build.

Coverage Summary
================

.. list-table::
   :header-rows: 1
   :widths: 34 14 16 16 20

   * - Traceability Metric
     - Total
     - Covered
     - Missing
     - Coverage
   * - Operational Hazards mitigated (``HAZ__`` ← ``SYS_REQ__`` / ``SW_REQ__`` / ``HW_REQ__``)
     - :need_count:`type == 'hazard'`
     - :need_count:`type == 'hazard' and (len(mitigates_back) > 0 or len(mitigated_by) > 0)`
     - :need_count:`type == 'hazard' and len(mitigates_back) == 0 and len(mitigated_by) == 0`
     - :need_count:`type == 'hazard' and (len(mitigates_back) > 0 or len(mitigated_by) > 0) ? type == 'hazard'` %
   * - System Requirements derived (``SYS_REQ__`` → ``SW_REQ__`` / ``HW_REQ__``)
     - :need_count:`type == 'sys_req'`
     - :need_count:`type == 'sys_req' and len(derived_from_back) > 0`
     - :need_count:`type == 'sys_req' and len(derived_from_back) == 0`
     - :need_count:`type == 'sys_req' and len(derived_from_back) > 0 ? type == 'sys_req'` %
   * - Software Requirements implemented (``SW_REQ__`` ← ``IMPL__``)
     - :need_count:`type == 'sw_req' and 'needs_impl' in tags`
     - :need_count:`type == 'sw_req' and 'needs_impl' in tags and len(implements_back) > 0`
     - :need_count:`type == 'sw_req' and 'needs_impl' in tags and len(implements_back) == 0`
     - :need_count:`type == 'sw_req' and 'needs_impl' in tags and len(implements_back) > 0 ? type == 'sw_req' and 'needs_impl' in tags` %
   * - Software Requirements unit-tested (``SW_REQ__`` ← ``TC__*_utest__*``)
     - :need_count:`type == 'sw_req' and 'needs_utest' in tags`
     - :need_count:`type == 'sw_req' and 'needs_utest' in tags and any('utest' in x for x in fully_verifies_back)`
     - :need_count:`type == 'sw_req' and 'needs_utest' in tags and not any('utest' in x for x in fully_verifies_back)`
     - :need_count:`type == 'sw_req' and 'needs_utest' in tags and any('utest' in x for x in fully_verifies_back) ? type == 'sw_req' and 'needs_utest' in tags` %
   * - Software Requirements integration-tested (``SW_REQ__`` ← ``TC__*_itest__*``)
     - :need_count:`type == 'sw_req' and 'needs_itest' in tags`
     - :need_count:`type == 'sw_req' and 'needs_itest' in tags and any('itest' in x for x in fully_verifies_back)`
     - :need_count:`type == 'sw_req' and 'needs_itest' in tags and not any('itest' in x for x in fully_verifies_back)`
     - :need_count:`type == 'sw_req' and 'needs_itest' in tags and any('itest' in x for x in fully_verifies_back) ? type == 'sw_req' and 'needs_itest' in tags` %

Recorded Verification Results & Version Linkage
===============================================

Per-component aggregated test execution status, version-linked
``docs/test_results/latest.json`` freshness checks, and ``VREP__*`` release
verification reports are published centrally on the
:doc:`/release_dashboard/index` (see :doc:`/development/test_recording` for
execution and recording instructions).

Artifact Inventory
==================

.. list-table::
   :header-rows: 1
   :widths: 45 20 35

   * - Artifact Type
     - Count
     - Source
   * - Operational Hazards (``hazard``)
     - :need_count:`type == 'hazard'`
     - ``aquariumcontrol-doc``
   * - System Features (``feat``)
     - :need_count:`type == 'feat'`
     - ``aquariumcontrol-doc``
   * - System Requirements (``sys_req``)
     - :need_count:`type == 'sys_req'`
     - ``aquariumcontrol-doc``
   * - System Architecture Views (``sys_arc``)
     - :need_count:`type == 'sys_arc'`
     - ``aquariumcontrol-doc``
   * - Architecture Interfaces (``arc_int``)
     - :need_count:`type == 'arc_int'`
     - ``aquariumcontrol-doc``
   * - Architecture Decision Records (``dec_rec``)
     - :need_count:`type == 'dec_rec'`
     - ``aquariumcontrol-doc``
   * - Component Architecture Views (``comp_arc``)
     - :need_count:`type == 'comp_arc'`
     - ``core``, ``android``, & ``ios`` ``docs/``
   * - Software Modules (``sw_mod``)
     - :need_count:`type == 'sw_mod'`
     - ``core``, ``relayactuator``, ``database``, ``api``, ``website``, ``android``, ``ios``
   * - Components (``comp``)
     - :need_count:`type == 'comp'`
     - ``core``, ``relayactuator``, ``database``, ``api``, ``website``, ``android``, ``ios``
   * - Software Requirements (``sw_req``)
     - :need_count:`type == 'sw_req'`
     - ``core``, ``relayactuator``, ``database``, ``api``, ``website``, ``android``, ``ios``
   * - Hardware Components (``hw_comp``)
     - :need_count:`type == 'hw_comp'`
     - ``aquariumcontrol-hardware``
   * - Hardware Requirements (``hw_req``)
     - :need_count:`type == 'hw_req'`
     - ``aquariumcontrol-hardware``
   * - Implementation Traces (``code_impl``)
     - :need_count:`type == 'code_impl'`
     - Auto-extracted from Rust, Arduino, PHP, Web JS, Kotlin/KMP, Swift
   * - Unit Tests (``test_case``, ``unit``)
     - :need_count:`type == 'test_case' and test_level == 'unit'`
     - Auto-extracted from Rust ``src/``, Android JUnit ``src/test/``, & iOS XCTest
   * - Integration Tests (``test_case``, ``integration``)
     - :need_count:`type == 'test_case' and test_level == 'integration'`
     - Rust ``tests/``, Controllino ``pytest`` HIL, & API Hurl ``tests/*.hurl``
   * - Manual / Bench Tests (``test_case``, ``manual``)
     - :need_count:`type == 'test_case' and test_level == 'manual'`
     - ``relayactuator``, ``database``, & ``website`` ``docs/``

Gap Analysis (Missing Traces)
=============================

Unmitigated Operational Hazards
-------------------------------

.. needtable::
   :filter: type == 'hazard' and len(mitigates_back) == 0 and len(mitigated_by) == 0
   :columns: id; title; severity; status
   :style: table

System Requirements Without Derived Software or Hardware Requirements
---------------------------------------------------------------------

.. needtable::
   :filter: type == 'sys_req' and len(derived_from_back) == 0
   :columns: id; title; safety; satisfied_by
   :style: table

Software Requirements Missing Implementation Traces
---------------------------------------------------

.. needtable::
   :filter: type == 'sw_req' and 'needs_impl' in tags and len(implements_back) == 0
   :columns: id; title; safety; derived_from
   :style: table

Software Requirements Missing Unit Tests
----------------------------------------

.. needtable::
   :filter: type == 'sw_req' and 'needs_utest' in tags and not any('utest' in x for x in fully_verifies_back)
   :columns: id; title; safety; derived_from
   :style: table

Software Requirements Missing Integration Tests
-----------------------------------------------

.. needtable::
   :filter: type == 'sw_req' and 'needs_itest' in tags and not any('itest' in x for x in fully_verifies_back)
   :columns: id; title; safety; derived_from
   :style: table

End-to-End Traceability Matrices
================================

System → Software & Hardware Requirements Matrix
------------------------------------------------

.. needtable::
   :types: sys_req
   :columns: id; title; safety; derived_from_back as "Derived Reqs"; mitigates
   :style: datatables

Software Requirements → Implementation & Verification Matrix
------------------------------------------------------------

.. needtable::
   :types: sw_req
   :columns: id; title; safety; derived_from as "System Req"; implements_back as "Code Impl"; fully_verifies_back as "Verifying Tests"
   :style: datatables

Hardware Requirements Allocation Matrix
---------------------------------------

.. needtable::
   :types: hw_req
   :columns: id; title; reqtype; safety; satisfied_by as "HW Component"; derived_from as "System Req"; fully_verifies_back as "Full Verif."; partially_verifies_back as "Partial Verif."
   :style: datatables

Safety Traceability Flow (Electrical, Watchdog & Thermal Interlocks)
====================================================================

.. needflow::
   :filter: type in ['hazard', 'sys_req', 'sw_req', 'hw_req'] and (safety != 'none' or type == 'hazard')
   :link_types: mitigates, derived_from
