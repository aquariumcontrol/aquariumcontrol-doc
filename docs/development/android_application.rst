==========================
Android Mobile Application
==========================

.. note::
   Component architecture, per-module software requirements, auto-extracted
   Kotlin & JUnit traces, and verification details live in
   ``aquariumcontrol-android/docs/``:

   * **Module & Components:** :need:`MOD__android` (:doc:`/_components/android/components`)
   * **Architecture View:** :need:`COMP_ARC__android__kmp_and_module_architecture` (:doc:`/_components/android/architecture`)
   * **Software Requirements:** :doc:`/_components/android/requirements/index`
   * **Auto-Extracted Kotlin & JUnit Traces:** :doc:`/_components/android/generated_traces`
   * **Shared KMP Developer Guide:** :doc:`/development/shared_kmp_module`

The app is available in the `Google Play Store <https://play.google.com/store/apps/details?id=com.laimburggasse.aquariumcontroller>`_.

Architecture
============

The app is written completely in Kotlin:

* **UI:** Jetpack Compose
* **Shared Data & Domain Layer:** Kotlin Multiplatform (:doc:`Shared KMP module </development/shared_kmp_module>`)
* **Dependency Injection:** `kotlin-inject <https://github.com/evant/kotlin-inject>`_
* **Networking:** `Ktor <https://ktor.io>`_ for REST API communication (:need:`INT__rest_api`)
* **Persistence:** Room (KMP) for local profiles and cached history logs, DataStore for lightweight preferences
* **Pattern:** Clean Architecture with MVVM presentation

Module Structure
----------------

Besides the main ``:app`` module, the Gradle build (``settings.gradle.kts``) consists
of the following library modules:

* ``:shared`` — Cross-platform KMP Data & Domain layer shared with iOS
* ``:common`` — Android-specific shared Compose UI components, theme, routing constants, and test helpers
* ``:balling``
* ``:controller``
* ``:feed``
* ``:heating``
* ``:info``
* ``:refill``
* ``:schedule``
* ``:summary``
* ``:timedata``
* ``:ventilation``

The main ``:app`` module contains ``AndroidManifest.xml``, the custom ``Application``
class initializing the ``kotlin-inject`` graph, and the single ``MainActivity``
hosting the Compose ``NavHost`` in ``onCreate``. None of the library modules depend
on ``:app``.

Shared KMP vs. Android ``:common``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

* **Shared KMP Module** (``:shared`` — Data & Domain): Holds ``DataFetchResult`` (``Success``,
  ``Error``, ``Loading``, ``Empty``), ``WebApiParams``, ``WebApiUrls``,
  ``HistoryRemoteMediator``, Ktor ``*ApiService`` / ``Ktor*ApiService`` clients,
  Room database and DAOs, ``SessionManager`` / ``ControllerProfile``,
  ``SetValsSanityCheckResult`` (heating/ventilation sanity checks),
  ``GlobalConstants``, and shared ``kotlin-inject`` DI modules.
* **Android Common Module** (``:common`` — Presentation): Holds ``MainScaffold``, the main
  drop-down navigation menu (``MainDropDownMenu*``), ``GenericHistoryScreen`` and
  ``HistoryViewModel``, Material theme composables, shared input/display
  composables (``HyperlinkTextComposable``, ``NumericDoubleOutlinedTextFieldComposable``,
  ``NumericIntOutlinedTextFieldComposable``, ``ScreenHeadlineComposable``,
  ``RoundRefreshButtonComposable``), ``ViewNavigationRoutes``, and
  ``ScreenshotTestHelper``.

Layer Structure
---------------

Clean Architecture layers are split across ``:shared`` (data & domain) and each
Android feature module (presentation & navigation):

