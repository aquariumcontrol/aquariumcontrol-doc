===============
User Management
===============

.. note::
   This page documents operator usage of ``aquarium_users``. For component
   specifications, software requirements, and source-level API documentation,
   see :need:`COMP__core__user_admin`, :need:`SW_REQ__tools__user_management_db`,
   :need:`SW_REQ__tools__user_management_cli_tui`, :doc:`/_components/core/index`,
   and :doc:`/_components/core/rustdoc`.

``aquarium_users`` is a dual-mode command-line (CLI) and interactive Terminal
User Interface (TUI) tool for managing the REST API user accounts stored in the
MariaDB ``users`` table. Every account created or updated with
``aquarium_users`` is stored using a salted bcrypt hash (``$2b$``, cost 12)
that is verified directly by the PHP REST API (:doc:`/_components/api/index`)
for the dynamic webpage, Android app, and iOS app.

Unlike :doc:`commissioning`, ``aquarium_users`` only communicates with MariaDB
and does **not** touch hardware interfaces or the daemon PID lock file — it can
be used safely while ``aquarium_control.service`` is running.

Prerequisites & Credential Rules
================================

* **MariaDB access:** ``aquarium_users`` reads the ``[sql_interface]`` section
  (``db_host``, ``db_port``, ``db_user``, ``db_password``, ``db_name``) from
  ``/etc/aquarium_control/aquarium_control.toml`` by default, or from any
  custom configuration file passed via ``--config`` / ``-c``.
* **Username rules:** Non-empty, no whitespace or control characters, and at
  most 255 bytes (matching MariaDB ``VARCHAR(255)``). Duplicate usernames are
  rejected.
* **Password rules:** Non-empty and at most 72 bytes (bcrypt's maximum input
  length without silent truncation). Passwords are never accepted as plain
  command-line arguments so they cannot leak into shell history or process
  listings (``ps``).

Interactive TUI Mode
====================

Running ``aquarium_users`` without a subcommand (or with ``tui``) launches the
interactive ``ratatui`` terminal interface:

.. code-block:: bash

   # Launch TUI with default config (/etc/aquarium_control/aquarium_control.toml)
   aquarium_users

   # Launch TUI with a custom configuration file
   aquarium_users --config /path/to/aquarium_control.toml tui

.. figure:: /_assets/images/aquarium_users_tui_main.png
   :alt: Main screen of the aquarium_users interactive TUI listing registered REST API users
   :width: 100%

   Main screen of the ``aquarium_users`` TUI showing the connected MariaDB
   instance, registered REST API users, status bar, and keyboard shortcuts.

Pressing ``a`` opens the centered **Add New User** modal dialog with masked
password and confirmation fields:

.. figure:: /_assets/images/aquarium_users_tui_add_modal.png
   :alt: Add New User modal dialog in the aquarium_users TUI with masked password input
   :width: 100%

   ``Add New User`` modal dialog with masked password and confirmation inputs.

Keyboard Controls
-----------------

.. list-table::
   :header-rows: 1
   :widths: 26 74

   * - Key
     - Action
   * - ``↑`` / ``↓`` or ``k`` / ``j``
     - Move selection up or down in the user list (wraps around).
   * - ``a``
     - Open the **Add New User** modal (username, masked password, confirmation).
   * - ``p``
     - Open the **Change Password** modal for the currently selected user.
   * - ``v``
     - Open the **Verify Credentials** modal to test a password against the
       selected user's stored bcrypt hash.
   * - ``d`` or ``Delete``
     - Open the **Confirm Deletion** modal for the currently selected user
       (``y`` to delete, ``n`` or ``Esc`` to cancel).
   * - ``r``
     - Refresh the user list from MariaDB.
   * - ``q``, ``Esc``, or ``Ctrl+C``
     - Exit cleanly and restore the terminal.

Inside input modals, use ``Tab`` / ``Shift+Tab`` (or ``↑`` / ``↓``) to switch
fields, ``Enter`` to advance or submit, and ``Esc`` to cancel without changes.

Command-Line Interface (CLI) Mode
=================================

All operations are also available as scriptable subcommands with standard exit
codes (``0`` on success / valid credentials, ``1`` on error, cancellation, or
invalid credentials).

Subcommand Reference
--------------------

.. list-table::
   :header-rows: 1
   :widths: 32 68

   * - Command
     - Description
   * - ``aquarium_users [tui]``
     - Launch the interactive TUI (default when no subcommand is given).
   * - ``aquarium_users list``
     - Print all registered usernames alphabetically (one per line).
   * - ``aquarium_users add <user> [--password-stdin]``
     - Create a new user account with a salted bcrypt password hash. Prompts
       for password + confirmation without terminal echo unless
       ``--password-stdin`` is passed.
   * - ``aquarium_users passwd <user> [--password-stdin]``
     - Replace the stored bcrypt password hash of an existing user.
   * - ``aquarium_users verify <user> [--password-stdin]``
     - Verify a plaintext password against the stored bcrypt hash (exits ``0``
       if valid, ``1`` if invalid).
   * - ``aquarium_users delete <user> [-y|--yes]``
     - Delete an existing user account. Prompts ``[y/N]`` unless ``--yes`` is
       passed.

Global option: ``-c`` / ``--config <PATH>`` overrides the default
``/etc/aquarium_control/aquarium_control.toml`` path for any subcommand.

Interactive CLI Examples
------------------------

.. code-block:: bash

   # List existing REST API users
   aquarium_users list

   # Add a new user (hidden terminal prompt with confirmation)
   aquarium_users add alice

   # Change password for an existing user
   aquarium_users passwd alice

   # Verify credentials interactively
   aquarium_users verify alice

   # Delete a user (prompts for confirmation)
   aquarium_users delete alice

Scripted / Non-Interactive Examples
-----------------------------------

Use ``--password-stdin`` and ``--yes`` in provisioning scripts or automated
deployments:

.. code-block:: bash

   # Create a user non-interactively
   printf '%s\n' "$NEW_PASSWORD" | aquarium_users add automation --password-stdin

   # Verify credentials in a shell conditional
   if printf '%s\n' "$API_PASS" | aquarium_users verify alice --password-stdin; then
       echo "Credentials OK"
   fi

   # Delete without interactive prompt
   aquarium_users delete automation --yes

   # Target a non-default TOML configuration file
   aquarium_users --config /path/to/aquarium_control.toml list
