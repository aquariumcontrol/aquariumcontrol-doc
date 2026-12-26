======================
SQL Database (MariaDB)
======================

.. note::
   Formal software requirements and component documentation for the database
   schema and retention scripts live in ``aquariumcontrol-database/docs/`` and
   are aggregated at :doc:`/_components/database/index`. For creating dedicated
   developer test databases, see :doc:`/development/dev_environment`.

The control application uses a MariaDB (MySQL-compatible) database for
persistent storage of configuration, states, and activity logs. The SQL
database is also a central interface between the control application and remote
clients (Dynamic Webpage, Android, and iOS via the PHP REST API).

Manual Database & User Setup
============================

The empty table schema is provided in ``aquariumcontrol-database/aquarium.sql``.
To initialize a production database manually:

#. Create the operational database and import the schema:

   .. code-block:: bash

      sudo mysql -e "CREATE DATABASE IF NOT EXISTS aquarium;"
      sudo mysql aquarium < /usr/local/src/aquariumcontrol-workspace/aquariumcontrol-database/aquarium.sql

#. Create the operational database user and grant privileges:

   .. code-block:: sql

      CREATE USER IF NOT EXISTS 'aquarium'@'localhost' IDENTIFIED BY '<strong_password>';
      -- Or update an existing user's password:
      ALTER USER 'aquarium'@'localhost' IDENTIFIED BY '<strong_password>';
      GRANT ALL PRIVILEGES ON aquarium.* TO 'aquarium'@'localhost';
      FLUSH PRIVILEGES;

#. Update ``db_name``, ``db_user``, and ``db_password`` in
   ``/etc/aquarium_control/aquarium_control.toml`` and ``/var/www/html/db.php``
   to match the credentials above.

For operating the control daemon, the table ``balling_set_vals`` must include
the dosing configuration for every Balling pump enabled in
``aquarium_control.toml``:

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

Registering the Binary Version Hash
===================================

On startup, ``aquarium_control`` compares its semantic version and SHA-256
executable hash against the lowercase ``version`` table in MariaDB (issuing a
warning or aborting startup on mismatch depending on configuration):

.. code-block:: text

   MariaDB [aquarium]> desc version;
   +-------+--------------+------+-----+---------+-------+
   | Field | Type         | Null | Key | Default | Extra |
   +-------+--------------+------+-----+---------+-------+
   | major | int(11)      | YES  |     | NULL    |       |
   | minor | int(11)      | YES  |     | NULL    |       |
   | build | int(11)      | YES  |     | NULL    |       |
   | hash  | varchar(255) | YES  |     | NULL    |       |
   +-------+--------------+------+-----+---------+-------+

Whenever a new ``aquarium_control`` binary is installed, query its version and
hash:

.. code-block:: bash

   aquarium_control --version

Example output:

.. code-block:: text

   Version information:
     Major: 0
     Minor: 16
     Build: 1
     Hash:  7066cbf85e2fa71b47d984b7da09d791a3003675a9a8f16ea16ee63d3487b14e

Insert the printed values into MariaDB:

.. code-block:: bash

   sudo mysql aquarium -e "DELETE FROM version; INSERT INTO version (major, minor, build, hash) VALUES (<major>, <minor>, <build>, '<sha256_hash>');"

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
