.. _aquariumcontrol_metamodel:

=======================================
AquariumControl Documentation Metamodel
=======================================

This document defines the Sphinx-Needs metamodel for **AquariumControl**, inspired by the
Eclipse S-CORE ``docs-as-code`` metamodel (`score_metamodel/metamodel.yaml`) and adapted to
the scope, safety profile, and polyglot multi-repository architecture of AquariumControl.

The machine-readable definition lives in ``metamodel/metamodel.yaml`` (validated against
``metamodel/metamodel-schema.json``) and is loaded directly by Sphinx in ``docs/conf.py``.

Comparison: Eclipse S-CORE vs. AquariumControl
==============================================

.. list-table::
   :header-rows: 1
   :widths: 18 32 32 18

   * - Dimension
     - Eclipse S-CORE
     - AquariumControl
     - Adaptation
   * - **Domain & Team**
     - Multi-organization automotive middleware platform (hundreds of contributors, C++/Rust modules).
     - Single-owner / small-team full-stack saltwater aquarium automation (**8 repos**: Rust, SQL, PHP, JS, Kotlin/KMP, Swift, Arduino C, Bash/Debian).
     - Reduce ~45 S-CORE types to **16 focused types** (including ``hw_comp`` and ``hw_req``).
   * - **Safety & Certification**
     - ISO 26262 (QM / ASIL-B), ISO/SAE 21434 cybersecurity, ASPICE 4.0, ISO/PAS 8926 tool qualification.
     - No regulatory certification; practical **livestock & household property safety** (preventing tank flood, heater runaway, dosing overdose, relay hang) + basic API auth.
     - Drop certification/process types (``std_*``, ``wf__``, ``gd_*``, ``wp__``, ``rl__``, ``tsf``, ``doc_tool``, formal FMEA/DFA/STRIDE). Replace ``QM/ASIL_B`` with ``none | livestock | property | electrical`` and a lightweight ``hazard`` type.
   * - **Build System**
     - Unified **Bazel** monorepo-style build (``docs.bzl``, ``bazel_module/target/type``).
     - **No Bazel** — each repository keeps its native build system (Cargo, Gradle, Xcode, PHP/Docker, Arduino, dpkg-deb, Make/Python).
     - Drop ``bazel_*`` options; add ``repo`` option. Component repos author plain Sphinx-Needs RST under ``docs/``, aggregated centrally by ``aquariumcontrol-doc`` (Option B).
   * - **Requirement Levels**
     - 3 core tiers (``stkh_req`` → ``feat_req`` → ``comp_req``) + ``aou_req``, ``gd_req``, ``tool_req``.
     - Existing 2-tier model (``sysreq`` → ``swreq``) across system and component repositories.
     - Keep **2 levels**: ``sys_req`` (central in ``aquariumcontrol-doc``) → ``sw_req`` (distributed per repo).
   * - **Narrative Docs**
     - Process guides + manuals mixed with workproducts.
     - Hardware setup, operations/systemd, developer setup, release guides.
     - Plain RST/MyST prose for guides; optional ``doc_guide`` anchor only when explicit linking is needed.

Requirement Levels and Repository Distribution
==============================================

How Many Requirement Levels Are Necessary?
------------------------------------------

* **1 level (flat)** is too coarse: end-to-end capabilities (e.g. *remote feed execution* or *fresh water refill with overfill protection*) span multiple repositories (iOS, Android/KMP, Webpage, PHP REST API, MariaDB, Rust Core, Controllino).
* **3 levels** (``stkh_req`` → ``feat_req`` → ``comp_req`` as in S-CORE) add unnecessary bureaucracy when stakeholder, system architect, and developer are the same person/small team — duplicating requirements between stakeholder and feature layers.
* **2 levels** (``sys_req`` → ``sw_req``) are the optimal fit:

  1. **Level 1 — System Requirements** (``sys_req``, prefix ``SYS_REQ__``):
     Owned centrally in ``aquariumcontrol-doc``. Expresses end-to-end user, operational, and
     livestock/property safety behavior across hardware, backend, database, and UI clients.
  2. **Level 2 — Software Requirements** (``sw_req``, prefix ``SW_REQ__``):
     Owned locally in each component repository's ``docs/`` folder. Expresses concrete,
     testable implementation requirements derived from ``sys_req`` (via ``derived_from``).

