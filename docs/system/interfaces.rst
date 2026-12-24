=======================
Architecture Interfaces
=======================

Cross-repository and hardware/software interface contracts (``arc_int`` / ``INT__``)
defining wire formats, protocols, error handling, and safety invariants between
AquariumControl components.

.. arc_int:: Controllino USB Serial Binary Protocol
   :id: INT__controllino_serial
   :protocol: serial
   :status: valid
   :security: NO
   :belongs_to: FEAT__relay_actuation
   :fulfils: SYS_REQ__relays__control_actuators, SYS_REQ__relays__controllino_heartbeat
   :version: 1

   Fixed-size **8-byte binary framing protocol** carried over USB serial
   (``9600`` baud, 8N1, e.g. ``/dev/ttyACM0`` or ``/dev/ttyUSB0``) between
   ``aquariumcontrol-core`` (:need:`COMP__core__relays`,
   ``src/relays/actuate_controllino.rs`` and ``src/relays/controllino_message.rs``)
   and the Controllino Maxi firmware in ``aquariumcontrol-relayactuator``
   (:need:`COMP__relayactuator__firmware`, ``AquariumControllino/AquariumControllino.ino``).

   .. rubric:: Frame Layout (8 Bytes)

   Every request and response uses an 8-byte packet protected by two independent
   XOR checksums covering the header half (bytes ``0..2``) and the payload half
   (bytes ``4..6``):

   .. list-table::
      :header-rows: 1
      :widths: 10 18 72

      * - Byte
        - Field
        - Description
      * - ``[0]``
        - ``Command``
        - ASCII command code in requests (``'S'``, ``'U'``, ``'P'``, ``'G'``,
          ``'H'``, ``'D'``, ``'J'``) or error code in error responses
          (``'C'`` invalid checksum, ``'E'`` unknown command).
      * - ``[1]``
        - ``ID``
        - Target relay index (``0..=15`` on Controllino; validated
          ``0..=64`` in Rust) or digital I/O index (``0..=23``); ``0`` for
          heartbeat and error frames.
      * - ``[2]``
        - ``Reserved1``
        - Reserved byte, always ``0x00``.
      * - ``[3]``
        - ``Checksum1``
        - XOR checksum of bytes ``[0] ^ [1] ^ [2]``.
      * - ``[4]``
        - ``PayloadHi``
        - High byte of big-endian ``u16`` pulse duration (ms) for ``'P'``
          requests, or relay bitmap ``R0..R7`` in ``'G'`` status responses
          (``0x00`` otherwise).
      * - ``[5]``
        - ``PayloadLo``
        - Low byte of big-endian ``u16`` pulse duration (ms) for ``'P'``
          requests, or relay bitmap ``R8..R15`` in ``'G'`` status responses
          (``0x00`` otherwise).
      * - ``[6]``
        - ``Reserved2``
        - Reserved byte (ASCII ``'0'`` / ``0x30`` in Rust requests; ``0x00`` in
          firmware error frames).
      * - ``[7]``
        - ``Checksum2``
        - XOR checksum of bytes ``[4] ^ [5] ^ [6]``.

   .. rubric:: Command & Error Codes

   .. list-table::
      :header-rows: 1
      :widths: 12 18 70

      * - Code
        - Direction
        - Semantics
      * - ``'S'``
        - Host → Controllino
        - Set relay ``ID`` to ``HIGH`` (energize) and echo 8-byte frame.
      * - ``'U'``
        - Host → Controllino
        - Unset relay ``ID`` to ``LOW`` (de-energize) and echo 8-byte frame.
      * - ``'P'``
        - Host → Controllino
        - Pulse relay ``ID``: drive ``HIGH``, delay ``(PayloadHi << 8) | PayloadLo``
          ms, drive ``LOW``, then echo 8-byte frame.
      * - ``'G'``
        - Host → Controllino
        - Query relay states: Controllino fills ``PayloadHi`` (``R0..R7``) and
          ``PayloadLo`` (``R8..R15``), recomputes ``Checksum2``, and replies.
      * - ``'H'``
        - Host → Controllino
        - One-way keep-alive heartbeat: no relay change and no response frame;
          resets Controllino ``silenceCounter = 0``.
      * - ``'D'`` / ``'J'``
        - Host → Controllino
        - Set (``'D'``) or unset (``'J'``) Controllino digital output pin
          ``D0..D23``.
      * - ``'C'``
        - Controllino → Host
        - Request rejected due to invalid XOR checksums
          (``answerChecksumsInvalid``).
      * - ``'E'``
        - Controllino → Host
        - Unknown command code received (``answerError``).

   .. rubric:: Timing, Recovery & Safety Invariants

   * **Startup synchronization:** ``ActuateControllino`` opens the serial port,
     applies ``timeout_millis``, clears DTR (waiting
     ``SLEEP_AFTER_DTR_RESET_MILLIS = 1000 ms``), and flushes serial buffers
     (waiting ``SLEEP_AFTER_CLEAR_BUFFER_MILLIS = 2000 ms``).
   * **Checksum recovery:** Upon ``RelayError::IncorrectChecksum`` on a read
     response, ``RelayManager`` invokes ``flush_buffer()``
     (``ClearBuffer::All`` + ``controllino_processing_millis`` sleep), waits
     ``pause_between_retries_millis``, and retries up to ``actuation_retries``
     times.
   * **Communication silence watchdog:** Any valid checksummed frame resets
     ``silenceCounter = 0`` on the Controllino. Every ``pauseTimeMillis = 10 ms``
     loop tick increments ``silenceCounter``; exceeding
     ``silenceCounterMax = 18,000`` (~3 minutes) triggers ``initPins()``,
     forcing all 16 relays back to their safe default states (with 100 ms
     stagger between relays to limit inrush current).
   * **Per-relay unsafe-state guard:** Independently of the host (see
     :need:`SYS_REQ__relays__actuator_max_runtime_guard` and
     :need:`SW_REQ__relayactuator__unsafe_state_timeout`), the Controllino
     firmware caps active time on the refill pump (``R4``) and feeder (``R6``)
     at ``unsafeStateCounterMax = 6,000`` ticks (~1 minute) and restores their
     safe default state if exceeded.

   See :need:`SYS_ARC__relays__controllino_interaction` for the dynamic
   actuation and heartbeat sequence views, and
   :doc:`/hardware/arduino_relay_actuation` for electrical wiring details.
