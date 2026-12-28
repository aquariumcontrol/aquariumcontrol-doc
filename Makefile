# Standalone Sphinx + Graphviz Makefile for aquariumcontrol-doc (Option B — no Bazel)

PYTHON      ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
SPHINXBUILD ?= $(if $(wildcard .venv/bin/sphinx-build),.venv/bin/sphinx-build,sphinx-build)
SOURCEDIR   := docs
BUILDDIR    := docs/_build
METAMODEL   := metamodel
CORE_DIR          ?= ../aquariumcontrol-core
RELAYACTUATOR_DIR ?= ../aquariumcontrol-relayactuator
DATABASE_DIR      ?= ../aquariumcontrol-database
API_DIR           ?= ../aquariumcontrol-api
WEBSITE_DIR       ?= ../aquariumcontrol-website
ANDROID_DIR       ?= ../aquariumcontrol-android
IOS_DIR           ?= ../aquariumcontrol-ios
E2E_DIR           ?= ../aquariumcontrol-e2e
HARDWARE_DIR      ?= ../aquariumcontrol-hardware
JUNIT_XML               ?=
RELAYACTUATOR_JUNIT_XML ?=
API_JUNIT_XML           ?=
ANDROID_JUNIT_DIR       ?=
IOS_XCRESULT_JSON       ?=
E2E_JUNIT_DIR           ?=
BUILD_RUSTDOC     ?= 1

.PHONY: help html strict needs sync-components req-trace-diagram rustdoc check-website-api check-android-api validate metamodel-diagram clean

help:
	@echo "Targets:"
	@echo "  make metamodel-diagram  Render metamodel/metamodel.dot to SVG & PNG and sync to docs/_assets/metamodel/"
	@echo "  make sync-components    Sync component docs and extract Rust/Arduino/PHP/Hurl/JS/Kotlin/Swift traces"
	@echo "  make req-trace-diagram  Render Graphviz SVG linking Features, System Requirements, and Software Requirements"
	@echo "  make check-website-api  Verify all API actions called in aquariumcontrol-website exist in api.php"
	@echo "  make check-android-api  Verify all API actions in aquariumcontrol-android :shared WebApiUrls.kt exist in api.php"
	@echo "  make rustdoc            Build cargo doc in aquariumcontrol-core and bundle into docs/_build/html/rustdoc/"
	@echo "  make html               Sync components, render diagram, build HTML + rustdoc + needs.json, and validate"
	@echo "  make strict             Same as html, treating all Sphinx warnings as errors (-W -E)"
	@echo "  make validate           Validate docs/_build/html/needs.json against metamodel/metamodel.yaml"
	@echo "  make needs              Build only needs.json"
	@echo "  make clean              Remove Sphinx build and staged component artifacts"

metamodel-diagram:
	dot -Tsvg $(METAMODEL)/metamodel.dot -o $(METAMODEL)/metamodel.svg
	dot -Tpng -Gdpi=150 $(METAMODEL)/metamodel.dot -o $(METAMODEL)/metamodel.png
	mkdir -p $(SOURCEDIR)/_assets/metamodel
	cp $(METAMODEL)/metamodel.svg $(METAMODEL)/metamodel.png $(SOURCEDIR)/_assets/metamodel/
	$(PYTHON) scripts/generate_element_diagrams.py

sync-components:
	$(PYTHON) scripts/sync_components.py --core-dir "$(CORE_DIR)" --relayactuator-dir "$(RELAYACTUATOR_DIR)" --database-dir "$(DATABASE_DIR)" --api-dir "$(API_DIR)" --website-dir "$(WEBSITE_DIR)" --android-dir "$(ANDROID_DIR)" --ios-dir "$(IOS_DIR)" --e2e-dir "$(E2E_DIR)" --hardware-dir "$(HARDWARE_DIR)" $(if $(JUNIT_XML),--junit-xml "$(JUNIT_XML)",) $(if $(RELAYACTUATOR_JUNIT_XML),--relayactuator-junit-xml "$(RELAYACTUATOR_JUNIT_XML)",) $(if $(API_JUNIT_XML),--api-junit-xml "$(API_JUNIT_XML)",) $(if $(ANDROID_JUNIT_DIR),--android-junit-dir "$(ANDROID_JUNIT_DIR)",) $(if $(IOS_XCRESULT_JSON),--ios-xcresult-json "$(IOS_XCRESULT_JSON)",) $(if $(E2E_JUNIT_DIR),--e2e-junit-dir "$(E2E_JUNIT_DIR)",) --allow-missing

req-trace-diagram: sync-components
	$(PYTHON) scripts/generate_req_trace_diagram.py

check-website-api:
	$(PYTHON) scripts/check_website_api_contract.py --website-dir "$(WEBSITE_DIR)" --api-dir "$(API_DIR)" --allow-missing

check-android-api:
	$(PYTHON) scripts/check_android_api_contract.py --android-dir "$(ANDROID_DIR)" --api-dir "$(API_DIR)" --allow-missing

rustdoc:
	$(PYTHON) scripts/sync_rustdoc.py --core-dir "$(CORE_DIR)" --output-dir "$(BUILDDIR)/html/rustdoc" $(if $(filter 0,$(BUILD_RUSTDOC)),--skip-build,) --allow-missing

html: metamodel-diagram req-trace-diagram check-website-api check-android-api
	$(SPHINXBUILD) -b html $(SOURCEDIR) $(BUILDDIR)/html
	$(MAKE) rustdoc
	$(PYTHON) scripts/validate_metamodel.py

strict: metamodel-diagram req-trace-diagram check-website-api check-android-api
	$(SPHINXBUILD) -W -E -b html $(SOURCEDIR) $(BUILDDIR)/html
	$(MAKE) rustdoc
	$(PYTHON) scripts/validate_metamodel.py

validate:
	$(PYTHON) scripts/validate_metamodel.py

needs: sync-components
	$(SPHINXBUILD) -b needs $(SOURCEDIR) $(BUILDDIR)/needs

clean:
	rm -rf $(BUILDDIR) $(SOURCEDIR)/_components $(SOURCEDIR)/_assets/diagrams
