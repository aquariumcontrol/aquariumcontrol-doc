.. Migrated from MediaWiki page: SQL_database

======================
SQL Database (MariaDB)
======================

.. note::
   Formal software requirements and component documentation for the database
   schema and retention scripts live in ``aquariumcontrol-database/docs/`` and
   are aggregated at :doc:`/_components/database/index`.

The control application uses a MariaDB (MySQL-compatible) database for
persistent storage of configuration, states, and activity logs. The SQL
database is also a central interface between the control application and remote
clients (Dynamic Webpage, Android, and iOS via the PHP REST API).

Cloning the Database Repository
===============================

The empty SQL schema dump and setup scripts are maintained on GitHub in
``aquariumcontrol-database`` (see :doc:`repositories` for cloning the full
workspace):

.. code-block:: bash

   git clone https://github.com/aquariumcontrol/aquariumcontrol-database.git

The shipped database dump (``aquarium.sql``) contains the empty table schema.
Test databases are emptied and populated programmatically before each test case
so multiple integration tests can execute in parallel.

Manual Database & User Setup
============================

1. Create the operational and/or test databases using ``create_databases.sql``.
   Consider using separate database accounts for production operation and test
   execution; the credentials configured in the ``.toml`` configuration files
   must match the MariaDB user(s).
2. Create the database user and set its password:

   .. code-block:: sql

      CREATE USER 'aquarium'@'localhost' IDENTIFIED BY '<password>';
      -- Or update an existing user's password:
      ALTER USER 'aquarium'@'localhost' IDENTIFIED BY '<password>';

3. Import the database dump(s) using ``import_databases.sh`` (or
   ``mysql aquarium < aquarium.sql`` for a single production database).
4. Grant access privileges using ``grant_access_rights.sql``.

For operating the control daemon, the table ``balling_set_vals`` must include
the dosing configuration for every Balling pump enabled in the ``.toml``
configuration file:

.. code-block:: text

   +---------------+-------------+------+-----+---------+-------+
   | Field         | Type        | Null | Key | Default | Extra |
   +---------------+-------------+------+-----+---------+-------+
   | pump_id       | int(11)     | NO   |     | NULL    |       |
   | dosing_speed  | float       | NO   |     | NULL    |       |
   | dosing_volume | float       | NO   |     | NULL    |       |
   | label         | varchar(10) | NO   |     | NULL    |       |
   +---------------+-------------+------+-----+---------+-------+

Example manual insert:

.. code-block:: sql

   INSERT INTO balling_set_vals (pump_id, dosing_speed, dosing_volume, label)
   VALUES (1, 1.0, 0.5, 'KH');

For stable long-term operation, database size must be bounded by deleting old
entries automatically via MariaDB event scheduling (see
:doc:`db_event_cleanup`).

Script-Based Setup of the Database
==================================

``aquariumcontrol-database`` provides the interactive script
``aquariumcontrol_database_setup.sh`` to guide the operator through populating
initial configuration data.

Credentials for Script-Based Setup
----------------------------------

Optionally, the user can provide MariaDB credentials (by default, running with
root privileges allows modifying all MariaDB databases). The script validates
the supplied credentials before making changes.

User Data (``users``)
---------------------

Optionally, the user can set up REST API credentials in the ``users`` table:

* The script offers to erase all existing user entries first.
* It repeatedly prompts whether to add another user entry.
* Each username stored in the ``name`` column must contain only lowercase
  letters ``a-z`` and digits ``0-9`` (no spaces or special characters).
* If the username already exists, the script asks whether to overwrite it.
* Passwords are hashed using ``bcrypt`` and stored in the ``password`` column.

Balling Dosing Configuration (``balling_set_vals``)
---------------------------------------------------

Optionally, the user can configure Balling mineral dosing in
``balling_set_vals``:

* The script offers to erase existing Balling dosing entries first.
* Pumps are identified by ``pump_id`` from ``1`` to ``4`` (any unused pump can
  be left empty).
* If an entry for a pump already exists, the script asks whether to overwrite
  it.

Heating Set Values (``heating_set_vals``)
-----------------------------------------

Optionally, the user can configure heating control in ``heating_set_vals``:

* If existing data is present, the script asks whether to erase it.
* It prompts for ``heating_switch_off_temp`` and ``heating_switch_on_temp``.
* It validates that ``heating_switch_off_temp`` is strictly higher than
  ``heating_switch_on_temp`` and re-prompts on invalid input.

Ventilation Set Values (``ventilation_set_vals``)
-------------------------------------------------

Optionally, the user can configure surface ventilation in
``ventilation_set_vals``:

* If existing data is present, the script asks whether to erase it.
* It prompts for ``ventilation_switch_off_temp`` and
  ``ventilation_switch_on_temp``.
* It validates that ``ventilation_switch_off_temp`` is strictly lower than
  ``ventilation_switch_on_temp`` and re-prompts on invalid input.

Actuator Schedule (``schedule``)
--------------------------------

Optionally, the user can initialize a default actuator schedule in the
``schedule`` table (erasing existing rows if requested):

.. list-table:: Default actuator schedule
   :header-rows: 1
   :widths: 30 25 25 20

   * - ``schedule_type``
     - ``start_time``
     - ``stop_time``
     - ``is_active``
   * - ``balling``
     - ``00:00``
     - ``23:59``
     - ``0``
   * - ``refill``
     - ``00:00``
     - ``23:59``
     - ``0``
   * - ``ventilation``
     - ``00:00``
     - ``23:59``
     - ``0``
   * - ``heating``
     - ``00:00``
     - ``23:59``
     - ``0``

Configuration of Connection Timeout
===================================

Edit ``/etc/mysql/mariadb.conf.d/50-server.cnf`` and add ``wait_timeout = 100000``
at the bottom of the ``[mysqld]`` block (matching ``db_min_wait_timeout`` in
``aquarium_control.toml``):

.. code-block:: ini

   [mysqld]
   wait_timeout = 100000

Restart MariaDB afterward:

.. code-block:: bash

   sudo systemctl restart mariadb

This prevents idle connection timeouts; ``aquarium_control`` verifies the
configured timeout on startup. Confirm the active value in MariaDB with:

.. code-block:: sql

   SHOW VARIABLES LIKE '%timeout%';