Distribution Across Repositories (Without Bazel)
------------------------------------------------

.. list-table::
   :header-rows: 1
   :widths: 26 16 28 30

   * - Repository
     - Native Build
     - Owns These Need Types
     - Exports / Consumes
   * - ``aquariumcontrol-doc`` (hub)
     - Sphinx (Make/Python)
     - ``hazard``, ``sys_req``, ``feat``, ``sys_arc``, system ``dec_rec``, hardware/ops ``doc_guide``
     - Syncs component ``docs/``, extracts code/test traces, runs single-pass Sphinx build, exports ``needs.json`` and traceability dashboards.
   * - ``aquariumcontrol-core``
     - Cargo (Rust)
     - ``sw_mod``, ``comp``, ``sw_req``, ``comp_arc``, ``arc_int`` (mqueue, RAM-disk, TCP sim), auto-extracted ``code_impl`` & ``test_case``, ``ver_report``
     - Pure Rust repo (no local Sphinx). Plain RST in ``docs/`` + Rust trace tags in ``src/`` and ``tests/``.
   * - ``aquariumcontrol-database``
     - SQL / Shell
     - ``comp``, ``sw_req``, ``arc_int`` (MariaDB schema)
     - Consumes hub ``needs.json``; exports own ``needs.json``.
   * - ``aquariumcontrol-api``
     - PHP / Docker / Hurl
     - ``sw_mod``, ``comp``, ``sw_req``, auto-extracted ``code_impl`` (PHP) & ``test_case`` (Hurl + JUnit XML)
     - Plain RST in ``docs/``, PHP ``// [impl->...]`` tags, and Hurl ``# [itest->...]`` integration tests.
   * - ``aquariumcontrol-website``
     - Static HTML / Vue 3
     - ``sw_mod``, ``comp`` (8 pages), ``sw_req``, auto-extracted ``code_impl`` (JS), manual ``test_case``
     - Plain RST in ``docs/``, JS ``// [impl->...]`` tags, plus static Website-to-API contract check.
   * - ``aquariumcontrol-android``
     - Gradle / KMP
     - ``sw_mod``, ``comp`` (13 modules incl. ``:shared``), ``comp_arc``, ``sw_req``, auto-extracted ``code_impl`` (Kotlin) & ``test_case`` (JUnit + XML)
     - Plain RST in ``docs/``, Kotlin ``// [impl->...]`` & ``// [utest->...]`` tags, plus static ``WebApiUrls.kt``-to-API check.
   * - ``aquariumcontrol-ios``
     - Xcode / Swift
     - ``sw_mod``, ``comp`` (12 UI/bridge folders), ``comp_arc``, ``sw_req``, auto-extracted ``code_impl`` (Swift) & ``test_case`` (XCTest)
     - Plain RST in ``docs/``, Swift ``// [impl->...]`` & ``// [utest->...]`` tags; consumes ``:shared`` via ``INT__kmp_shared_bridge``.
   * - ``aquariumcontrol-relayactuator``
     - Arduino CLI/IDE
     - ``sw_mod``, ``comp``, ``sw_req``, auto-extracted ``code_impl`` & ``test_case`` (HIL ``pytest``)
     - Plain RST in ``docs/``, C++ ``// [impl->...]`` & Python ``# [itest->...]`` tags.
   * - ``aquariumcontrol-hardware``
     - RST / draw.io / SVG
     - ``hw_comp``, ``hw_req``, hardware photos & electrical schematics
     - Plain RST in ``docs/`` synced into ``_components/hardware/`` by ``aquariumcontrol-doc``.
   * - ``aquariumcontrol-debian``
     - ``dpkg-deb`` / Bash
     - ``comp``, ``sw_req``, ops ``doc_guide``
     - Consumes hub ``needs.json``.

