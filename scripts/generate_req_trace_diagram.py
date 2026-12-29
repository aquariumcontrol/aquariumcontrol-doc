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

"""Generate a clustered Graphviz SVG linking System Features, System Requirements,
and Software Requirements.

Parses:
  * ``docs/system/features.rst`` (``feat`` / ``FEAT__*``)
  * ``docs/system/requirements.rst`` (``sys_req`` / ``SYS_REQ__*``)
  * ``docs/_components/*/requirements/*.rst`` (``sw_req`` / ``SW_REQ__*``)

Renders a left-to-right clustered Graphviz diagram:
  * Left:   System Features (``FEAT__*``)
  * Middle: System Requirements (``SYS_REQ__*``), clustered by domain
  * Right:  Software Requirements (``SW_REQ__*``), clustered by repository & domain

Every node carries a hover tooltip (full requirement title) and a clickable
relative URL (``target="_top"``) resolving cleanly both when embedded via
``<object>`` inside ``system/requirements.html`` and when opened directly in a
new browser tab from ``_static/diagrams/req_traceability.svg``.

Outputs:
  * ``docs/_assets/diagrams/req_traceability.dot``
  * ``docs/_assets/diagrams/req_traceability.svg``
"""

from __future__ import annotations

import re
import subprocess
import sys
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path

DOC_REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = DOC_REPO_ROOT / "docs"
OUT_DIR = DOCS_DIR / "_assets" / "diagrams"
DOT_PATH = OUT_DIR / "req_traceability.dot"
SVG_PATH = OUT_DIR / "req_traceability.svg"

DIRECTIVE_RE = re.compile(r"^\.\.\s+(feat|sys_req|sw_req|hw_req)::\s*(.+?)\s*$")
OPTION_RE = re.compile(r"^\s+:([a-z0-9_]+):\s*(.*?)\s*$")


@dataclass
class NeedNode:
    need_type: str  # feat | sys_req | sw_req
    nid: str
    title: str
    domain: str
    repo: str = ""
    stage: str = ""
    page_stem: str = ""
    safety: str = "none"
    satisfied_by: list[str] = field(default_factory=list)
    derived_from: list[str] = field(default_factory=list)


def dot_escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", " ")
    )


def html_escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def split_csv(val: str) -> list[str]:
    return [x.strip() for x in val.split(",") if x.strip()]


def parse_rst_needs(
    rst_path: Path,
    allowed_types: set[str],
    stage: str = "",
) -> list[NeedNode]:
    """Parse ``feat``, ``sys_req``, or ``sw_req`` directives from an RST file."""
    if not rst_path.exists():
        return []

    lines = rst_path.read_text(encoding="utf-8").splitlines()
    results: list[NeedNode] = []
    i = 0
    while i < len(lines):
        m = DIRECTIVE_RE.match(lines[i])
        if not m or m.group(1) not in allowed_types:
            i += 1
            continue

        ntype, title = m.group(1), m.group(2)
        opts: dict[str, str] = {}
        i += 1
        while i < len(lines):
            om = OPTION_RE.match(lines[i])
            if om:
                opts[om.group(1)] = om.group(2)
                i += 1
            elif not lines[i].strip():
                i += 1
                break
            else:
                break

        nid = opts.get("id", "")
        if not nid:
            continue

        parts = nid.split("__")
        domain = parts[1] if len(parts) >= 3 else "general"
        results.append(
            NeedNode(
                need_type=ntype,
                nid=nid,
                title=title,
                domain=domain,
                repo=opts.get("repo", ""),
                stage=stage,
                page_stem=rst_path.stem,
                safety=opts.get("safety", "none"),
                satisfied_by=split_csv(opts.get("satisfied_by", "")),
                derived_from=split_csv(opts.get("derived_from", "")),
            )
        )
    return results


