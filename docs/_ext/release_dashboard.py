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

"""Sphinx extension rendering fast, live Release Dashboard tables from Sphinx-Needs.

Computes all cross-level element linkage statistics and per-component aggregated
test execution status in a single O(N) pass over ``SphinxNeedsData.get_needs_view()``
during ``doctree-resolved`` (keeping full strict builds fast instead of running
hundreds of repeated ``:need_count:`` filter evaluations).
"""

from __future__ import annotations

from typing import Any

from docutils import nodes
from docutils.parsers.rst import directives
from sphinx.application import Sphinx
from sphinx.util.docutils import SphinxDirective
from sphinx_needs.data import SphinxNeedsData

COMPONENT_REPOS: list[tuple[str, str, str]] = [
    ("core", "aquariumcontrol-core", "Core Application"),
    ("relayactuator", "aquariumcontrol-relayactuator", "Relay Actuator Firmware"),
    ("database", "aquariumcontrol-database", "Database"),
    ("api", "aquariumcontrol-api", "REST API"),
    ("website", "aquariumcontrol-website", "Website"),
    ("android", "aquariumcontrol-android", "Android App"),
    ("ios", "aquariumcontrol-ios", "iOS App"),
]

VALID_SECTIONS = {
    "snapshot",
    "linkage-system",
    "linkage-component",
    "linkage-verification",
    "components",
    "test-status",
}


class release_dashboard_node(nodes.General, nodes.Element):
    """Placeholder node replaced during ``doctree-resolved``."""


class ReleaseDashboardDirective(SphinxDirective):
    """Emit a live Release Dashboard summary table for a named section."""

    required_arguments = 1
    optional_arguments = 0
    has_content = False

    def run(self) -> list[nodes.Node]:
        section = self.arguments[0].strip()
        if section not in VALID_SECTIONS:
            return [
                self.state_machine.reporter.error(
                    f"Unknown release-dashboard section '{section}'. "
                    f"Expected one of: {', '.join(sorted(VALID_SECTIONS))}",
                    line=self.lineno,
                )
            ]
        node = release_dashboard_node()
        node["section"] = section
        return [node]


def _pct(num: int, den: int) -> str:
    if den <= 0:
        return "—"
    return f"{(num / den) * 100.0:.1f}%"


def _pct_class(num: int, den: int, *, zero_is_muted: bool = False) -> str:
    if den <= 0:
        return "rd-muted"
    ratio = num / den
    if ratio >= 0.9999:
        return "rd-ok"
    if ratio == 0.0 and zero_is_muted:
        return "rd-muted"
    return "rd-warn"


def _make_cell(
    content: str | nodes.Node | list[nodes.Node],
    *,
    bold: bool = False,
    css_class: str = "",
) -> nodes.entry:
    entry = nodes.entry()
    if css_class:
        entry["classes"].append(css_class)
    para = nodes.paragraph()
    if isinstance(content, str):
        if bold:
            para += nodes.strong(text=content)
        else:
            para += nodes.Text(content)
    elif isinstance(content, list):
        if bold:
            strong = nodes.strong()
            for child in content:
                strong += child
            para += strong
        else:
            for child in content:
                para += child
    else:
        if bold:
            strong = nodes.strong()
            strong += content
            para += strong
        else:
            para += content
    entry += para
    return entry


def _make_code_label(label: str, code: str) -> list[nodes.Node]:
    return [nodes.Text(f"{label} ("), nodes.literal(text=code), nodes.Text(")")]


def _make_doc_link(
    app: Sphinx,
    fromdocname: str,
    target_docname: str,
    label: str,
) -> nodes.Node:
    if target_docname in app.env.found_docs:
        uri = app.builder.get_relative_uri(fromdocname, target_docname)
        ref = nodes.reference("", "", internal=True, refuri=uri)
        ref += nodes.Text(label)
        return ref
    return nodes.Text(label)


def _build_table(
    headers: list[str],
    widths: list[int],
    rows: list[tuple[list[nodes.entry], str]],
) -> nodes.table:
    table = nodes.table(classes=["docutils", "align-default", "release-dashboard-table"])
    tgroup = nodes.tgroup(cols=len(headers))
    table += tgroup
    for w in widths:
        tgroup += nodes.colspec(colwidth=w)

    thead = nodes.thead()
    hrow = nodes.row()
    for h in headers:
        hrow += _make_cell(h)
    thead += hrow
    tgroup += thead

    tbody = nodes.tbody()
    for entries, row_cls in rows:
        row = nodes.row()
        if row_cls:
            row["classes"].append(row_cls)
        for entry in entries:
            row += entry
        tbody += row
    tgroup += tbody
    return table


