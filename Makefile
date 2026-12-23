# Standalone Sphinx + Graphviz Makefile for aquariumcontrol-doc (no Bazel required)

SPHINXBUILD ?= sphinx-build
SOURCEDIR   := docs
BUILDDIR    := docs/_build
METAMODEL   := metamodel

.PHONY: help html needs metamodel-diagram clean

help:
	@echo "Targets:"
	@echo "  make metamodel-diagram  Render metamodel/metamodel.dot to SVG & PNG and sync to docs/_assets/metamodel/"
	@echo "  make html               Build HTML documentation + needs.json via Sphinx"
	@echo "  make needs              Build only needs.json (for cross-repo consumption)"
	@echo "  make clean              Remove Sphinx build artifacts"

metamodel-diagram:
	dot -Tsvg $(METAMODEL)/metamodel.dot -o $(METAMODEL)/metamodel.svg
	dot -Tpng -Gdpi=150 $(METAMODEL)/metamodel.dot -o $(METAMODEL)/metamodel.png
	mkdir -p $(SOURCEDIR)/_assets/metamodel
	cp $(METAMODEL)/metamodel.svg $(METAMODEL)/metamodel.png $(SOURCEDIR)/_assets/metamodel/

html: metamodel-diagram
	$(SPHINXBUILD) -b html $(SOURCEDIR) $(BUILDDIR)/html

needs:
	$(SPHINXBUILD) -b needs $(SOURCEDIR) $(BUILDDIR)/needs

clean:
	rm -rf $(BUILDDIR)