def nice_domain_label(domain: str) -> str:
    mapping = {
        "android_ui": "Android UI",
        "api": "REST API",
        "balling": "Balling",
        "cabinet": "Control Cabinet",
        "circuit_breaker": "Circuit Breaker",
        "control_cabinet": "Control Cabinet",
        "database": "Database",
        "dispatch": "Dispatch (IPC)",
        "feed": "Feed",
        "firmware": "Controllino Firmware",
        "food": "Food",
        "general": "General",
        "glass_tube_fuse": "Glass Tube Fuse",
        "hardware": "Hardware & Control Cabinet",
        "ios_ui": "iOS UI",
        "main_switch": "Main Switch",
        "metering_pump": "Metering Pump",
        "mineral": "Mineral (Balling)",
        "overview": "Overview",
        "peristaltic_pump": "Peristaltic Pump",
        "power_socket": "Power Socket",
        "power_supply": "12 V Power Supply",
        "raspi_interface_board": "Raspberry Pi Interface Board",
        "recorder": "Recorder",
        "refill": "Refill",
        "relayactuator": "Relay Actuator",
        "relays": "Relays",
        "schedule": "Schedule",
        "schedule_and_timedata": "Schedule & Time Data",
        "sensors": "Sensors",
        "shared_kmp": "Shared KMP",
        "simulator": "Simulator",
        "thermal": "Thermal",
        "tools": "Admin & Commissioning Tools",
        "utilities": "Utilities",
        "ventilation_fan": "Ventilation Fan",
        "watchmen": "Watchmen",
        "water": "Water (Refill)",
        "website": "Web Frontend",
    }
    return mapping.get(domain, domain.replace("_", " ").title())


def short_req_label(node: NeedNode) -> str:
    """Compact readable label inside a cluster (strips redundant prefix)."""
    parts = node.nid.split("__")
    short_id = "__".join(parts[1:]) if len(parts) >= 2 else node.nid
    return short_id