def _nonempty(need: Any, field: str) -> bool:
    val = need.get(field)
    return bool(val)


def _has_any_verifying_test(need: Any) -> bool:
    return bool(need.get("fully_verifies_back") or need.get("partially_verifies_back"))


def _has_test_kind(need: Any, kind_substr: str) -> bool:
    return any(kind_substr in x for x in (need.get("fully_verifies_back") or ()))


def _belongs_to_component(need: Any, short_name: str) -> bool:
    targets = need.get("belongs_to") or ()
    mod_id = f"MOD__{short_name}"
    comp_prefix = f"COMP__{short_name}__"
    return any(t == mod_id or str(t).startswith(comp_prefix) for t in targets)


def _linkage_row(
    elem_label: list[nodes.Node],
    relation: str,
    subset: list[Any],
    predicate: Any,
    *,
    show_pct: bool = True,
) -> tuple[list[nodes.entry], str]:
    total = len(subset)
    linked = sum(1 for n in subset if predicate(n))
    unlinked = total - linked
    pct_str = _pct(linked, total) if show_pct else "—"
    pct_cls = _pct_class(linked, total) if show_pct else "rd-muted"
    return (
        [
            _make_cell(elem_label),
            _make_cell(relation),
            _make_cell(str(total), css_class="rd-num"),
            _make_cell(str(linked), css_class="rd-num"),
            _make_cell(str(unlinked), css_class="rd-num"),
            _make_cell(pct_str, css_class=f"rd-num {pct_cls}"),
        ],
        "",
    )