.. code-block:: text

   shared/src/commonMain/kotlin/com/laimburggasse/aquariumcontrol/<feature>/
   ├── data/
   │   ├── di/                       // kotlin-inject data bindings
   │   ├── local/                    // Room DAOs & entities (where cached)
   │   ├── remote/
   │   │   ├── dto/                  // Serializable DTOs (<Name>Dto / <Name>Import.kt)
   │   │   ├── <Name>ApiService.kt   // Ktor API service interface
   │   │   ├── Ktor<Name>ApiService.kt // Concrete Ktor HTTP client implementation
   │   │   └── <Name>Reader.kt       // GET request helper / wrapper
   │   └── repository/
   │       └── <Name>RepositoryImpl.kt // Concrete repository implementation
   └── domain/
       ├── model/                    // Domain models (<Name>.kt)
       └── repository/               // Repository interfaces used by ViewModels

   <feature>/src/main/kotlin/com/laimburggasse/aquariumcontrol/<feature>/
   └── presentation/
       ├── entry/                    // Entry screen of the feature
       ├── <components>/             // Reusable composables within the feature
       ├── <screen>/
       │   ├── <Name>Screen.kt       // Full-screen composable
       │   ├── <Name>Composable.kt   // Sub-element composables
       │   ├── <Name>UiEvent.kt      // Sealed interface: Composable -> ViewModel intents
       │   ├── <Name>UiState.kt      // Immutable state rendered by the composable
       │   └── <Name>ViewModel.kt    // ViewModel exposing StateFlow<UiState>
       └── navigation/
           ├── <Feature>NavigationEvent.kt // Sealed class of module navigation intents
           └── <Feature>Navigator.kt       // NavHostController extension functions

Screen Navigation
-----------------

Screen navigation is controlled by a ``NavHostController`` created in
``MainActivity`` via ``rememberNavController``.

Modular & Event-Driven Navigation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Each feature module defines its own ``NavHostController`` extension functions in
``<feature>/presentation/navigation/<Feature>Navigator.kt``, accepting a
module-specific sealed class ``<Feature>NavigationEvent``.

* Navigation functions are invoked inside the ``NavHost`` lambdas in
  ``MainActivity`` and passed down to composables as plain callbacks so
  composables stay decoupled from ``NavHostController``.
* Routes and embedded navigation arguments are centralized in
  ``ViewNavigationRoutes`` inside ``:common``.

Example Workflow for Adding API Communication
=============================================

Implementation
--------------

Using ``RefillState`` as a concrete example:

1. **Shared KMP layer** (``:shared``):

   * Create the domain model ``RefillState`` (``enum``) and response wrapper
     ``RefillStateResponse``.
   * Add JSON property keys in ``WebApiParams`` and endpoint paths in ``WebApiUrls``.
   * Define ``RefillStateApiService`` and implement the Ktor request in
     ``KtorRefillStateApiService`` (plus ``RefillStateReader`` if used).
   * Update ``RefillRepository`` and ``RefillRepositoryImpl`` to expose a
     ``Flow`` / ``StateFlow`` of ``DataFetchResult<RefillState>`` and a refresh
     trigger.
   * Bind any new services or repositories in ``RefillDataModule`` (``kotlin-inject``).

2. **Android Presentation layer** (``:refill`` & ``:app``):

   * Add ``RefillStateUiState``, extend ``RefillUiEvent`` with a refresh event,
     and map the repository flow in ``RefillViewModel``.
   * Add ``RefillStateComposable`` and integrate it into ``RefillScreen``
     (handling ``Success``, error text, ``CircularProgressIndicator`` for loading,
     and ``PullToRefreshBox``).
   * Wire ``RefillUiState`` into ``MainActivity``, previews, and screen tests.

Testing
-------

* Add/update unit tests for the repository (mocking the ``*ApiService`` interface)
  and ViewModel (using MockK and Turbine).
* Add/update Compose preview screenshot tests and instrumented tests for the new
  composable.

Build
=====

Sync Gradle and build in Android Studio, or run via CLI:

