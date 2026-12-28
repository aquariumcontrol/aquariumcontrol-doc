# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Uwe Martin
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""Sphinx configuration for AquariumControl system documentation.

Standalone (non-Bazel) Sphinx + Sphinx-Needs configuration that dynamically
loads need types, extra options, and link definitions from
``../metamodel/metamodel.yaml``.
"""

from __future__ import annotations

from pathlib import Path
import sys
import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
METAMODEL_PATH = ROOT_DIR / "metamodel" / "metamodel.yaml"
sys.path.insert(0, str(Path(__file__).resolve().parent / "_ext"))

project = "AquariumControl"
copyright = "2026, Uwe Martin"
author = "Uwe Martin"

extensions = [
    "sphinx_needs",
    "sphinx.ext.graphviz",
    "sphinxcontrib.plantuml",
    "myst_parser",
    "release_dashboard",
]

templates_path = ["_templates"]
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]

html_theme = "furo"
html_static_path = ["_assets"]
html_css_files = ["css/custom.css"]
html_logo = "_assets/images/Logo.png"
graphviz_output_format = "svg"
plantuml = "plantuml"
plantuml_output_format = "svg"

# ------------------------------------------------------------------------------
# Load Sphinx-Needs metamodel from metamodel/metamodel.yaml (S-CORE-inspired)
# ------------------------------------------------------------------------------
with METAMODEL_PATH.open("r", encoding="utf-8") as fh:
    _metamodel = yaml.safe_load(fh)

_base_opts = _metamodel.get("needs_types_base_options", {})
_extra_options_set: set[str] = set()
_extra_options_set.update(_base_opts.get("mandatory_options", {}).keys())
_extra_options_set.update(_base_opts.get("optional_options", {}).keys())

_builtin_options = {"id", "title", "status", "tags", "content", "type", "style"}

needs_types = []
for _directive, _spec in _metamodel.get("needs_types", {}).items():
    needs_types.append(
        {
            "directive": _directive,
            "title": _spec.get("title", _directive),
            "prefix": _spec.get("prefix", f"{_directive.upper()}__"),
            "color": _spec.get("color", "#FFFFFF"),
            "style": _spec.get("style", "node"),
        }
    )
    _extra_options_set.update(_spec.get("mandatory_options", {}).keys())
    _extra_options_set.update(_spec.get("optional_options", {}).keys())

needs_fields = {
    _opt: {"schema": {"type": "string"}, "nullable": True}
    for _opt in sorted(_extra_options_set - _builtin_options)
}

needs_links = {
    _link_name: {
        "incoming": _link_spec["incoming"],
        "outgoing": _link_spec["outgoing"],
    }
    for _link_name, _link_spec in _metamodel.get("needs_extra_links", {}).items()
}

# Export needs.json on every build so sibling repos can reference SYS_REQ__ / FEAT__ / HAZ__
needs_build_json = True
needs_id_required = True
needs_id_regex = r"^[A-Z_]+__[a-zA-Z0-9_]+$"

# Component repositories can be plugged in here once they export needs.json:
# needs_external_needs = [
#     {
#         "base_url": "https://aquariumcontrol.github.io/aquariumcontrol-core/",
#         "json_path": "../../aquariumcontrol-core/docs/_build/html/needs.json",
#         "id_prefix": "",
#     },
# ]