Metamodel Overview Diagram
==========================

The Graphviz source is maintained in ``metamodel/metamodel.dot`` (rendered below and also
available as ``metamodel/metamodel.svg`` / ``metamodel/metamodel.png``).

.. image:: /_assets/metamodel/metamodel.svg
   :alt: AquariumControl Sphinx-Needs Metamodel Diagram
   :width: 100%

Metamodel Element Linkages
==========================

Each diagram below is automatically generated from ``metamodel/metamodel.yaml``
(via ``scripts/generate_element_diagrams.py``) and shows a single metamodel element
(highlighted in bold) together with its direct incoming and outgoing linkages.
Solid arrows indicate **mandatory** links; dashed arrows indicate **optional** links.

``hazard`` (``HAZ__``)
----------------------

.. figure:: /_assets/metamodel/elements/hazard.svg
   :alt: Incoming and outgoing linkages of hazard (HAZ__)
   :align: center

   Operational Hazard — incoming and outgoing linkages.

``sys_req`` (``SYS_REQ__``)
---------------------------

.. figure:: /_assets/metamodel/elements/sys_req.svg
   :alt: Incoming and outgoing linkages of sys_req (SYS_REQ__)
   :align: center

   System Requirement — incoming and outgoing linkages.

``feat`` (``FEAT__``)
---------------------

.. figure:: /_assets/metamodel/elements/feat.svg
   :alt: Incoming and outgoing linkages of feat (FEAT__)
   :align: center

   System Feature — incoming and outgoing linkages.

``sys_arc`` (``SYS_ARC__``)
---------------------------

.. figure:: /_assets/metamodel/elements/sys_arc.svg
   :alt: Incoming and outgoing linkages of sys_arc (SYS_ARC__)
   :align: center

   System Architecture View — incoming and outgoing linkages.

``sw_req`` (``SW_REQ__``)
-------------------------

.. figure:: /_assets/metamodel/elements/sw_req.svg
   :alt: Incoming and outgoing linkages of sw_req (SW_REQ__)
   :align: center

   Software Requirement — incoming and outgoing linkages.

``sw_mod`` (``MOD__``)
----------------------

.. figure:: /_assets/metamodel/elements/sw_mod.svg
   :alt: Incoming and outgoing linkages of sw_mod (MOD__)
   :align: center

   Software Module — incoming and outgoing linkages.

``comp`` (``COMP__``)
---------------------

.. figure:: /_assets/metamodel/elements/comp.svg
   :alt: Incoming and outgoing linkages of comp (COMP__)
   :align: center

   Component — incoming and outgoing linkages.

``comp_arc`` (``COMP_ARC__``)
-----------------------------

.. figure:: /_assets/metamodel/elements/comp_arc.svg
   :alt: Incoming and outgoing linkages of comp_arc (COMP_ARC__)
   :align: center

   Component Architecture View — incoming and outgoing linkages.

``arc_int`` (``INT__``)
-----------------------

.. figure:: /_assets/metamodel/elements/arc_int.svg
   :alt: Incoming and outgoing linkages of arc_int (INT__)
   :align: center

   Architecture Interface — incoming and outgoing linkages.

``hw_comp`` (``HW_COMP__``)
---------------------------

.. figure:: /_assets/metamodel/elements/hw_comp.svg
   :alt: Incoming and outgoing linkages of hw_comp (HW_COMP__)
   :align: center

   Hardware Component — incoming and outgoing linkages.

``hw_req`` (``HW_REQ__``)
-------------------------

.. figure:: /_assets/metamodel/elements/hw_req.svg
   :alt: Incoming and outgoing linkages of hw_req (HW_REQ__)
   :align: center

   Hardware Requirement — incoming and outgoing linkages.

``dec_rec`` (``ADR__``)
-----------------------

