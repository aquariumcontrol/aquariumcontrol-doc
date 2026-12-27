.. Migrated from MediaWiki page: Dynamic_Webpage

===============
Dynamic Webpage
===============

.. note::

   Component architecture, per-page software requirements, auto-extracted
   JavaScript implementation traces, and manual smoke-test checklists live in
   ``aquariumcontrol-website/docs/``:

   * **Software Module & Components:** :need:`MOD__website` (:doc:`/_components/website/components`)
   * **Software Requirements:** :doc:`/_components/website/requirements/index`
   * **Auto-Extracted JS Traces:** :doc:`/_components/website/generated_traces`
   * **Manual Verification Checklist:** :doc:`/_components/website/verification`

The dynamic webpage implements the following features:

* Display of measurement data
* Display of log from refill, Balling mineral dosing and feed
* Display and interface for creating and modifying feed profiles
* Display and interface for modifying the feed schedule
* Display and interface for modifying the Balling mineral dosing amount
* Display and interface for modifying the actuator schedule
* Display and interface for setting the refill controller state

The demo of the webpage is available `here <http://vps2483992.servdiscount-customer.com/>`_

Navigation Structure
--------------------

All pages are reached from the central landing dashboard (``index.html``).
Read-only history logs share ``logs.html`` parameterized by the ``type`` query
parameter, while each configuration subsystem has a dedicated manager page.
Every sub-page links back to ``index.html`` via its ``← Dashboard`` header
link, and all configuration managers automatically redirect back to
``index.html`` when credentials are missing or the API returns HTTP ``401``.

.. graphviz::
   :caption: Navigation graph of the AquariumControl dynamic webpage.
   :align: center

   digraph website_navigation {
       rankdir=LR;
       splines=true;
       nodesep=0.35;
       ranksep=0.65;
       fontname="Helvetica";
       node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=10, margin="0.14,0.08"];
       edge [fontname="Helvetica", fontsize=9, color="#4A5568", arrowsize=0.8];

       auth [
           label="API Authorization Modal\n(HTTP Basic Auth -> localStorage)",
           shape=note,
           fillcolor="#FEF3C7",
           color="#D97706"
       ];

       dashboard [
           label="Dashboard\nindex.html",
           fillcolor="#DBEAFE",
           color="#2563EB",
           penwidth=1.8
       ];

       subgraph cluster_logs {
           label="Event Logs (logs.html)";
           style="rounded,filled";
           fillcolor="#F0FDF4";
           color="#16A34A";
           fontsize=10;

           log_refill  [label="Refill Events\nlogs.html?type=refill", fillcolor="#FFFFFF", color="#16A34A"];
           log_feed    [label="Feed Events\nlogs.html?type=feed", fillcolor="#FFFFFF", color="#16A34A"];
           log_balling [label="Balling Events\nlogs.html?type=balling", fillcolor="#FFFFFF", color="#16A34A"];
       }

       subgraph cluster_managers {
           label="Configuration Managers";
           style="rounded,filled";
           fillcolor="#F8FAFC";
           color="#475569";
           fontsize=10;

           feed_mgr    [label="Feed Manager\nfeed-manager.html", fillcolor="#FFFFFF", color="#475569"];
           balling_mgr [label="Balling Manager\nballing-manager.html", fillcolor="#FFFFFF", color="#475569"];
           vent_mgr    [label="Ventilation Manager\nventilation-manager.html", fillcolor="#FFFFFF", color="#475569"];
           heat_mgr    [label="Heating Manager\nheating-manager.html", fillcolor="#FFFFFF", color="#475569"];
           refill_mgr  [label="Refill Manager\nrefill-manager.html", fillcolor="#FFFFFF", color="#475569"];
           sched_mgr   [label="Actuator Schedule\nschedule-manager.html", fillcolor="#FFFFFF", color="#475569"];
       }

       subgraph cluster_feed_views {
           label="Feed Manager Views";
           style="rounded,dashed,filled";
           fillcolor="#EEF2FF";
           color="#4F46E5";
           fontsize=10;

           feed_edit  [label="Edit Feed Profile\n(view = 'edit')", fillcolor="#FFFFFF", color="#4F46E5"];
           feed_sched [label="Schedule Feeding Modal\n(showScheduleModal)", fillcolor="#FFFFFF", color="#4F46E5"];
       }

       auth -> dashboard [label="Login", style=dashed, color="#D97706"];

       dashboard -> log_refill  [label="Show"];
       dashboard -> log_feed    [label="Show"];
       dashboard -> log_balling [label="Show"];

       dashboard -> feed_mgr    [label="Configure"];
       dashboard -> balling_mgr [label="Configure"];
       dashboard -> vent_mgr    [label="Configure"];
       dashboard -> heat_mgr    [label="Configure"];
       dashboard -> refill_mgr  [label="Configure"];
       dashboard -> sched_mgr   [label="Configure"];

       feed_mgr -> feed_edit  [label="Edit / New Profile", dir=both, color="#4F46E5"];
       feed_mgr -> feed_sched [label="Schedule", dir=both, color="#4F46E5"];

       log_refill  -> dashboard [style=dotted, color="#94A3B8", constraint=false];
       log_feed    -> dashboard [style=dotted, color="#94A3B8", constraint=false];
       log_balling -> dashboard [style=dotted, color="#94A3B8", constraint=false];

       feed_mgr    -> dashboard [style=dotted, color="#94A3B8", constraint=false, label="← Dashboard / 401"];
       balling_mgr -> dashboard [style=dotted, color="#94A3B8", constraint=false];
       vent_mgr    -> dashboard [style=dotted, color="#94A3B8", constraint=false];
       heat_mgr    -> dashboard [style=dotted, color="#94A3B8", constraint=false];
       refill_mgr  -> dashboard [style=dotted, color="#94A3B8", constraint=false];
       sched_mgr   -> dashboard [style=dotted, color="#94A3B8", constraint=false];
   }

