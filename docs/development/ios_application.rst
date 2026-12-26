.. Migrated from MediaWiki page: App_for_Apple_mobile_devices

======================
iOS Mobile Application
======================

.. note::
   Formal software requirements, component architecture, and auto-extracted
   Swift/XCTest traceability for ``aquariumcontrol-ios`` are maintained in
   ``aquariumcontrol-ios/docs/`` and aggregated at :doc:`/_components/ios/index`.

Architecture
------------

``aquariumcontrol-ios`` is a native SwiftUI iOS client built with Xcode and
Swift Observation (``@Observable``). All networking, Basic Auth credential
handling, local controller profile persistence, and domain sanity checks are
delegated to the Kotlin Multiplatform ``SharedAquariumControl.framework``
(built from the sibling ``../aquariumcontrol-android`` repository) across
:need:`INT__kmp_shared_bridge`. No direct ``URLSession`` REST calls exist in
Swift.

* **App Shell & Caching:** ``AquariumControlApp`` and ``MainView`` host a
  ``NavigationSplitView`` with sidebar summary telemetry and ``TopicMenuView``,
  caching ``@Observable`` feature providers in ``@State`` to avoid
  re-instantiation during SwiftUI updates.
* **KMP Bridge** (``Library/``): ``DependencyInjection.shared`` initializes the
  KMP ``IosComponent`` graph via ``IosComponentFactoryKt.createIosComponent()``,
  ``FlowCollector<T>`` bridges Kotlin ``StateFlow`` emissions to ``@MainActor``,
  and ``PagedHistoryGetData<Event>`` queries date-paged Balling, feed, and
  refill logs through the KMP ``HistoryRepository`` interfaces.
* **Protocol-Driven Views:** Each feature folder (``ServerProfile``,
  ``Summary``, ``TimeDataSeries``, ``Balling``, ``Feed``, ``Heating``,
  ``Ventilation``, ``Refill``, ``Schedule``) defines a ``*DataProvider``
  protocol so production KMP providers can be swapped with ``*MockData`` for
  offline previews and snapshot tests.

See :need:`COMP_ARC__ios__swiftui_kmp_bridge_architecture` and
:doc:`/development/shared_kmp_module` for the full layered architecture.

Testing
-------

UI rendering and layout regressions are verified with **13 XCTest snapshot
suites (41 test methods)** under ``AquariumControlTests/``, built on
``PreviewSnapshots`` and ``SnapshotTesting``. Each test asserts both light and
dark appearances against reference PNGs tracked in Git LFS.

Run the full iOS test suite from the command line (Xcode automatically builds
and embeds ``SharedAquariumControl.framework`` via the
``:shared:embedAndSignAppleFrameworkForXcode`` build phase):

.. code-block:: bash

   cd aquariumcontrol-ios
   xcodebuild test \
     -project AquariumControl.xcodeproj \
     -scheme "AquariumControl" \
     -destination "platform=iOS Simulator,name=iPhone 16"

See :doc:`/_components/ios/verification` for the complete list of
auto-extracted ``XCTest`` suites and their traced software requirements.

Release procedure
-----------------

Release preparation for the iOS app is automated via
``scripts/prepare_release.sh`` in the ``aquariumcontrol-ios`` repository. For
full script options and technical details, see the repository documentation:

* `RELEASE.md <https://github.com/aquariumcontrol/aquariumcontrol-ios/blob/main/RELEASE.md>`_
* `scripts/prepare_release.sh <https://github.com/aquariumcontrol/aquariumcontrol-ios/blob/main/scripts/prepare_release.sh>`_

Manual steps such as editing build configurations, changing the build target,
or removing the ``PreviewSnapshots`` dependency are no longer required.

Prerequisites
^^^^^^^^^^^^^

#. Ensure your working tree in ``aquariumcontrol-ios`` is clean and checked out
   on ``main``: ``git checkout main && git pull``.
#. Ensure the sibling repository ``../aquariumcontrol-android`` is on the
   desired commit for the shared KMP module
   (``SharedAquariumControl.framework``).
#. Ensure Xcode is logged into your Apple Developer account for automatic
   signing:

.. figure:: /_assets/images/XCode_Login_for_signing.png
   :alt: Login for signing

   Login for signing

Prepare and build the release archive
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

From the ``aquariumcontrol-ios`` directory, run the release preparation script
with the target marketing version (for example, ``2.3``):

.. code-block:: bash

   ./scripts/prepare_release.sh --version 2.3

To preview all planned steps without making any changes, run with ``--dry-run``
first:

.. code-block:: bash

   ./scripts/prepare_release.sh --version 2.3 --dry-run

The script automatically performs the following steps:

#. Verifies git status on ``main`` and logs the sibling
   ``aquariumcontrol-android`` KMP commit.
#. Updates ``MARKETING_VERSION`` and ``CURRENT_PROJECT_VERSION`` for the
   ``AquariumControl`` target (build defaults to ``1`` on a new version, or
   increments when re-uploading the same version) and commits the version bump
   on ``main``.
#. Creates and checks out the release branch (e.g. ``release/20261205_01``,
   auto-incrementing the suffix if needed).
#. Builds the KMP shared framework and archives the app in ``Release``
   configuration for ``generic/platform=iOS`` (without debugger) into
   ``~/Library/Developer/Xcode/Archives/YYYY-MM-DD/``.
#. Verifies the archived bundle version, architecture (``arm64``), and linked
   frameworks, then opens the archive directly in **Xcode Organizer**.

See `RELEASE.md <https://github.com/aquariumcontrol/aquariumcontrol-ios/blob/main/RELEASE.md>`_
for additional flags (``--build``, ``--branch``, ``--skip-archive``,
``--no-open``).

Validate and distribute in Xcode Organizer
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Once the script finishes, Xcode Organizer opens automatically with the newly
created archive selected.

Archive opened in Organizer
"""""""""""""""""""""""""""

.. figure:: /_assets/images/XCode_After_Build.png
   :alt: Archive opened in Xcode Organizer

   Archive opened in Xcode Organizer

Validate build
""""""""""""""

Click **Validate App** to verify signing and App Store requirements before
uploading.

.. figure:: /_assets/images/XCode_Validate_Build.png
   :alt: Validated build

   Validated build

Distribute App
""""""""""""""

Click **Distribute App** → **App Store Connect** → **Upload**.

.. figure:: /_assets/images/XCode_Distribute_App.png
   :alt: Distribute App

   Distribute App

Uploading App
"""""""""""""

.. figure:: /_assets/images/XCode_Uploading_App.png
   :alt: Uploading App

   Uploading App

Uploaded App
""""""""""""

.. figure:: /_assets/images/XCode_Uploaded_App.png
   :alt: Uploaded App

   Uploaded App

Push release commits
^^^^^^^^^^^^^^^^^^^^

After verifying the upload, push ``main`` and the release branch to GitHub:

.. code-block:: bash

   git push origin main
   git push -u origin release/YYYYMMDD_NN
