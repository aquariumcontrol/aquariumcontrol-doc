#!/usr/bin/env python3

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

"""Generate per-element Graphviz SVG diagrams from metamodel/metamodel.yaml.

For every need type defined in ``metamodel/metamodel.yaml``, this script renders
an isolated left-to-right SVG diagram showing ONLY that focal element and its
direct incoming and outgoing linkages (solid arrow = mandatory link, dashed arrow
= optional link).

Outputs:
  * ``metamodel/elements/<type>.dot``
  * ``docs/_assets/metamodel/elements/<type>.svg``
"""

from __future__ import annotations

import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import yaml

DOC_REPO_ROOT = Path(__file__).resolve().parent.parent
METAMODEL_PATH = DOC_REPO_ROOT / "metamodel" / "metamodel.yaml"
DOT_OUT_DIR = DOC_REPO_ROOT / "metamodel" / "elements"
SVG_OUT_DIR = DOC_REPO_ROOT / "docs" / "_assets" / "metamodel" / "elements"

# Border accent colors matched to the fill colors in metamodel/metamodel.yaml
BORDER_COLORS = {
    "#F8CECC": "#B85450",  # hazard (red)
    "#DAE8FC": "#6C8EBF",  # sys_req (blue)
    "#FFF2CC": "#D6B656",  # feat / sys_arc (yellow)
    "#C8E6C9": "#388E3C",  # sw_mod (medium green)
    "#D5E8D4": "#82B366",  # sw_req / comp / comp_arc / arc_int (light green)
    "#E0F2F1": "#00897B",  # hw_comp / hw_req (teal)
    "#E8F5E9": "#2E7D32",  # code_impl (pale green)
    "#E1D5E7": "#9673A6",  # dec_rec (purple)
    "#FFE6CC": "#D79B00",  # test_case / ver_report (orange)
    "#F5F5F5": "#666666",  # doc_guide (grey)
}

EDGE_COLORS = {
    "mitigates": "#B85450",
    "mitigated_by": "#B85450",
    "affects": "#B85450",
    "derived_from": "#2B5B84",
    "fully_verifies": "#D79B00",
    "partially_verifies": "#D79B00",
    "evidence": "#D79B00",
    "implements": "#2E7D32",
    "consists_of": "#388E3C",
}


def html_escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def parse_links(raw_links: dict[str, str] | None) -> list[tuple[str, str]]:
    """Return list of (link_name, target_type) pairs."""
    pairs: list[tuple[str, str]] = []
    for link_name, targets_str in (raw_links or {}).items():
        for t in targets_str.split(","):
            t = t.strip()
            if t:
                pairs.append((link_name, t))
    return pairs


def node_label(ntype: str, spec: dict, focal: bool) -> str:
    title = html_escape(spec.get("title", ntype))
    prefix = html_escape(spec.get("prefix", ""))
    if focal:
        return (
            '<<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="2">'
            f'<TR><TD><B><FONT POINT-SIZE="12">{html_escape(ntype)}</FONT></B>  '
            f'<FONT POINT-SIZE="9">({prefix})</FONT></TD></TR>'
            f'<TR><TD><FONT POINT-SIZE="9" COLOR="#333333">{title}</FONT></TD></TR>'
            "</TABLE>>"
        )
    return (
        '<<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="1">'
        f'<TR><TD><B>{html_escape(ntype)}</B>  <FONT POINT-SIZE="8">({prefix})</FONT></TD></TR>'
        f'<TR><TD><FONT POINT-SIZE="8" COLOR="#555555">{title}</FONT></TD></TR>'
        "</TABLE>>"
    )


def pick_edge_color(link_names: list[str]) -> str:
    for name in link_names:
        if name in EDGE_COLORS:
            return EDGE_COLORS[name]
    return "#444444"


