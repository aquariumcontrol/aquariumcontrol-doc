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
     - Reduce ~45 S-CORE types to **13 focused types**.
   * - **Safety & Certification**
     - ISO 26262 (QM / ASIL-B), ISO/SAE 21434 cybersecurity, ASPICE 4.0, ISO/PAS 8926 tool qualification.
     - No regulatory certification; practical **livestock & household property safety** (preventing tank flood, heater runaway, dosing overdose, relay hang) + basic API auth.
     - Drop certification/process types (``std_*``, ``wf__``, ``gd_*``, ``wp__``, ``rl__``, ``tsf``, ``doc_tool``, formal FMEA/DFA/STRIDE). Replace ``QM/ASIL_B`` with ``none | livestock | property`` and a lightweight ``hazard`` type.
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
* **2 levels (``sys_req`` → ``sw_req``)** are the optimal fit:

  1. **Level 1 — System Requirements (``sys_req``, prefix ``SYS_REQ__``):**
     Owned centrally in ``aquariumcontrol-doc``. Expresses end-to-end user, operational, and
     livestock/property safety behavior across hardware, backend, database, and UI clients.
  2. **Level 2 — Software Requirements (``sw_req``, prefix ``SW_REQ__``):**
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
     - ``comp``, ``sw_req``, ``comp_arc``, ``arc_int`` (mqueue, RAM-disk, TCP sim), auto-extracted ``code_impl`` & ``test_case``, ``ver_report``
     - Pure Rust repo (no local Sphinx). Plain RST in ``docs/`` + Rust trace tags in ``src/`` and ``tests/``.
   * - ``aquariumcontrol-database``
     - SQL / Shell
     - ``comp``, ``sw_req``, ``arc_int`` (MariaDB schema)
     - Consumes hub ``needs.json``; exports own ``needs.json``.
   * - ``aquariumcontrol-api``
     - PHP / Docker / Postman
     - ``comp``, ``sw_req``, ``arc_int`` (HTTP/JSON REST API), ``test_case`` (Newman JUnit XML)
     - Consumes hub & DB ``needs.json``; exports own ``needs.json``.
   * - ``aquariumcontrol-website``
     - Static HTML/JS
     - ``comp``, ``sw_req``
     - Consumes hub & API ``needs.json``.
   * - ``aquariumcontrol-android``
     - Gradle / KMP
     - ``comp`` (Android + Shared KMP), ``sw_req``, ``comp_arc``, ``arc_int`` (KMP bridge), ``test_case`` (Gradle JUnit XML)
     - Consumes hub & API ``needs.json``; exports own ``needs.json``.
   * - ``aquariumcontrol-ios``
     - Xcode / Swift
     - ``comp``, ``sw_req``, ``test_case`` (XCTest)
     - Consumes hub & KMP ``needs.json``.
   * - ``aquariumcontrol-relayactuator``
     - Arduino CLI/IDE
     - ``comp``, ``sw_req``, ``arc_int`` (Controllino serial protocol)
     - Consumes hub ``needs.json``.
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
     - Monotonic integer revision (replaces OpenFastTrace ``~N`` suffix).
   * - ``repo``
     - Optional
     - ``^aquariumcontrol-(core|database|api|website|ios|android|relayactuator|debian|doc)$``
     - Owning repository (replaces S-CORE's ``bazel_*`` options).
   * - ``source_code_link``
     - Optional
     - GitHub URL or repo-relative ``path:line``
     - Traceability link to implementing code.
   * - ``testlink``
     - Optional
     - GitHub URL or repo-relative ``path:line``
     - Traceability link to verifying test file or report.
   * - ``legacy_id``
     - Optional
     - ``^(sysreq|swreq)~[a-z0-9_]+~[0-9]+$``
     - Legacy OpenFastTrace identifier used during migration and automatic Rust tag resolution.

Need Types Reference
====================

Layer 1: Operational Risk / Hazard Analysis
-------------------------------------------

``hazard`` — Operational Hazard (Prefix: ``HAZ__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Lightweight risk item replacing S-CORE's automotive FMEA, DFA, and STRIDE analysis types.

* **Color:** ``#F8CECC`` | **Tags:** ``risk_analysis``
* **Mandatory options:** ``id`` (``^HAZ__[a-z0-9_]+$``), ``status`` (``draft|valid|invalid``), ``severity`` (``livestock|property|security``), ``effect``, ``content``, ``version``
* **Optional options:** ``root_cause``, ``mitigation_issue`` (GitHub issue URL)
* **Mandatory links:** ``affects`` → ``feat, comp``
* **Optional links:** ``mitigated_by`` → ``sys_req, sw_req``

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
* **Optional links:** ``includes`` → ``comp, arc_int``, ``fulfils`` → ``sys_req``

Layer 3: Component / Repository Level
-------------------------------------

``sw_req`` — Software Requirement (Prefix: ``SW_REQ__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Level-2 testable requirement owned by a specific repository (replaces OpenFastTrace ``swreq~*``).

* **Color:** ``#D5E8D4`` | **Tags:** ``requirement``, ``component_level``
* **Mandatory options:** ``id`` (``^SW_REQ__[a-z0-9_]+__[a-z0-9_]+$``), ``reqtype``, ``safety`` (``none|livestock|property``), ``security`` (``YES|NO``), ``status``, ``content``, ``version``
* **Optional options:** ``rationale``, ``verification_method`` (``unit_test|integration_test|system_test|inspection|demonstration``), ``valid_from``, ``valid_until``
* **Mandatory links:** ``satisfied_by`` → ``comp``
* **Optional links:** ``derived_from`` → ``sys_req``, ``mitigates`` → ``hazard``

``comp`` — Component (Prefix: ``COMP__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Software or firmware component inside a repository (e.g. ``COMP__CORE_REFILL``, ``COMP__REST_API``, ``COMP__KMP_SHARED``).

* **Color:** ``#D5E8D4`` | **Tags:** ``architecture_element``, ``component_level``
* **Mandatory options:** ``id`` (``^COMP__[a-z0-9_]+(__[a-z0-9_]+)?$``), ``repo``, ``language`` (``rust|kotlin|swift|php|javascript|sql|cpp_arduino|bash``), ``status``, ``safety``, ``security``, ``version``
* **Mandatory links:** ``belongs_to`` → ``feat``
* **Optional links:** ``implements`` → ``arc_int``, ``uses`` → ``arc_int``, ``consists_of`` → ``comp``

``comp_arc`` — Component Architecture View (Prefix: ``COMP_ARC__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Component-level static, dynamic, or state-machine view (merges S-CORE's ``comp_arc_sta`` and ``comp_arc_dyn``).

* **Color:** ``#D5E8D4`` | **Tags:** ``architecture_view``, ``component_level``
* **Mandatory options:** ``id`` (``^COMP_ARC__[a-z0-9_]+__[a-z0-9_]+$``), ``view_type`` (``static|dynamic|state_machine``), ``status``, ``version``
* **Mandatory links:** ``belongs_to`` → ``comp``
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
* **Optional links:** ``affects`` → ``feat, comp, arc_int, sys_req, sw_req``

``code_impl`` — Code Implementation Trace (Prefix: ``IMPL__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Auto-extracted source-code implementation anchor replacing OpenFastTrace ``[impl->swreq~...]``
tags. Never hand-authored in RST; generated automatically by ``scripts/sync_components.py``.

* **Color:** ``#E8F5E9`` | **Tags:** ``implementation``
* **Mandatory options:** ``id`` (``^IMPL__[a-z0-9_]+__[a-z0-9_]+$``), ``repo``, ``language``, ``file``, ``line``, ``version``
* **Optional options:** ``symbol``, ``source_code_link``
* **Mandatory links:** ``implements`` → ``sw_req``

``test_case`` — Test Case (Prefix: ``TC__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Replaces OpenFastTrace ``utest`` / ``itest`` items and mirrors S-CORE's ``testcase`` type.

* **Color:** ``#FFE6CC`` | **Tags:** ``verification``
* **Mandatory options:** ``id`` (``^TC__[a-z0-9_]+__[a-z0-9_]+$``), ``test_level`` (``unit|integration|system|manual``), ``version``
* **Optional options:** ``name``, ``file``, ``line``, ``result`` (``passed|failed|skipped|not_run``), ``result_text``, ``framework`` (``cargo_test|pytest|junit_gradle|xctest|postman|manual``)
* **Optional links:** ``fully_verifies`` → ``sys_req, sw_req``, ``partially_verifies`` → ``sys_req, sw_req``

``ver_report`` — Release Verification Report (Prefix: ``VREP__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

* **Color:** ``#FFE6CC`` | **Tags:** ``verification_report``
* **Mandatory options:** ``id`` (``^VREP__[a-z0-9_]+__v[0-9]+_[0-9]+_[0-9]+$``), ``status``, ``release_version``, ``version``
* **Optional options:** ``tests_passed_percent``, ``line_coverage_tarpaulin_percent``, ``line_coverage_llvm_percent``, ``report_artifact``
* **Mandatory links:** ``belongs_to`` → ``comp``
* **Optional links:** ``evidence`` → ``test_case``

Layer 5: Optional Documentation Anchor
--------------------------------------

``doc_guide`` — User or Developer Guide (Prefix: ``DOC__``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

* **Color:** ``#F5F5F5`` | **Tags:** ``documentation``
* **Mandatory options:** ``id`` (``^DOC__[a-z0-9_]+$``), ``audience`` (``user|operator|developer``), ``status``, ``version``
* **Optional links:** ``belongs_to`` → ``feat, comp``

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
     - ``comp`` → ``feat``, views/reports/guides → ``feat`` / ``comp``
   * - ``consists_of``
     - consists of
     - part of
     - ``comp`` → sub-``comp``
   * - ``includes``
     - includes
     - included by
     - ``sys_arc`` → ``comp`` / ``arc_int``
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

Multi-Repository & Test Tracing Workflow (Option B — Central Sphinx Build)
==========================================================================

AquariumControl uses **Option B: Central Sphinx Build over Distributed Component Docs**
rather than Bazel or per-repository Sphinx installations:

Why Option B?
-------------

* **Single-pass bidirectional links:** ``sys_req`` ↔ ``sw_req`` ↔ ``code_impl`` / ``test_case``
  links resolve natively inside one Sphinx environment without circular ``needs.json``
  two-pass build orchestration.
* **Component repositories stay pure:** ``aquariumcontrol-core`` (Rust/Cargo),
  ``aquariumcontrol-android`` (Kotlin/Gradle), ``aquariumcontrol-ios`` (Swift/Xcode),
  ``aquariumcontrol-api`` (PHP), and ``aquariumcontrol-relayactuator`` (Arduino) do **not**
  need Python or Sphinx installed locally. They author plain Sphinx-Needs RST files under
  their own ``docs/`` directory alongside code so changes stay atomic in one commit.
* **One documentation toolchain:** Only ``aquariumcontrol-doc`` maintains a Python virtual
  environment, Sphinx-Needs configuration, and CI build workflow.

How the Pipeline Works
----------------------

1. **Author requirements alongside code:**

   * System-level items (``hazard``, ``feat``, ``sys_req``, ``sys_arc``) live in
     ``aquariumcontrol-doc/docs/system/``.
   * Component-level items (``comp``, ``sw_req``) live in each component repository's
     ``docs/`` directory — for example ``aquariumcontrol-core/docs/components.rst`` and
     ``aquariumcontrol-core/docs/requirements/*.rst``.
   * Each ``sw_req`` declares its expected trace coverage via Sphinx-Needs tags
     (``needs_impl``, ``needs_utest``, ``needs_itest``) and optionally records its
     ``:legacy_id: swreq~...~N`` for backwards-compatible Rust tag resolution.

2. **Sync & Rust trace extraction (``scripts/sync_components.py``):**

   * Copies each component repository's ``docs/`` into the gitignored staging directory
     ``aquariumcontrol-doc/docs/_components/<component>/`` (locating the sibling checkout
     automatically in ``aquariumcontrol-workspace``, or via ``AQUARIUMCONTROL_CORE_DIR`` /
     ``--core-dir`` in CI).
   * Scans ``aquariumcontrol-core/src/**/*.rs`` and ``tests/**/*.rs`` for trace comments:

     * Native Sphinx-Needs syntax: ``/// [impl->SW_REQ__watchmen__pet_watchdog]``,
       ``/// [utest->SW_REQ__...]``, ``/// [itest->SW_REQ__...]``
     * Legacy OpenFastTrace syntax: ``/// [impl->swreq~watchmen_pet_watchdog~1]``,
       ``/// [utest->swreq~...]``, ``/// [itest->swreq~...]`` (resolved automatically via
       each ``sw_req``'s ``:legacy_id:``)

   * Resolves each tag to its Rust function/macro symbol, file path, line number, and
     clickable GitHub URL, grouping multiple tags on the same function into a single
     ``code_impl`` (``IMPL__core__*``) or ``test_case`` (``TC__core_utest__*`` /
     ``TC__core_itest__*``) need.
   * Optionally ingests a JUnit XML report (``--junit-xml <path>``, e.g. from
     ``cargo nextest``) so each ``test_case`` records its live ``passed`` / ``failed`` /
     ``skipped`` result.
   * Writes ``docs/_components/core/generated_traces.rst``.

3. **Central Sphinx build & validation (``make html``):**

   * Renders ``metamodel/metamodel.dot`` to SVG/PNG.
   * Runs ``scripts/sync_components.py``.
   * Runs ``sphinx-build -W -E -b html docs docs/_build/html``, computing live coverage
     percentages, gap tables, and traceability graphs on :doc:`/system/traceability` and
     exporting ``docs/_build/html/needs.json``.
   * Runs ``scripts/validate_metamodel.py`` against ``needs.json`` to enforce ID regexes,
     prohibited-word rules, link integrity, and all ``graph_checks`` defined in
     ``metamodel/metamodel.yaml``.

4. **Onboarding additional repositories:**

   * Any sibling repository (``api``, ``database``, ``website``, ``android``, ``ios``,
     ``relayactuator``, ``debian``) plugs into the same pipeline by adding a ``docs/``
     folder with ``components.rst`` and ``requirements/*.rst``, registering a sync entry
     in ``scripts/sync_components.py``, and adding a checkout step in
     ``.github/workflows/docs.yml``.