User Interface Walkthrough
--------------------------

Dashboard (``index.html``)
^^^^^^^^^^^^^^^^^^^^^^^^^^

The main landing page presents live water and ambient measurements, actuator
status indicators, historical time-series charts (water temperature, pH,
conductivity, and ambient conditions), and navigation cards for all logs and
configuration managers.

.. figure:: /_assets/images/website/website_dashboard.png
   :alt: AquariumControl main dashboard (index.html)
   :width: 90%
   :align: center

   Main dashboard (``index.html``) displaying live telemetry, historical charts,
   and navigation links.

Event Logs (``logs.html``)
^^^^^^^^^^^^^^^^^^^^^^^^^^

``logs.html`` renders a summary totals card and historical event table for a
selectable time window (**Last 24 Hours** or **Last 7 Days**) according to the
``type`` query parameter:

.. figure:: /_assets/images/website/website_logs_refill.png
   :alt: Refill event log (logs.html?type=refill)
   :width: 100%
   :align: center

   Refill event history (``logs.html?type=refill``).

.. figure:: /_assets/images/website/website_logs_feed.png
   :alt: Feed event log (logs.html?type=feed)
   :width: 100%
   :align: center

   Feeder actuation history (``logs.html?type=feed``).

.. figure:: /_assets/images/website/website_logs_balling.png
   :alt: Balling dosing log (logs.html?type=balling)
   :width: 100%
   :align: center

   Balling mineral dosing log and statistics (``logs.html?type=balling``).

Feed Manager (``feed-manager.html``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

The Feed Manager lists all saved multi-phase feed profiles alongside upcoming
scheduled feedings and supports immediate execution, profile editing, and
scheduling.

.. figure:: /_assets/images/website/website_feed_manager.png
   :alt: Feed Manager profiles and schedule overview (feed-manager.html)
   :width: 100%
   :align: center

   Feed Manager overview (``feed-manager.html``) showing saved feed profiles and
   the active feed schedule.

Selecting **Edit** or **New Profile** opens the interactive phase editor with a
live timeline preview chart for up to ten pause/feed phases and per-pump relay
toggles:

.. figure:: /_assets/images/website/website_feed_profile_editor.png
   :alt: Feed profile editor view (feed-manager.html)
   :width: 90%
   :align: center

   Feed profile editor (``feed-manager.html``, edit view) with phase durations,
   pump/skimmer switches, and timeline chart.

Selecting **Schedule** opens the scheduling modal to assign a timestamp and
optional daily repetition to a feed profile:

.. figure:: /_assets/images/website/website_feed_schedule_modal.png
   :alt: Schedule feeding modal dialog (feed-manager.html)
   :width: 65%
   :align: center

   Schedule Feeding dialog (``feed-manager.html``).

Balling Mineral Dosing (``balling-manager.html``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Configures dosing volumes for each active peristaltic Balling pump and allows
triggering immediate manual dosing execution for the edited pump profile.

.. figure:: /_assets/images/website/website_balling_manager.png
   :alt: Balling mineral dosing configuration (balling-manager.html)
   :width: 100%
   :align: center

   Balling Manager (``balling-manager.html``).

Heating Control (``heating-manager.html``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Displays and updates the heating switch-on/switch-off temperature setpoints and
visualizes daily heating energy consumption and average temperatures from
``heating_stats``.

.. figure:: /_assets/images/website/website_heating_manager.png
   :alt: Heating control parameters and statistics (heating-manager.html)
   :width: 90%
   :align: center

   Heating Manager (``heating-manager.html``) showing setpoint controls and
   daily heating statistics.

Ventilation Control (``ventilation-manager.html``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Displays and updates the surface ventilation switch-on/switch-off temperature
setpoints.

.. figure:: /_assets/images/website/website_ventilation_manager.png
   :alt: Ventilation control configuration (ventilation-manager.html)
   :width: 85%
   :align: center

   Ventilation Manager (``ventilation-manager.html``).

Refill Control (``refill-manager.html``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Shows the current refill controller status and allows resetting interlock error
conditions or manually enabling/disabling refill operation.

.. figure:: /_assets/images/website/website_refill_manager.png
   :alt: Refill controller status and controls (refill-manager.html)
   :width: 65%
   :align: center

   Refill Manager (``refill-manager.html``).

Actuator Schedule (``schedule-manager.html``)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Configures the daily active time windows and enable flags for Balling dosing,
refill, ventilation, and heating actuators.

.. figure:: /_assets/images/website/website_schedule_manager.png
   :alt: Actuator schedule configuration (schedule-manager.html)
   :width: 80%
   :align: center

   Actuator Schedule Manager (``schedule-manager.html``).

Installation
------------

The dynamic webpage, PHP REST API, and required frontend JavaScript libraries
(``Vue 3``, ``Moment.js``, ``Chart.js``) are installed into ``/var/www/html/``
as part of the Raspberry Pi setup:

* **From source:** See Step 7 (*Install the REST API & Dynamic Webpage*) in
  :doc:`debian_linux`.
* **Pre-built package:** Installed automatically by the Debian package (see
  :doc:`debian_package`).

For component architecture, static Website-to-API contract checks, and the
manual browser smoke-test checklist, see :doc:`/_components/website/index`.
