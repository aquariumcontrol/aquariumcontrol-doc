=================
Release Dashboard
=================

Executive release-readiness dashboard aggregating **end-to-end linkage
statistics across all metamodel layers** (hazards, features, system & software
requirements, system & component architecture, interfaces, ADRs, implementation
traces, and tests) together with **per-component aggregated test execution
status and version freshness**.

All counts, percentages, and test statuses below are computed dynamically on
every Sphinx build from Sphinx-Needs metadata and each repository's recorded
``docs/test_results/latest.json`` (see :doc:`/development/test_recording`).

Release Readiness Snapshot
==========================

.. release-dashboard:: snapshot

Element Linkage Statistics Across All Levels
============================================

End-to-end linkage health across every layer of the AquariumControl metamodel
(:doc:`/metamodel/index`). For detailed gap tables and filterable traceability
matrices, see :doc:`/system/traceability`.

System Level (Risk, Features, Requirements, Architecture & Decisions)
---------------------------------------------------------------------

.. release-dashboard:: linkage-system

Component Level (Modules, Components, Component Architecture & Software Requirements)
-------------------------------------------------------------------------------------

.. release-dashboard:: linkage-component

Implementation & Verification Level
-----------------------------------

.. release-dashboard:: linkage-verification

Per-Component Artifact & Traceability Breakdown
===============================================

.. release-dashboard:: components

Aggregated Test Status by Component
===================================

Traceable Test Cases (``TC__``) by Component & Execution Result
---------------------------------------------------------------

Aggregated status of every traceable ``test_case`` need across unit,
integration, and manual levels. Each component links directly to its Component
Test Plan.

.. release-dashboard:: test-status

Recorded Native Test Suite Runs & Version Freshness
---------------------------------------------------

Full native test-runner counts (including non-traceable helper/screenshot tests)
and Git code-commit freshness automatically ingested from each repository's
``docs/test_results/latest.json`` (see :doc:`/development/test_recording` for
reproduction commands):

.. include:: /_components/verification_summary.inc

Release Attention Items
=======================

Failing Traceable Test Cases
----------------------------

Any traceable ``test_case`` currently reporting ``result == failed`` appears
below (empty when all executed traceable tests are green):

.. needtable::
   :filter: type == 'test_case' and result == 'failed'
   :columns: id; repo; test_level; title; result_text; fully_verifies
   :style: table

Related Engineering Views
-------------------------

* :doc:`/system/traceability` — Detailed missing-trace gap analysis, full
  searchable System → SW and SW → Code/Test traceability matrices, and safety
  interlock flow diagram.
* :doc:`/system/test_plan` — System-wide test strategy, four-tier verification
  pyramid, hazard-to-verification matrix, and release quality gates.
* :doc:`/development/test_recording` — CLI command reference to reproduce every
  component test suite and record version-linked results.