.. figure:: /_assets/metamodel/elements/dec_rec.svg
   :alt: Incoming and outgoing linkages of dec_rec (ADR__)
   :align: center

   Architecture Decision Record — incoming and outgoing linkages.

``code_impl`` (``IMPL__``)
--------------------------

.. figure:: /_assets/metamodel/elements/code_impl.svg
   :alt: Incoming and outgoing linkages of code_impl (IMPL__)
   :align: center

   Code Implementation Trace — incoming and outgoing linkages.

``test_case`` (``TC__``)
------------------------

.. figure:: /_assets/metamodel/elements/test_case.svg
   :alt: Incoming and outgoing linkages of test_case (TC__)
   :align: center

   Test Case — incoming and outgoing linkages.

``ver_report`` (``VREP__``)
---------------------------

.. figure:: /_assets/metamodel/elements/ver_report.svg
   :alt: Incoming and outgoing linkages of ver_report (VREP__)
   :align: center

   Release Verification Report — incoming and outgoing linkages.

``doc_guide`` (``DOC__``)
-------------------------

.. figure:: /_assets/metamodel/elements/doc_guide.svg
   :alt: Incoming and outgoing linkages of doc_guide (DOC__)
   :align: center

   User or Developer Guide — incoming and outgoing linkages.

Base Options (Inherited by All Need Types)
==========================================

Defined under ``needs_types_base_options`` in ``metamodel/metamodel.yaml``:

