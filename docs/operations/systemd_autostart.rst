.. Migrated from MediaWiki page: Automatic_start_by_using_systemd

=============================
Automatic Start Using systemd
=============================

.. note::
   This page was migrated from the legacy MediaWiki documentation. In the
   distributed multi-repository Sphinx-Needs setup, component-level requirements,
   architecture, and developer documentation here belong in
   ``aquariumcontrol-debian/docs/``.

Content of the Startup Script
=============================

The shell script for starting the control application
(``/usr/local/bin/aquarium_control_startup``) has the following content:

.. code-block:: bash

   #!/bin/bash
   echo 0 > /var/local/aquarium-ctrl.pid
   touch /dev/mqueue/aquarium_control.6UXp
   chmod o+rwx /dev/mqueue/aquarium_control.6UXp
   /usr/local/bin/aquarium_control > /dev/null &

It resets any PID in the lock file left over from previous instances that were
not shut down cleanly (for example, after a power failure), creates the POSIX
message queue (in-memory under ``/dev/mqueue``) with permissions allowing the
REST API (``www-data``) to send commands, and launches ``aquarium_control`` in
the background.

Configuration of Automatic Start
================================

The ``systemd`` unit file ``/lib/systemd/system/aquarium_control.service`` is
configured as follows:

.. code-block:: ini

   [Unit]
   Description=Aquarium Control Application
   After=multi-user.target network-online.target time-sync.target
   Wants=network-online.target time-sync.target

   [Service]
   Type=forking
   ExecStart=/bin/bash /usr/local/bin/aquarium_control_startup

   [Install]
   WantedBy=multi-user.target

After creating or modifying the unit file, reload ``systemd`` and enable the
service:

.. code-block:: bash

   sudo systemctl daemon-reload
   sudo systemctl enable aquarium_control.service

To start the control application manually via ``systemd``:

.. code-block:: bash

   sudo systemctl start aquarium_control.service

.. note::
   Waiting for ``time-sync.target`` (NTP) before starting prevents invalid
   timestamps on boot, but may delay startup if internet connectivity is
   unavailable.

Startup Script Details
======================

Creating Message Queues for Operation or Testing
------------------------------------------------

When running both operation and parallel software tests on the same host, the
full set of six POSIX message queues can be created with:

.. code-block:: bash

   for queue in 4UXp 5UXp 6UXp 7UXp 8UXp 9UXp; do
       sudo touch "/dev/mqueue/aquarium_control.${queue}"
       sudo chmod o+rwx "/dev/mqueue/aquarium_control.${queue}"
   done

Only ``aquarium_control.6UXp`` is required for normal operation of the control
application; the remaining five queues are used for parallel software tests.

Initializing the Lock File with Zero
------------------------------------

The startup script initializes the PID lock file to ``0`` (when run manually
outside ``systemd`` as a non-root user, use ``tee`` so redirection runs with
root privileges):

.. code-block:: bash

   echo 0 | sudo tee /var/local/aquarium-ctrl.pid > /dev/null

The lock file must contain ``0`` on startup. A missing or empty lock file is
interpreted by ``aquarium_control`` as an error condition and aborts startup.
After an uncontrolled shutdown (such as a power failure), the previous PID may
still remain in the file, so resetting it to ``0`` before launching the daemon
is mandatory.

Starting the Application in the Background
------------------------------------------

The control application is launched in the background via:

.. code-block:: bash

   /usr/local/bin/aquarium_control > /dev/null &