def render_dot(
    feats: list[NeedNode],
    sys_reqs: list[NeedNode],
    sw_reqs: list[NeedNode],
) -> str:
    feat_ids = {n.nid for n in feats}
    sys_ids = {n.nid for n in sys_reqs}

    lines: list[str] = [
        "digraph RequirementsTraceability {",
        "    graph [",
        "        rankdir=LR,",
        "        compound=true,",
        "        splines=true,",
        "        nodesep=0.14,",
        "        ranksep=1.35,",
        "        pad=0.25,",
        '        fontname="Helvetica",',
        "        fontsize=11,",
        '        bgcolor="white",',
        '        label="AquariumControl Requirements Traceability (Features ← System Requirements ← Software & Hardware Requirements)",',
        "        labelloc=t,",
        "        labeljust=l",
        "    ];",
        "    node [",
        "        shape=box,",
        '        style="rounded,filled",',
        '        fontname="Helvetica",',
        "        fontsize=8.5,",
        '        margin="0.09,0.04",',
        "        height=0.24,",
        '        target="_top"',
        "    ];",
        "    edge [",
        "        arrowsize=0.55,",
        "        penwidth=0.95",
        "    ];",
        "",
    ]

    # 1. Left column: System Features cluster
    lines.extend([
        "    subgraph cluster_features {",
        '        label="System Features (FEAT__)";',
        '        style="rounded,filled";',
        '        fillcolor="#FFFDF2";',
        '        color="#D6B656";',
        "        penwidth=1.4;",
        "        fontsize=10.5;",
        '        fontname="Helvetica-Bold";',
        "",
    ])
    for f in feats:
        url = f"../../system/features.html#{f.nid}"
        tooltip = dot_escape(f"{f.nid}: {f.title}")
        label = html_escape(f.nid)
        title_short = html_escape(f.title)
        lines.append(
            f'        "{f.nid}" ['
            f'fillcolor="#FFF2CC", color="#D6B656", penwidth=1.2, '
            f'URL="{url}", tooltip="{tooltip}", '
            f'label=<<B>{label}</B><BR/><FONT POINT-SIZE="7.5" COLOR="#555555">{title_short}</FONT>>'
            f"];"
        )
    lines.extend(["    }", ""])

    # 2. Middle column: System Requirements grouped into domain clusters
    sys_by_domain: OrderedDict[str, list[NeedNode]] = OrderedDict()
    for sr in sys_reqs:
        sys_by_domain.setdefault(sr.domain, []).append(sr)

    lines.extend([
        "    subgraph cluster_system_requirements {",
        '        label="System Requirements (SYS_REQ__)";',
        '        style="rounded,filled";',
        '        fillcolor="#F4F8FE";',
        '        color="#6C8EBF";',
        "        penwidth=1.5;",
        "        fontsize=10.5;",
        '        fontname="Helvetica-Bold";',
        "",
    ])
    for domain, nodes in sys_by_domain.items():
        cl_id = f"cluster_sys_{domain}"
        cl_label = dot_escape(f"{nice_domain_label(domain)} ({len(nodes)})")
        lines.extend([
            f"        subgraph {cl_id} {{",
            f'            label="{cl_label}";',
            '            style="rounded,filled";',
            '            fillcolor="#EBF3FD";',
            '            color="#9BB7DC";',
            "            penwidth=1.0;",
            "            fontsize=9.5;",
            '            fontname="Helvetica-Bold";',
        ])
        for sr in nodes:
            url = f"../../system/requirements.html#{sr.nid}"
            tooltip = dot_escape(f"{sr.nid}: {sr.title}")
            border = "#B85450" if sr.safety != "none" else "#6C8EBF"
            pw = "1.5" if sr.safety != "none" else "1.0"
            lines.append(
                f'            "{sr.nid}" ['
                f'fillcolor="#DAE8FC", color="{border}", penwidth={pw}, '
                f'URL="{url}", tooltip="{tooltip}", '
                f'label="{dot_escape(short_req_label(sr))}"'
                f"];"
            )
        lines.extend(["        }", ""])
    lines.extend(["    }", ""])

    # 3. Right column: Software Requirements grouped by repository -> domain clusters
    sw_by_repo_domain: OrderedDict[str, OrderedDict[str, list[NeedNode]]] = OrderedDict()
    for sw in sw_reqs:
        repo_key = sw.repo or f"aquariumcontrol-{sw.stage}"
        group_key = sw.page_stem or sw.domain
        sw_by_repo_domain.setdefault(repo_key, OrderedDict()).setdefault(group_key, []).append(sw)

    lines.extend([
        "    subgraph cluster_software_requirements {",
        '        label="Software & Hardware Requirements (SW_REQ__ / HW_REQ__)";',
        '        style="rounded,filled";',
        '        fillcolor="#F3FAF3";',
        '        color="#82B366";',
        "        penwidth=1.5;",
        "        fontsize=10.5;",
        '        fontname="Helvetica-Bold";',
        "",
    ])
    for repo_name, domain_map in sw_by_repo_domain.items():
        repo_slug = re.sub(r"[^a-z0-9_]", "_", repo_name.lower())
        repo_total = sum(len(v) for v in domain_map.values())
        is_hw_repo = repo_name == "aquariumcontrol-hardware"
        repo_fill = "#E0F2F1" if is_hw_repo else "#E9F5E9"
        repo_border = "#00897B" if is_hw_repo else "#73A85A"
        lines.extend([
            f"        subgraph cluster_sw_repo_{repo_slug} {{",
            f'            label="{dot_escape(repo_name)} ({repo_total})";',
            '            style="rounded,filled";',
            f'            fillcolor="{repo_fill}";',
            f'            color="{repo_border}";',
            "            penwidth=1.2;",
            "            fontsize=9.8;",
            '            fontname="Helvetica-Bold";',
        ])
        for group_key, nodes in domain_map.items():
            # If repo only has 1 file/group, put nodes directly in the repo cluster
            if len(domain_map) == 1:
                indent = "            "
            else:
                grp_slug = re.sub(r"[^a-z0-9_]", "_", group_key.lower())
                grp_label = dot_escape(f"{nice_domain_label(group_key)} ({len(nodes)})")
                lines.extend([
                    f"            subgraph cluster_sw_{repo_slug}_{grp_slug} {{",
                    f'                label="{grp_label}";',
                    '                style="rounded,filled";',
                    '                fillcolor="#F7FCF7";',
                    '                color="#A5CC94";',
                    "                penwidth=0.9;",
                    "                fontsize=9;",
                    '                fontname="Helvetica-Bold";',
                ])
                indent = "                "

            for sw in nodes:
                url = f"../../_components/{sw.stage}/requirements/{sw.page_stem}.html#{sw.nid}"
                tooltip = dot_escape(f"{sw.nid}: {sw.title}")
                is_hw = sw.need_type == "hw_req"
                node_fill = "#E0F2F1" if is_hw else "#D5E8D4"
                default_border = "#00897B" if is_hw else "#82B366"
                border = "#B85450" if sw.safety != "none" else default_border
                pw = "1.5" if sw.safety != "none" else "1.0"
                lines.append(
                    f'{indent}"{sw.nid}" ['
                    f'fillcolor="{node_fill}", color="{border}", penwidth={pw}, '
                    f'URL="{url}", tooltip="{tooltip}", '
                    f'label="{dot_escape(short_req_label(sw))}"'
                    f"];"
                )
            if len(domain_map) > 1:
                lines.append("            }")
        lines.extend(["        }", ""])
    lines.extend(["    }", ""])

    # 4. Edges:
    # Draw FEAT -> SYS_REQ with dir=back so rankdir=LR orders FEAT | SYS_REQ | SW_REQ
    # while arrowheads accurately point SYS_REQ --satisfied_by--> FEAT.
    lines.append("    // System Requirement --satisfied_by--> Feature")
    for sr in sys_reqs:
        for fid in sr.satisfied_by:
            if fid in feat_ids:
                lines.append(
                    f'    "{fid}" -> "{sr.nid}" '
                    f'[dir=back, color="#B8860B", tooltip="{dot_escape(sr.nid)} satisfied_by {dot_escape(fid)}"];'
                )

    lines.append("")
    lines.append("    // Software Requirement --derived_from--> System Requirement")
    for sw in sw_reqs:
        for sid in sw.derived_from:
            if sid in sys_ids:
                lines.append(
                    f'    "{sid}" -> "{sw.nid}" '
                    f'[dir=back, color="#2B5B84", tooltip="{dot_escape(sw.nid)} derived_from {dot_escape(sid)}"];'
                )

    lines.append("}")
    return "\n".join(lines) + "\n"