.. code-block:: bash

   ./gradlew :shared:assemble      # Assemble the Shared KMP module
   ./gradlew :app:assembleDebug    # Build debug APK

Test Strategy
=============

The app combines four verification layers:

* Linting
* Unit tests
* Compose preview screenshot tests
* Instrumented tests on an Android emulator

Linting
-------

Run ``./gradlew lint`` — this command shall yield no warnings. Use Android Studio
code inspection for deeper static analysis (a few IDE-only inspections cannot be
resolved automatically).

Compose Preview Screenshot Tests
--------------------------------

Compose preview screenshot tests run quickly and independently of an emulator,
covering four variants: portrait/landscape and light/dark mode.

Limitations:

* Two tests inside ``:feed`` (``FeedProfileScheduleScreenTest``,
  ``FeedHistoryScreenTest``) run in landscape mode only due to heap memory usage.
* The ``:info`` screen is excluded because ``LibrariesContainer`` renders dynamic
  content that cannot be mocked.

Locations and commands:

* Tests: ``<module>/src/screenshotTest/kotlin/com/aquariumcontrol/<module>/``
* Reference images: ``<module>/src/screenshotTestDebug/kotlin/com/aquariumcontrol/<module>/``
* HTML reports (reference, actual, delta): ``build/reports/screenshotTest/preview/debug/``

.. code-block:: bash

   ./gradlew :<module>:updateDebugScreenshotTest     # Regenerate reference images
   ./gradlew :<module>:validateDebugScreenshotTest   # Validate against references

Omitting ``:<module>`` runs across all modules.

Instrumented Tests
------------------

Instrumented tests run against an Android emulator (Pixel 5, API S) and cover:

* Full-screen screenshot verification (``<ScreenName>Test``)
* Navigation callback verification when tapping UI controls (``<ScreenName>UITest``)

Limitations:

* The ``:info`` screen is excluded because ``LibrariesContainer`` cannot be mocked
  in instrumented tests.

.. code-block:: bash

   ./gradlew :<module>:connectedDebugAndroidTest

Reports are written to ``build/reports/androidTests/connected/debug/``. Each
instrumented screenshot test class provides a ``recordMode`` flag: ``true``
captures new images on the device under
``/data/data/com.laimburggasse.aquariumcontrol.<module>.test/files/screenshots_output/``
for download into the repository, while ``false`` validates against existing
references.

Unit Tests
----------

Unit tests cover all ViewModels (using ``MockK`` and ``Turbine``) and all
``:shared`` repositories (using mock implementations of the Ktor ``*ApiService``
interfaces).

.. code-block:: bash

   ./gradlew :<module>:testDebugUnitTest       # Run unit tests for one module
   ./gradlew testDebugUnitTest                 # Run all unit tests
   ./gradlew createDebugUnitTestCoverageReport # Generate coverage report
   ./gradlew jacocoTestReport                  # JaCoCo report (excluding injected code)

JaCoCo HTML reports are written to
``<module>/build/reports/jacoco/jacocoTestReport/html``.

Mobile-to-API Static Contract Check
-----------------------------------

``aquariumcontrol-doc`` includes a zero-dependency static check
(``scripts/check_android_api_contract.py``) verifying that every endpoint
declared in ``:shared``'s ``WebApiUrls.kt`` exists as a registered ``case`` in
``aquariumcontrol-api/api.php``:

.. code-block:: bash

   cd aquariumcontrol-doc
   make check-android-api

This check also runs automatically during ``make html``, ``make strict``, and
GitHub Actions CI.

Release Procedure
=================

#. Update ``versionCode`` and ``versionName`` in ``app/build.gradle.kts``.
#. Create a release branch (``release/<version>``), check it out, commit, and push.
#. Switch to the ``release`` build variant.
#. Build and generate a signed Android App Bundle (``.aab``).
#. Upload the signed bundle to the Google Play Console.
