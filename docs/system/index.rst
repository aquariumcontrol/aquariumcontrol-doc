==================
System Engineering
==================

This section holds the **Level-1 (System-Level)** Sphinx-Needs artifacts owned centrally
by ``aquariumcontrol-doc``:

* **Operational Hazards** (``hazard`` / ``HAZ__``) — livestock, property, and security risks
* **System Features** (``feat`` / ``FEAT__``) — cross-repository capabilities
* **System Requirements** (``sys_req`` / ``SYS_REQ__``) — end-to-end requirements derived into repo-local ``sw_req`` items
* **System Architecture** (``sys_arc`` / ``SYS_ARC__``) — system-wide structure, deployment, and dynamic interaction views
* **Architecture Interfaces** (``arc_int`` / ``INT__``) — cross-repository and hardware/software interface contracts
* **Architecture Decision Records** (``dec_rec`` / ``ADR__``) — key architectural decisions, context, and trade-offs
* **System Test Plan** — cross-repository verification pyramid, tool matrix, hazard verification mapping, and release quality gates

.. toctree::
   :maxdepth: 2

   hazards
   features
   requirements
   architecture
   interfaces
   decisions
   test_plan
   traceability