def render_element_dot(
    focal_type: str,
    all_types: dict[str, dict],
    all_edges: list[tuple[str, str, str, bool]],
) -> str:
    """Build DOT source showing only focal_type and its direct incoming/outgoing edges."""
    # Filter edges touching focal_type
    direct_edges = [
        (src, dst, link, mandatory)
        for (src, dst, link, mandatory) in all_edges
        if src == focal_type or dst == focal_type
    ]

    # Group parallel edges with identical (src, dst, mandatory)
    grouped: dict[tuple[str, str, bool], list[str]] = defaultdict(list)
    neighbors: set[str] = set()
    for src, dst, link, mandatory in direct_edges:
        grouped[(src, dst, mandatory)].append(link)
        if src != focal_type:
            neighbors.add(src)
        if dst != focal_type:
            neighbors.add(dst)

    lines = [
        f"digraph Element_{focal_type} {{",
        "    graph [",
        "        rankdir=LR,",
        "        splines=true,",
        "        nodesep=0.40,",
        "        ranksep=0.95,",
        "        pad=0.20,",
        '        bgcolor="white"',
        "    ];",
        "    node [",
        "        shape=box,",
        '        style="rounded,filled",',
        '        fontname="Helvetica",',
        "        fontsize=10,",
        '        margin="0.14,0.09"',
        "    ];",
        "    edge [",
        '        fontname="Helvetica",',
        "        fontsize=9,",
        "        arrowsize=0.75",
        "    ];",
        "",
    ]

    # Focal node (emphasized border)
    fspec = all_types[focal_type]
    ffill = fspec.get("color", "#FFFFFF")
    fborder = BORDER_COLORS.get(ffill, "#333333")
    lines.append(
        f'    {focal_type} [fillcolor="{ffill}", color="{fborder}", penwidth=2.6, '
        f"label={node_label(focal_type, fspec, focal=True)}];"
    )

    # Neighbor nodes (deterministic order matching metamodel.yaml)
    ordered_neighbors = [t for t in all_types if t in neighbors]
    for nb in ordered_neighbors:
        nspec = all_types[nb]
        nfill = nspec.get("color", "#FFFFFF")
        nborder = BORDER_COLORS.get(nfill, "#555555")
        lines.append(
            f'    {nb} [fillcolor="{nfill}", color="{nborder}", penwidth=1.2, '
            f"label={node_label(nb, nspec, focal=False)}];"
        )

    lines.append("")

    # Edges (deterministic order)
    for (src, dst, mandatory), link_names in sorted(grouped.items()):
        # Preserve definition order & deduplicate
        unique_names = list(dict.fromkeys(link_names))
        label_str = " / ".join(unique_names)
        color = pick_edge_color(unique_names)
        style_attr = "solid" if mandatory else "dashed"
        penwidth = "1.6" if mandatory else "1.2"
        lines.append(
            f'    {src} -> {dst} [label=" {label_str} ", style={style_attr}, '
            f'color="{color}", penwidth={penwidth}];'
        )

    lines.append("}")
    return "\n".join(lines) + "\n"


def main() -> int:
    meta = yaml.safe_load(METAMODEL_PATH.read_text(encoding="utf-8"))
    all_types: dict[str, dict] = meta.get("needs_types", {})

    # Collect all directed edges (src, dst, link_name, is_mandatory)
    all_edges: list[tuple[str, str, str, bool]] = []
    for ntype, spec in all_types.items():
        for link_name, target in parse_links(spec.get("mandatory_links")):
            if target in all_types:
                all_edges.append((ntype, target, link_name, True))
        for link_name, target in parse_links(spec.get("optional_links")):
            if target in all_types:
                all_edges.append((ntype, target, link_name, False))

    DOT_OUT_DIR.mkdir(parents=True, exist_ok=True)
    SVG_OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Remove stale generated files if any type was renamed/removed
    for stale in DOT_OUT_DIR.glob("*.dot"):
        if stale.stem not in all_types:
            stale.unlink()
    for stale in SVG_OUT_DIR.glob("*.svg"):
        if stale.stem not in all_types:
            stale.unlink()

    for ntype in all_types:
        dot_path = DOT_OUT_DIR / f"{ntype}.dot"
        svg_path = SVG_OUT_DIR / f"{ntype}.svg"
        dot_src = render_element_dot(ntype, all_types, all_edges)
        dot_path.write_text(dot_src, encoding="utf-8")
        res = subprocess.run(
            ["dot", "-Tsvg", str(dot_path), "-o", str(svg_path)],
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            print(f"[generate_element_diagrams] ERROR rendering {ntype}: {res.stderr}", file=sys.stderr)
            return res.returncode

    print(f"[generate_element_diagrams] Rendered {len(all_types)} element SVG diagrams into {SVG_OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