def main() -> int:
    feats = parse_rst_needs(DOCS_DIR / "system" / "features.rst", {"feat"})
    sys_reqs = parse_rst_needs(DOCS_DIR / "system" / "requirements.rst", {"sys_req"})

    sw_reqs: list[NeedNode] = []
    comp_root = DOCS_DIR / "_components"
    if comp_root.exists():
        for stage_dir in sorted(p for p in comp_root.iterdir() if p.is_dir()):
            req_dir = stage_dir / "requirements"
            if not req_dir.exists():
                continue
            for rst_file in sorted(req_dir.glob("*.rst")):
                sw_reqs.extend(parse_rst_needs(rst_file, {"sw_req", "hw_req"}, stage=stage_dir.name))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    dot_src = render_dot(feats, sys_reqs, sw_reqs)
    DOT_PATH.write_text(dot_src, encoding="utf-8")

    res = subprocess.run(
        ["dot", "-Tsvg", str(DOT_PATH), "-o", str(SVG_PATH)],
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        print(f"[generate_req_trace_diagram] ERROR: dot failed:\n{res.stderr}", file=sys.stderr)
        return res.returncode

    sw_count = sum(1 for n in sw_reqs if n.need_type == "sw_req")
    hw_count = sum(1 for n in sw_reqs if n.need_type == "hw_req")
    print(
        f"[generate_req_trace_diagram] Rendered {SVG_PATH} "
        f"({len(feats)} feat, {len(sys_reqs)} sys_req, {sw_count} sw_req, {hw_count} hw_req)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