def _render_section(
    app: Sphinx,
    fromdocname: str,
    section: str,
    needs: list[Any],
) -> nodes.table:
    by_type: dict[str, list[Any]] = {}
    for n in needs:
        by_type.setdefault(n.get("type", ""), []).append(n)

    hazards = by_type.get("hazard", [])
    feats = by_type.get("feat", [])
    sys_reqs = by_type.get("sys_req", [])
    sys_arcs = by_type.get("sys_arc", [])
    arc_ints = by_type.get("arc_int", [])
    dec_recs = by_type.get("dec_rec", [])
    sw_mods = by_type.get("sw_mod", [])
    comps = by_type.get("comp", [])
    comp_arcs = by_type.get("comp_arc", [])
    sw_reqs = by_type.get("sw_req", [])
    hw_comps = by_type.get("hw_comp", [])
    hw_reqs = by_type.get("hw_req", [])
    impls = by_type.get("code_impl", [])
    tests = by_type.get("test_case", [])
    vreps = by_type.get("ver_report", [])

    if section == "snapshot":
        haz_mit = sum(1 for h in hazards if _nonempty(h, "mitigates_back") or _nonempty(h, "mitigated_by"))
        sys_der = sum(1 for s in sys_reqs if _nonempty(s, "derived_from_back"))
        sw_need_impl = [s for s in sw_reqs if "needs_impl" in (s.get("tags") or ())]
        sw_impl = sum(1 for s in sw_need_impl if _nonempty(s, "implements_back"))
        sw_ver = sum(1 for s in sw_reqs if _has_any_verifying_test(s))
        tc_pass = sum(1 for t in tests if t.get("result") == "passed")
        tc_fail = sum(1 for t in tests if t.get("result") == "failed")
        tc_open = len(tests) - tc_pass
        vrep_total_suites = len(COMPONENT_REPOS) + 2  # 7 SW repos + Hardware + System E2E
        vrep_valid = sum(1 for v in vreps if v.get("status") == "valid")
        tc_cls = "rd-fail" if tc_fail > 0 else _pct_class(tc_pass, len(tests))
        vrep_cls = _pct_class(vrep_valid, vrep_total_suites)

        rows = [
            (
                [
                    _make_cell("Total Tracked Engineering Artifacts (all metamodel types)", bold=True),
                    _make_cell(str(len(needs)), css_class="rd-num"),
                    _make_cell("—", css_class="rd-num rd-muted"),
                    _make_cell("—", css_class="rd-num rd-muted"),
                ],
                "",
            ),
            (
                [
                    _make_cell("Operational Hazards Mitigated (HAZ__ ← requirements)", bold=True),
                    _make_cell(f"{haz_mit} / {len(hazards)}", css_class="rd-num"),
                    _make_cell(str(len(hazards) - haz_mit), css_class="rd-num"),
                    _make_cell(_pct(haz_mit, len(hazards)), css_class=f"rd-num {_pct_class(haz_mit, len(hazards))}"),
                ],
                "",
            ),
            (
                [
                    _make_cell("System Requirements Derived (SYS_REQ__ → SW_REQ__ / HW_REQ__)", bold=True),
                    _make_cell(f"{sys_der} / {len(sys_reqs)}", css_class="rd-num"),
                    _make_cell(str(len(sys_reqs) - sys_der), css_class="rd-num"),
                    _make_cell(_pct(sys_der, len(sys_reqs)), css_class=f"rd-num {_pct_class(sys_der, len(sys_reqs))}"),
                ],
                "",
            ),
            (
                [
                    _make_cell("Hardware Requirements Allocated (HW_REQ__ → HW_COMP__)", bold=True),
                    _make_cell(f"{sum(1 for h in hw_reqs if _nonempty(h, 'satisfied_by'))} / {len(hw_reqs)}", css_class="rd-num"),
                    _make_cell(str(sum(1 for h in hw_reqs if not _nonempty(h, 'satisfied_by'))), css_class="rd-num"),
                    _make_cell(
                        _pct(sum(1 for h in hw_reqs if _nonempty(h, 'satisfied_by')), len(hw_reqs)),
                        css_class=f"rd-num {_pct_class(sum(1 for h in hw_reqs if _nonempty(h, 'satisfied_by')), len(hw_reqs))}",
                    ),
                ],
                "",
            ),
            (
                [
                    _make_cell("Software Requirements Implemented (needs_impl ← IMPL__)", bold=True),
                    _make_cell(f"{sw_impl} / {len(sw_need_impl)}", css_class="rd-num"),
                    _make_cell(str(len(sw_need_impl) - sw_impl), css_class="rd-num"),
                    _make_cell(_pct(sw_impl, len(sw_need_impl)), css_class=f"rd-num {_pct_class(sw_impl, len(sw_need_impl))}"),
                ],
                "",
            ),
            (
                [
                    _make_cell("Software Requirements Verified (all SW_REQ__ ← TC__)", bold=True),
                    _make_cell(f"{sw_ver} / {len(sw_reqs)}", css_class="rd-num"),
                    _make_cell(str(len(sw_reqs) - sw_ver), css_class="rd-num"),
                    _make_cell(_pct(sw_ver, len(sw_reqs)), css_class=f"rd-num {_pct_class(sw_ver, len(sw_reqs))}"),
                ],
                "",
            ),
            (
                [
                    _make_cell("Traceable Test Cases Passed (TC__ with result == passed)", bold=True),
                    _make_cell(f"{tc_pass} / {len(tests)}", css_class="rd-num"),
                    _make_cell(f"{tc_open} ({tc_fail} failed)", css_class="rd-num"),
                    _make_cell(_pct(tc_pass, len(tests)), css_class=f"rd-num {tc_cls}"),
                ],
                "",
            ),
            (
                [
                    _make_cell("Recorded Verification Reports (VREP__)", bold=True),
                    _make_cell(f"{len(vreps)} / {vrep_total_suites} suites ({vrep_valid} valid)", css_class="rd-num"),
                    _make_cell(str(vrep_total_suites - len(vreps)), css_class="rd-num"),
                    _make_cell(_pct(vrep_valid, vrep_total_suites), css_class=f"rd-num {vrep_cls}"),
                ],
                "",
            ),
        ]
        return _build_table(
            ["Release Indicator", "Status / Ratio", "Missing / Open", "Coverage / Pass Rate"],
            [44, 20, 16, 20],
            rows,
        )

    if section == "linkage-system":
        rows = [
            _linkage_row(_make_code_label("Operational Hazard", "hazard"), "Affects feature / module / component (affects)", hazards, lambda n: _nonempty(n, "affects")),
            _linkage_row(_make_code_label("Operational Hazard", "hazard"), "Mitigated by system, SW, or HW requirement (mitigates_back / mitigated_by)", hazards, lambda n: _nonempty(n, "mitigates_back") or _nonempty(n, "mitigated_by")),
            _linkage_row(_make_code_label("System Feature", "feat"), "Satisfies system requirement (satisfied_by_back)", feats, lambda n: _nonempty(n, "satisfied_by_back")),
            _linkage_row(_make_code_label("System Feature", "feat"), "Realized by components / views (belongs_to_back)", feats, lambda n: _nonempty(n, "belongs_to_back")),
            _linkage_row(_make_code_label("System Requirement", "sys_req"), "Allocated to system feature (satisfied_by)", sys_reqs, lambda n: _nonempty(n, "satisfied_by")),
            _linkage_row(_make_code_label("System Requirement", "sys_req"), "Derived to SW / HW requirement (derived_from_back)", sys_reqs, lambda n: _nonempty(n, "derived_from_back")),
            _linkage_row(_make_code_label("System Requirement", "sys_req"), "Referenced by architecture / interface (fulfils_back)", sys_reqs, lambda n: _nonempty(n, "fulfils_back")),
            _linkage_row(_make_code_label("System Architecture View", "sys_arc"), "Belongs to feature (belongs_to)", sys_arcs, lambda n: _nonempty(n, "belongs_to")),
            _linkage_row(_make_code_label("System Architecture View", "sys_arc"), "Includes modules / components / interfaces (includes)", sys_arcs, lambda n: _nonempty(n, "includes")),
            _linkage_row(_make_code_label("System Architecture View", "sys_arc"), "Fulfils system requirement (fulfils)", sys_arcs, lambda n: _nonempty(n, "fulfils")),
            _linkage_row(_make_code_label("Architecture Interface", "arc_int"), "Owned by component / feature (belongs_to)", arc_ints, lambda n: _nonempty(n, "belongs_to")),
            _linkage_row(_make_code_label("Architecture Interface", "arc_int"), "Used by components / architecture views (uses_back)", arc_ints, lambda n: _nonempty(n, "uses_back")),
            _linkage_row(_make_code_label("Architecture Interface", "arc_int"), "Fulfils requirement (fulfils)", arc_ints, lambda n: _nonempty(n, "fulfils")),
            _linkage_row(_make_code_label("Architecture Decision Record", "dec_rec"), "Affects architecture / requirements (affects)", dec_recs, lambda n: _nonempty(n, "affects")),
        ]
        return _build_table(
            ["Element Type", "Linkage Relation", "Total", "Linked", "Unlinked", "Linkage"],
            [24, 34, 10, 10, 10, 12],
            rows,
        )

    if section == "linkage-component":
        sw_need_impl = [s for s in sw_reqs if "needs_impl" in (s.get("tags") or ())]
        sw_need_utest = [s for s in sw_reqs if "needs_utest" in (s.get("tags") or ())]
        sw_need_itest = [s for s in sw_reqs if "needs_itest" in (s.get("tags") or ())]
        rows = [
            _linkage_row(_make_code_label("Software Module", "sw_mod"), "Aggregates internal components (consists_of)", sw_mods, lambda n: _nonempty(n, "consists_of")),
            _linkage_row(_make_code_label("Software Module", "sw_mod"), "Included in system architecture view (includes_back)", sw_mods, lambda n: _nonempty(n, "includes_back")),
            _linkage_row(_make_code_label("Component", "comp"), "Belongs to system feature (belongs_to)", comps, lambda n: _nonempty(n, "belongs_to")),
            _linkage_row(_make_code_label("Component", "comp"), "Assigned to parent software module (consists_of_back)", comps, lambda n: _nonempty(n, "consists_of_back")),
            _linkage_row(_make_code_label("Component", "comp"), "Satisfies software requirement (satisfied_by_back)", comps, lambda n: _nonempty(n, "satisfied_by_back")),
            _linkage_row(_make_code_label("Component", "comp"), "Implements or uses interface (implements / uses)", comps, lambda n: _nonempty(n, "implements") or _nonempty(n, "uses")),
            _linkage_row(_make_code_label("Component Architecture View", "comp_arc"), "Belongs to module or component (belongs_to)", comp_arcs, lambda n: _nonempty(n, "belongs_to")),
            _linkage_row(_make_code_label("Component Architecture View", "comp_arc"), "Fulfils software requirement (fulfils)", comp_arcs, lambda n: _nonempty(n, "fulfils")),
            _linkage_row(_make_code_label("Component Architecture View", "comp_arc"), "Uses architecture interface (uses)", comp_arcs, lambda n: _nonempty(n, "uses")),
            _linkage_row(_make_code_label("Software Requirement", "sw_req"), "Derived from system requirement (derived_from)", sw_reqs, lambda n: _nonempty(n, "derived_from")),
            _linkage_row(_make_code_label("Software Requirement", "sw_req"), "Allocated to component (satisfied_by)", sw_reqs, lambda n: _nonempty(n, "satisfied_by")),
            _linkage_row(_make_code_label("Software Requirement", "needs_impl"), "Implemented by code trace (implements_back)", sw_need_impl, lambda n: _nonempty(n, "implements_back")),
            _linkage_row(_make_code_label("Software Requirement", "needs_utest"), "Verified by unit test (TC__*_utest__*)", sw_need_utest, lambda n: _has_test_kind(n, "utest")),
            _linkage_row(_make_code_label("Software Requirement", "needs_itest"), "Verified by integration test (TC__*_itest__*)", sw_need_itest, lambda n: _has_test_kind(n, "itest")),
            _linkage_row(_make_code_label("Software Requirement", "all sw_req"), "Verified by any test case (fully_verifies_back / partially_verifies_back)", sw_reqs, _has_any_verifying_test),
            _linkage_row(_make_code_label("Hardware Component", "hw_comp"), "Belongs to system feature or parent assembly (belongs_to)", hw_comps, lambda n: _nonempty(n, "belongs_to")),
            _linkage_row(_make_code_label("Hardware Requirement", "hw_req"), "Derived from system requirement (derived_from)", hw_reqs, lambda n: _nonempty(n, "derived_from")),
            _linkage_row(_make_code_label("Hardware Requirement", "hw_req"), "Allocated to hardware component (satisfied_by)", hw_reqs, lambda n: _nonempty(n, "satisfied_by")),
            _linkage_row(_make_code_label("Hardware Requirement", "hw_req"), "Verified by assembly/design check (fully_verifies_back / partially_verifies_back)", hw_reqs, _has_any_verifying_test),
        ]
        return _build_table(
            ["Element Type", "Linkage Relation", "Total", "Linked", "Unlinked", "Linkage"],
            [24, 34, 10, 10, 10, 12],
            rows,
        )

    if section == "linkage-verification":
        unit_tcs = [t for t in tests if t.get("test_level") == "unit"]
        integ_tcs = [t for t in tests if t.get("test_level") == "integration"]
        sys_tcs = [t for t in tests if t.get("test_level") == "system"]
        manual_tcs = [t for t in tests if t.get("test_level") == "manual"]
        rows = [
            _linkage_row(_make_code_label("Code Implementation", "code_impl"), "Implements software requirement (implements)", impls, lambda n: _nonempty(n, "implements")),
            _linkage_row(_make_code_label("Unit Test Case", "unit"), "Verifies requirement (fully_verifies / partially_verifies)", unit_tcs, lambda n: _nonempty(n, "fully_verifies") or _nonempty(n, "partially_verifies")),
            _linkage_row(_make_code_label("Integration Test Case", "integration"), "Verifies requirement (fully_verifies / partially_verifies)", integ_tcs, lambda n: _nonempty(n, "fully_verifies") or _nonempty(n, "partially_verifies")),
            _linkage_row(_make_code_label("System E2E Test Case", "system"), "Verifies system requirement (fully_verifies / partially_verifies)", sys_tcs, lambda n: _nonempty(n, "fully_verifies") or _nonempty(n, "partially_verifies"), show_pct=bool(sys_tcs)),
            _linkage_row(_make_code_label("Manual / Bench Test Case", "manual"), "Verifies requirement (fully_verifies / partially_verifies)", manual_tcs, lambda n: _nonempty(n, "fully_verifies") or _nonempty(n, "partially_verifies")),
            _linkage_row(_make_code_label("Release Verification Report", "ver_report"), "Belongs to module / system architecture (belongs_to)", vreps, lambda n: _nonempty(n, "belongs_to"), show_pct=bool(vreps)),
        ]
        return _build_table(
            ["Element Type", "Linkage Relation", "Total", "Linked", "Unlinked", "Linkage"],
            [24, 34, 10, 10, 10, 12],
            rows,
        )

    if section == "components":
        rows = []
        tot_need_impl = 0
        tot_impl_cov = 0
        tot_req_ver = 0
        for short_name, repo_name, display_name in COMPONENT_REPOS:
            r_comps = [c for c in comps if c.get("repo") == repo_name]
            r_arcs = [a for a in comp_arcs if _belongs_to_component(a, short_name)]
            r_reqs = [r for r in sw_reqs if r.get("repo") == repo_name]
            r_impls = [i for i in impls if i.get("repo") == repo_name]
            r_need_impl = [r for r in r_reqs if "needs_impl" in (r.get("tags") or ())]
            r_impl_cov = sum(1 for r in r_need_impl if _nonempty(r, "implements_back"))
            r_req_ver = sum(1 for r in r_reqs if _has_any_verifying_test(r))

            tot_need_impl += len(r_need_impl)
            tot_impl_cov += r_impl_cov
            tot_req_ver += r_req_ver

            if r_need_impl:
                impl_str = _pct(r_impl_cov, len(r_need_impl))
                impl_cls = _pct_class(r_impl_cov, len(r_need_impl))
            else:
                impl_str = "n/a"
                impl_cls = "rd-muted"

            rows.append(
                (
                    [
                        _make_cell(_make_doc_link(app, fromdocname, f"_components/{short_name}/index", display_name)),
                        _make_cell(str(len(r_comps)), css_class="rd-num"),
                        _make_cell(str(len(r_arcs)), css_class="rd-num"),
                        _make_cell(str(len(r_reqs)), css_class="rd-num"),
                        _make_cell(str(len(r_impls)), css_class="rd-num"),
                        _make_cell(impl_str, css_class=f"rd-num {impl_cls}"),
                        _make_cell(_pct(r_req_ver, len(r_reqs)), css_class=f"rd-num {_pct_class(r_req_ver, len(r_reqs))}"),
                    ],
                    "",
                )
            )

        if hw_comps or hw_reqs:
            hw_ver = sum(1 for h in hw_reqs if _has_any_verifying_test(h))
            rows.append(
                (
                    [
                        _make_cell(_make_doc_link(app, fromdocname, "_components/hardware/index", "Hardware")),
                        _make_cell(str(len(hw_comps)), css_class="rd-num"),
                        _make_cell("0", css_class="rd-num"),
                        _make_cell(str(len(hw_reqs)), css_class="rd-num"),
                        _make_cell("0", css_class="rd-num"),
                        _make_cell("n/a", css_class="rd-num rd-muted"),
                        _make_cell(
                            _pct(hw_ver, len(hw_reqs)) if hw_ver else "n/a",
                            css_class=f"rd-num {_pct_class(hw_ver, len(hw_reqs), zero_is_muted=True)}",
                        ),
                    ],
                    "",
                )
            )

        rows.append(
            (
                [
                    _make_cell("Total (All Components)", bold=True),
                    _make_cell(str(len(comps) + len(hw_comps)), bold=True, css_class="rd-num"),
                    _make_cell(str(len(comp_arcs)), bold=True, css_class="rd-num"),
                    _make_cell(str(len(sw_reqs) + len(hw_reqs)), bold=True, css_class="rd-num"),
                    _make_cell(str(len(impls)), bold=True, css_class="rd-num"),
                    _make_cell(_pct(tot_impl_cov, tot_need_impl), bold=True, css_class=f"rd-num {_pct_class(tot_impl_cov, tot_need_impl)}"),
                    _make_cell(_pct(tot_req_ver, len(sw_reqs)), bold=True, css_class=f"rd-num {_pct_class(tot_req_ver, len(sw_reqs))}"),
                ],
                "rd-total-row",
            )
        )
        return _build_table(
            ["Component", "comp / hw_comp", "comp_arc", "sw_req / hw_req", "code_impl", "Impl Coverage", "SW Req Verification"],
            [22, 12, 10, 14, 10, 16, 16],
            rows,
        )

    # section == "test-status"
    rows = []
    tot_u = tot_i = tot_s = tot_m = tot_all = tot_pass = tot_fail = tot_skip = tot_nr = 0
    test_suites: list[tuple[str, str, str, str]] = [
        (sn, rn, dn, f"_components/{sn}/verification")
        for sn, rn, dn in COMPONENT_REPOS
    ] + [
        ("hardware", "aquariumcontrol-hardware", "Hardware", "_components/hardware/verification"),
        ("e2e", "aquariumcontrol-e2e", "System E2E", "system/test_plan"),
    ]

    for short_name, repo_name, display_name, target_doc in test_suites:
        r_tcs = [t for t in tests if t.get("repo") == repo_name]
        u = sum(1 for t in r_tcs if t.get("test_level") == "unit")
        i = sum(1 for t in r_tcs if t.get("test_level") == "integration")
        s = sum(1 for t in r_tcs if t.get("test_level") == "system")
        m = sum(1 for t in r_tcs if t.get("test_level") == "manual")
        p = sum(1 for t in r_tcs if t.get("result") == "passed")
        f = sum(1 for t in r_tcs if t.get("result") == "failed")
        sk = sum(1 for t in r_tcs if t.get("result") == "skipped")
        nr = sum(1 for t in r_tcs if t.get("result") in ("not_run", None, ""))

        tot_u += u
        tot_i += i
        tot_s += s
        tot_m += m
        tot_all += len(r_tcs)
        tot_pass += p
        tot_fail += f
        tot_skip += sk
        tot_nr += nr

        rate_cls = "rd-fail" if f > 0 else _pct_class(p, len(r_tcs), zero_is_muted=True)
        fail_cls = "rd-fail" if f > 0 else "rd-muted"
        rows.append(
            (
                [
                    _make_cell(_make_doc_link(app, fromdocname, target_doc, display_name)),
                    _make_cell(str(u), css_class="rd-num"),
                    _make_cell(str(i), css_class="rd-num"),
                    _make_cell(str(s), css_class="rd-num"),
                    _make_cell(str(m), css_class="rd-num"),
                    _make_cell(str(len(r_tcs)), css_class="rd-num"),
                    _make_cell(str(p), css_class="rd-num"),
                    _make_cell(str(f), css_class=f"rd-num {fail_cls}"),
                    _make_cell(str(sk), css_class="rd-num"),
                    _make_cell(str(nr), css_class="rd-num"),
                    _make_cell(_pct(p, len(r_tcs)), css_class=f"rd-num {rate_cls}"),
                ],
                "",
            )
        )

    tot_rate_cls = "rd-fail" if tot_fail > 0 else _pct_class(tot_pass, tot_all)
    tot_fail_cls = "rd-fail" if tot_fail > 0 else "rd-muted"
    rows.append(
        (
            [
                _make_cell("Total", bold=True),
                _make_cell(str(tot_u), bold=True, css_class="rd-num"),
                _make_cell(str(tot_i), bold=True, css_class="rd-num"),
                _make_cell(str(tot_s), bold=True, css_class="rd-num"),
                _make_cell(str(tot_m), bold=True, css_class="rd-num"),
                _make_cell(str(tot_all), bold=True, css_class="rd-num"),
                _make_cell(str(tot_pass), bold=True, css_class="rd-num"),
                _make_cell(str(tot_fail), bold=True, css_class=f"rd-num {tot_fail_cls}"),
                _make_cell(str(tot_skip), bold=True, css_class="rd-num"),
                _make_cell(str(tot_nr), bold=True, css_class="rd-num"),
                _make_cell(_pct(tot_pass, tot_all), bold=True, css_class=f"rd-num {tot_rate_cls}"),
            ],
            "rd-total-row",
        )
    )
    return _build_table(
        ["Component / Suite", "Unit", "Integ.", "System", "Manual", "Total", "Passed", "Failed", "Skipped", "Not Run", "Pass Rate"],
        [18, 7, 7, 8, 8, 8, 9, 8, 8, 9, 10],
        rows,
    )


def resolve_release_dashboard(app: Sphinx, doctree: nodes.document, fromdocname: str) -> None:
    """Replace ``release_dashboard_node`` placeholders using live Sphinx-Needs data."""
    placeholders = list(doctree.findall(release_dashboard_node))
    if not placeholders:
        return

    needs = list(SphinxNeedsData(app.env).get_needs_view().values())
    for node in placeholders:
        table = _render_section(app, fromdocname, node["section"], needs)
        node.replace_self(table)


def setup(app: Sphinx) -> dict[str, Any]:
    app.add_node(release_dashboard_node)
    app.add_directive("release-dashboard", ReleaseDashboardDirective)
    app.connect("doctree-resolved", resolve_release_dashboard, priority=600)
    return {
        "version": "1.0",
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