.. list-table::
   :header-rows: 1
   :widths: 22 14 34 30

   * - Option
     - Required
     - Pattern
     - Purpose
   * - ``version``
     - Mandatory
     - ``^[0-9]+$``
     - Monotonic integer revision for requirement and artifact change tracking.
   * - ``repo``
     - Optional
     - ``^aquariumcontrol-(core|database|api|website|ios|android|relayactuator|debian|doc|e2e|hardware)$``
     - Owning repository (replaces S-CORE's ``bazel_*`` options).
   * - ``source_code_link``
     - Optional
     - GitHub URL or repo-relative ``path:line``
     - Traceability link to implementing code.
   * - ``testlink``
     - Optional
     - GitHub URL or repo-relative ``path:line``
     - Traceability link to verifying test file or report.

Need Types Reference
====================

Layer 1: Operational Risk / Hazard Analysis
-------------------------------------------

``hazard`` — Operational Hazard (Prefix: ``HAZ__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Lightweight risk item replacing S-CORE's automotive FMEA, DFA, and STRIDE analysis types.

* **Color:** ``#F8CECC`` | **Tags:** ``risk_analysis``
* **Mandatory options:** ``id`` (``^HAZ__[a-z0-9_]+$``), ``status`` (``draft|valid|invalid``), ``severity`` (``livestock|property|security|electrical``), ``effect``, ``content``, ``version``
* **Optional options:** ``root_cause``, ``mitigation_issue`` (GitHub issue URL)
* **Mandatory links:** ``affects`` → ``feat, sw_mod, comp, hw_comp``
* **Optional links:** ``mitigated_by`` → ``sys_req, sw_req, hw_req``

Layer 2: System Level (``aquariumcontrol-doc``)
-----------------------------------------------

``sys_req`` — System Requirement (Prefix: ``SYS_REQ__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Level-1 end-to-end requirement merging S-CORE's ``stkh_req`` and ``feat_req``.

* **Color:** ``#DAE8FC`` | **Tags:** ``requirement``, ``system_level``
* **Mandatory options:** ``id`` (``^SYS_REQ__[a-z0-9_]+__[a-z0-9_]+$``), ``reqtype`` (``Functional|Interface|Operational|Non-Functional``), ``safety`` (``none|livestock|property``), ``security`` (``YES|NO``), ``status`` (``draft|valid|invalid``), ``content``, ``version``
* **Optional options:** ``rationale``, ``valid_from``, ``valid_until``
* **Mandatory links:** ``satisfied_by`` → ``feat``
* **Optional links:** ``mitigates`` → ``hazard``

``feat`` — System Feature (Prefix: ``FEAT__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Cross-repository capability (e.g. fresh water refill, thermal control, Balling dosing, remote UI).

* **Color:** ``#FFF2CC`` | **Tags:** ``architecture_element``, ``system_level``
* **Mandatory options:** ``id`` (``^FEAT__[a-z0-9_]+$``), ``status``, ``safety``, ``security``, ``version``
* **Optional links:** ``provides`` → ``arc_int``, ``uses`` → ``arc_int``

``sys_arc`` — System Architecture View (Prefix: ``SYS_ARC__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

System-level static, dynamic, or deployment architecture view (merges S-CORE's ``feat_arc_sta`` and ``feat_arc_dyn``).

* **Color:** ``#FFF2CC`` | **Tags:** ``architecture_view``, ``system_level``
* **Mandatory options:** ``id`` (``^SYS_ARC__[a-z0-9_]+__[a-z0-9_]+$``), ``view_type`` (``static|dynamic|deployment``), ``status``, ``version``
* **Mandatory links:** ``belongs_to`` → ``feat``
* **Optional links:** ``includes`` → ``sw_mod, comp, arc_int``, ``fulfils`` → ``sys_req``

Layer 3: Component / Repository Level
-------------------------------------

``sw_req`` — Software Requirement (Prefix: ``SW_REQ__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Level-2 testable requirement owned by a specific repository.

* **Color:** ``#D5E8D4`` | **Tags:** ``requirement``, ``component_level``
* **Mandatory options:** ``id`` (``^SW_REQ__[a-z0-9_]+__[a-z0-9_]+$``), ``reqtype``, ``safety`` (``none|livestock|property``), ``security`` (``YES|NO``), ``status``, ``content``, ``version``
* **Optional options:** ``rationale``, ``verification_method`` (``unit_test|integration_test|system_test|inspection|demonstration``), ``valid_from``, ``valid_until``
* **Mandatory links:** ``satisfied_by`` → ``comp``
* **Optional links:** ``derived_from`` → ``sys_req``, ``mitigates`` → ``hazard``

``sw_mod`` — Software Module (Prefix: ``MOD__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Top-level deployable repository or software module (e.g. ``MOD__core``, ``MOD__api``,
``MOD__database``, ``MOD__relayactuator``) grouping its internal ``comp`` subsystems and
serving as the anchor for deployment views, release verification reports, and repo-wide ADRs.

* **Color:** ``#C8E6C9`` | **Tags:** ``architecture_element``, ``component_level``
* **Mandatory options:** ``id`` (``^MOD__[a-z0-9_]+$``), ``repo``, ``language``, ``status``, ``safety``, ``security``, ``version``
* **Optional links:** ``consists_of`` → ``comp``, ``implements`` → ``arc_int``, ``uses`` → ``arc_int``

``comp`` — Component (Prefix: ``COMP__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Software or firmware component inside a repository (e.g. ``COMP__CORE_REFILL``, ``COMP__REST_API``, ``COMP__KMP_SHARED``).

* **Color:** ``#D5E8D4`` | **Tags:** ``architecture_element``, ``component_level``
* **Mandatory options:** ``id`` (``^COMP__[a-z0-9_]+(__[a-z0-9_]+)?$``), ``repo``, ``language`` (``rust|kotlin|swift|php|javascript|sql|cpp_arduino|bash``), ``status``, ``safety``, ``security``, ``version``
* **Mandatory links:** ``belongs_to`` → ``feat``
* **Optional links:** ``implements`` → ``arc_int``, ``uses`` → ``arc_int``

``comp_arc`` — Component Architecture View (Prefix: ``COMP_ARC__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Component-level static, dynamic, or state-machine view (merges S-CORE's ``comp_arc_sta`` and ``comp_arc_dyn``).

* **Color:** ``#D5E8D4`` | **Tags:** ``architecture_view``, ``component_level``
* **Mandatory options:** ``id`` (``^COMP_ARC__[a-z0-9_]+__[a-z0-9_]+$``), ``view_type`` (``static|dynamic|state_machine``), ``status``, ``version``
* **Mandatory links:** ``belongs_to`` → ``sw_mod, comp``
* **Optional links:** ``uses`` → ``arc_int``, ``fulfils`` → ``sw_req``

``arc_int`` — Architecture Interface (Prefix: ``INT__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Explicit interface contract between components or repositories (unifies S-CORE's ``logic_arc_int`` and ``real_arc_int``).

* **Color:** ``#D5E8D4`` | **Tags:** ``architecture_element``, ``interface``
* **Mandatory options:** ``id`` (``^INT__[a-z0-9_]+(__[a-z0-9_]+)?$``), ``protocol`` (``http_json|sql|posix_mq|ramdisk|serial|tcp|i2c|gpio|spi|ffi_kmp|rust_channel``), ``status``, ``security``, ``version``
* **Optional links:** ``belongs_to`` → ``comp, feat``, ``fulfils`` → ``sys_req, sw_req``

Layer 4: Decisions and Verification
-----------------------------------

``dec_rec`` — Architecture Decision Record (Prefix: ``ADR__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

* **Color:** ``#E1D5E7`` | **Tags:** ``decision``
* **Mandatory options:** ``id`` (``^ADR__[0-9]{3}_[a-z0-9_]+$``), ``status`` (``proposed|accepted|deprecated|rejected|superseded``), ``context``, ``decision``, ``version``
* **Optional options:** ``consequences``, ``tracking``
* **Optional links:** ``affects`` → ``feat, sw_mod, comp, arc_int, sys_req, sw_req``

``code_impl`` — Code Implementation Trace (Prefix: ``IMPL__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Auto-extracted source-code implementation anchor generated from annotated source files
(``[impl->SW_REQ__...]``). Never hand-authored in RST; emitted automatically by
``scripts/sync_components.py``.

* **Color:** ``#E8F5E9`` | **Tags:** ``implementation``
* **Mandatory options:** ``id`` (``^IMPL__[a-z0-9_]+__[a-z0-9_]+$``), ``repo``, ``language``, ``file``, ``line``, ``version``
* **Optional options:** ``symbol``, ``source_code_link``
* **Mandatory links:** ``implements`` → ``sw_req``

``test_case`` — Test Case (Prefix: ``TC__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Automated or manual test case verifying requirements (auto-extracted from
``[utest->SW_REQ__...]`` / ``[itest->SW_REQ__...]`` annotations and optional JUnit XML).

* **Color:** ``#FFE6CC`` | **Tags:** ``verification``
* **Mandatory options:** ``id`` (``^TC__[a-z0-9_]+__[a-z0-9_]+$``), ``test_level`` (``unit|integration|system|manual``), ``version``
* **Optional options:** ``name``, ``file``, ``line``, ``result`` (``passed|failed|skipped|not_run``), ``result_text``, ``framework`` (``cargo_test|pytest|junit_gradle|xctest|hurl|manual``)
* **Optional links:** ``fully_verifies`` → ``sys_req, sw_req``, ``partially_verifies`` → ``sys_req, sw_req``

``ver_report`` — Release Verification Report (Prefix: ``VREP__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

* **Color:** ``#FFE6CC`` | **Tags:** ``verification_report``
* **Mandatory options:** ``id`` (``^VREP__[a-z0-9_]+__v[0-9]+_[0-9]+_[0-9]+$``), ``status``, ``release_version``, ``version``
* **Optional options:** ``tests_passed_percent``, ``line_coverage_tarpaulin_percent``, ``line_coverage_llvm_percent``, ``report_artifact``
* **Mandatory links:** ``belongs_to`` → ``sw_mod, comp``
* **Optional links:** ``evidence`` → ``test_case``

Layer 5: Optional Documentation Anchor
--------------------------------------

``doc_guide`` — User or Developer Guide (Prefix: ``DOC__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

* **Color:** ``#F5F5F5`` | **Tags:** ``documentation``
* **Mandatory options:** ``id`` (``^DOC__[a-z0-9_]+$``), ``audience`` (``user|operator|developer``), ``status``, ``version``
* **Optional links:** ``belongs_to`` → ``feat, sw_mod, comp``

Link Types
==========

.. list-table::
   :header-rows: 1
   :widths: 22 24 24 30

   * - Link Option
     - Outgoing Label
     - Incoming Label
     - Typical Usage
   * - ``derived_from``
     - derived from
     - derives
     - ``sw_req`` → ``sys_req`` (cross-repo)
   * - ``satisfied_by``
     - satisfied by
     - satisfies
     - ``sys_req`` → ``feat``, ``sw_req`` → ``comp``
   * - ``fulfils``
     - fulfils
     - fulfilled by
     - ``sys_arc`` → ``sys_req``, ``comp_arc`` / ``arc_int`` → ``sw_req``
   * - ``belongs_to``
     - belongs to
     - has
     - ``comp`` → ``feat``, views/reports/guides → ``feat`` / ``sw_mod`` / ``comp``
   * - ``consists_of``
     - consists of
     - part of
     - ``sw_mod`` → ``comp``
   * - ``includes``
     - includes
     - included by
     - ``sys_arc`` → ``sw_mod`` / ``comp`` / ``arc_int``
   * - ``implements``
     - implements
     - implemented by
     - ``comp`` → ``arc_int``, ``code_impl`` → ``sw_req``
   * - ``provides`` / ``uses``
     - provides / uses
     - provided by / used by
     - ``feat`` / ``comp`` / ``comp_arc`` → ``arc_int``
   * - ``affects``
     - affects
     - affected by
     - ``hazard`` / ``dec_rec`` → architecture / requirements
   * - ``mitigates`` / ``mitigated_by``
     - mitigates / mitigated by
     - mitigated by / mitigates
     - ``hazard`` ↔ ``sys_req`` / ``sw_req``
   * - ``fully_verifies`` / ``partially_verifies``
     - fully / partially verifies
     - fully / partially verified by
     - ``test_case`` → ``sw_req`` / ``sys_req``
   * - ``evidence``
     - evidence
     - evidence for
     - ``ver_report`` → ``test_case``

Validation Rules (Prohibited Words & Graph Checks)
==================================================

Prohibited Word Checks
----------------------

* ``title_check``: Forbids ``shall``, ``must``, ``will`` in ``title`` across all need types.
* ``content_check``: Forbids vague wording (``just``, ``about``, ``really``, ``some``, ``thing``, ``maybe``, ``etc``) in ``content`` for all items tagged ``requirement``.

Graph Checks
------------

.. list-table::
   :header-rows: 1
   :widths: 28 14 58

   * - Check ID
     - Severity
     - Rule
   * - ``aqua_check__safety_req_propagation``
     - Error
     - A ``sw_req`` with ``safety == none`` cannot be ``derived_from`` a ``sys_req`` with ``safety != none``.
   * - ``aqua_check__hazard_mitigated``
     - Warning
     - Every ``valid`` ``hazard`` must have at least one ``mitigated_by`` requirement with ``safety != none``.
   * - ``aqua_check__sys_req_allocated``
     - Warning
     - Every ``valid`` ``sys_req`` must be allocated to at least one ``valid`` ``feat`` via ``satisfied_by``.
   * - ``aqua_check__sw_req_allocated``
     - Warning
     - Every ``valid`` ``sw_req`` must be allocated to at least one ``valid`` ``comp`` via ``satisfied_by``.
   * - ``aqua_check__safety_req_verified``
     - Info
     - Every ``valid`` safety-relevant ``sw_req`` (``livestock`` or ``property``) must be linked via ``fully_verifies`` by at least one ``test_case``.

Build & Tracing Workflow
========================

See :doc:`/development/documentation_pipeline` for the Option B multi-repository
documentation pipeline, Rust trace extraction, local build commands, and CI setup.
