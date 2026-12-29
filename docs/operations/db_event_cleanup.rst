.. Migrated from MediaWiki page: Event-based_deletion_of_old_database_entries

============================================
Event-Based Deletion of Old Database Entries
============================================

.. note::
   Formal software requirements and component documentation for the database
   schema and retention scripts live in ``aquariumcontrol-database/docs/`` and
   are aggregated at :doc:`/_components/database/index`.

Problem Description
===================

Over time, the size of the following five log and telemetry tables grows
continuously: ``refill_log``, ``balling_log``, ``feed_log``, ``data``, and
``heating_stats``.

You can inspect current row counts in MariaDB with:

.. code-block:: sql

   SELECT COUNT(*) FROM refill_log;
   SELECT COUNT(*) FROM balling_log;
   SELECT COUNT(*) FROM feed_log;
   SELECT COUNT(*) FROM data;
   SELECT COUNT(*) FROM heating_stats;

Example output:

.. code-block:: text

   MariaDB [aquarium]> SELECT COUNT(*) FROM data;
   +----------+
   | COUNT(*) |
   +----------+
   |   213043 |
   +----------+
   1 row in set (0.166 sec)

Excessive database size impacts query performance and therefore the stability
of AquariumControl. Automated MariaDB events bound database growth by deleting
old rows on a daily schedule.

Configuration of MariaDB
========================

Activate the MariaDB event scheduler by adding the ``[mysqld]`` setting below
to your MariaDB configuration file (usually ``/etc/mysql/my.cnf`` or
``/etc/mysql/mariadb.conf.d/50-server.cnf``):

.. code-block:: ini

   [mysqld]
   event_scheduler = ON

Restart MariaDB and verify that the service is running:

.. code-block:: bash

   sudo systemctl restart mariadb
   sudo systemctl status mariadb

Confirm that the event scheduler is active inside MariaDB:

.. code-block:: text

   MariaDB [(none)]> SHOW VARIABLES LIKE 'event_scheduler';
   +-----------------+-------+
   | Variable_name   | Value |
   +-----------------+-------+
   | event_scheduler | ON    |
   +-----------------+-------+
   1 row in set (0.002 sec)

User Privileges
===============

Enabling ``event_scheduler`` globally (``SET GLOBAL event_scheduler = ON``)
requires MariaDB ``SUPER`` privileges, which the local ``root`` account already
holds when invoked with ``sudo``. Running the cleanup setup script as ``root``
avoids granting global ``SUPER`` privileges to the unprivileged ``aquarium``
application user.

If you prefer to execute the script using a dedicated database account instead
of ``root``, verify and grant its privileges first:

.. code-block:: sql

   SHOW GRANTS FOR 'aquarium'@'localhost';
   GRANT EVENT, EXECUTE ON `aquarium`.* TO 'aquarium'@'localhost';
   GRANT SUPER ON *.* TO 'aquarium'@'localhost';
   FLUSH PRIVILEGES;

Adding Cleanup Events
=====================

The ``aquariumcontrol-database`` repository provides
``aquariumcontrol_database_cleanup_setup.sh`` (also installed to
``/usr/local/bin/aquariumcontrol_database_cleanup_setup.sh`` by the Debian
packages). The script stores no plaintext credentials; run it with ``sudo`` and
press Enter at the prompts to use the defaults (database ``aquarium``, user
``root``, empty password via local socket):

.. code-block:: bash

   sudo aquariumcontrol_database_cleanup_setup.sh

The script configures daily recurring cleanup events for the following tables:

.. list-table:: Default retention periods
   :header-rows: 1
   :widths: 30 25 20 25

   * - Table name
     - Time column
     - Retention (days)
     - Event name
   * - ``balling_log``
     - ``timestamp``
     - ``60``
     - ``cleanup_old_balling_log_60d``
   * - ``data``
     - ``timestamp``
     - ``30``
     - ``cleanup_old_data_30d``
   * - ``feed_log``
     - ``timestamp``
     - ``90``
     - ``cleanup_old_feed_log_90d``
   * - ``refill_log``
     - ``timestamp``
     - ``60``
     - ``cleanup_old_refill_log_60d``
   * - ``heating_stats``
     - ``date``
     - ``1000``
     - ``cleanup_old_heating_stats_1000d``

Viewing Events in MariaDB
=========================

Display the configured events in MariaDB with ``SHOW EVENTS;``:

.. code-block:: text

   MariaDB [aquarium]> SHOW EVENTS;
   +----------+---------------------------------+--------------------+-----------+-----------+------------+----------------+----------------+---------------------+------+---------+------------+----------------------+----------------------+--------------------+
   | Db       | Name                            | Definer            | Time zone | Type      | Execute at | Interval value | Interval field | Starts              | Ends | Status  | Originator | character_set_client | collation_connection | Database Collation |
   +----------+---------------------------------+--------------------+-----------+-----------+------------+----------------+----------------+---------------------+------+---------+------------+----------------------+----------------------+--------------------+
   | aquarium | cleanup_old_balling_log_60d     | aquarium@localhost | SYSTEM    | RECURRING | NULL       | 1              | DAY            | 2025-08-02 07:57:19 | NULL | ENABLED |          1 | utf8mb4              | utf8mb4_general_ci   | utf8mb4_general_ci |
   | aquarium | cleanup_old_data_30d            | aquarium@localhost | SYSTEM    | RECURRING | NULL       | 1              | DAY            | 2025-08-02 07:57:19 | NULL | ENABLED |          1 | utf8mb4              | utf8mb4_general_ci   | utf8mb4_general_ci |
   | aquarium | cleanup_old_feed_log_90d        | aquarium@localhost | SYSTEM    | RECURRING | NULL       | 1              | DAY            | 2025-08-02 07:57:19 | NULL | ENABLED |          1 | utf8mb4              | utf8mb4_general_ci   | utf8mb4_general_ci |
   | aquarium | cleanup_old_heating_stats_1000d | aquarium@localhost | SYSTEM    | RECURRING | NULL       | 1              | DAY            | 2025-08-02 07:57:19 | NULL | ENABLED |          1 | utf8mb4              | utf8mb4_general_ci   | utf8mb4_general_ci |
   | aquarium | cleanup_old_refill_log_60d      | aquarium@localhost | SYSTEM    | RECURRING | NULL       | 1              | DAY            | 2025-08-02 07:57:19 | NULL | ENABLED |          1 | utf8mb4              | utf8mb4_general_ci   | utf8mb4_general_ci |
   +----------+---------------------------------+--------------------+-----------+-----------+------------+----------------+----------------+---------------------+------+---------+------------+----------------------+----------------------+--------------------+
   5 rows in set (0.002 sec)
