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

"""Validate exported Sphinx-Needs JSON against metamodel/metamodel.yaml.

Checks performed:
  * ID and mandatory option regexes defined in ``metamodel/metamodel.yaml``
  * Mandatory links, target type constraints, and zero dead links
  * Prohibited-word rules (``title_check`` on authored needs, ``content_check`` on requirements)
  * Metamodel ``graph_checks`` (safety propagation, allocation, hazard mitigation, safety verification)
  * Concise traceability statistics summary printed to stdout
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

DOC_REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_METAMODEL = DOC_REPO_ROOT / "metamodel" / "metamodel.yaml"
DEFAULT_NEEDS_JSON = DOC_REPO_ROOT / "docs" / "_build" / "html" / "needs.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metamodel", type=Path, default=DEFAULT_METAMODEL)
    parser.add_argument("--needs-json", type=Path, default=DEFAULT_NEEDS_JSON)
    args = parser.parse_args()

    meta = yaml.safe_load(args.metamodel.read_text(encoding="utf-8"))
    raw_needs = json.loads(args.needs_json.read_text(encoding="utf-8"))
    needs: dict[str, dict] = raw_needs["versions"][raw_needs["current_version"]]["needs"]

    type_specs = meta.get("needs_types", {})
    base_mandatory = meta.get("needs_types_base_options", {}).get("mandatory_options", {})

    title_words = meta.get("prohibited_words_checks", {}).get("title_check", {}).get("title", [])
    content_words = meta.get("prohibited_words_checks", {}).get("content_check", {}).get("content", [])
    title_re = re.compile(r"\b(" + "|".join(re.escape(w) for w in title_words) + r")\b", re.I) if title_words else None
    content_re = re.compile(r"\b(" + "|".join(re.escape(w) for w in content_words) + r")\b", re.I) if content_words else None

    errors: list[str] = []
    warnings: list[str] = []

    for nid, n in sorted(needs.items()):
        ntype = n.get("type")
        spec = type_specs.get(ntype)
        if not spec:
            errors.append(f"{nid}: unknown need type '{ntype}'")
            continue

        # 1. Dead links
        if n.get("has_dead_links") or n.get("has_forbidden_dead_links"):
            errors.append(f"{nid}: contains dead link(s)")

        # 2. Mandatory options & regexes
        mandatory_opts = {**base_mandatory, **spec.get("mandatory_options", {})}
        for opt, pattern in mandatory_opts.items():
            val = n.get(opt)
            if val is None or val == "":
                errors.append(f"{nid} ({ntype}): missing mandatory option '{opt}'")
            elif not re.match(pattern, str(val)):
                errors.append(f"{nid} ({ntype}): option '{opt}'='{val}' fails regex /{pattern}/")

        # 3. Mandatory links & allowed target types
        for link_name, allowed_str in spec.get("mandatory_links", {}).items():
            targets = n.get(link_name) or []
            if not targets:
                errors.append(f"{nid} ({ntype}): missing mandatory link '{link_name}'")
            allowed_types = {t.strip() for t in allowed_str.split(",")}
            for t in targets:
                if t not in needs:
                    errors.append(f"{nid}: unresolved link {link_name} -> {t}")
                elif needs[t]["type"] not in allowed_types:
                    errors.append(
                        f"{nid}: link {link_name} -> {t} has type '{needs[t]['type']}', expected {sorted(allowed_types)}"
                    )

        for link_name, allowed_str in spec.get("optional_links", {}).items():
            targets = n.get(link_name) or []
            allowed_types = {t.strip() for t in allowed_str.split(",")}
            for t in targets:
                if t not in needs:
                    errors.append(f"{nid}: unresolved link {link_name} -> {t}")
                elif needs[t]["type"] not in allowed_types:
                    errors.append(
                        f"{nid}: link {link_name} -> {t} has type '{needs[t]['type']}', expected {sorted(allowed_types)}"
                    )

        # 4. Prohibited words (skip title_check on auto-extracted Rust symbol names)
        if title_re and ntype not in {"code_impl", "test_case"}:
            if title_re.search(n.get("title", "")):
                errors.append(f"{nid}: prohibited word in title '{n.get('title')}'")
        if content_re and ntype in {"sys_req", "sw_req", "hw_req"}:
            m = content_re.findall(n.get("content", ""))
            if m:
                errors.append(f"{nid}: prohibited word(s) {m} in requirement content")

        # 4b. Test case description completeness gate
        if ntype == "test_case" and not (n.get("content") or "").strip():
            loc = f" ({n.get('file')}:{n.get('line')})" if n.get("file") else ""
            errors.append(
                f"{nid}: test_case{loc} is missing a description "
                "(add an explanatory comment/docstring at the test implementation or RST body)"
            )

    # 5. Graph checks from metamodel.yaml
    for nid, n in sorted(needs.items()):
        ntype = n["type"]
        # aqua_check__safety_req_propagation / aqua_check__hw_safety_req_propagation (Error)
        if ntype in {"sw_req", "hw_req"} and n.get("safety") == "none":
            for parent_id in n.get("derived_from") or []:
                parent = needs.get(parent_id)
                if parent and parent.get("safety") not in (None, "none"):
                    check_name = (
                        "aqua_check__hw_safety_req_propagation"
                        if ntype == "hw_req"
                        else "aqua_check__safety_req_propagation"
                    )
                    errors.append(
                        f"[{check_name}] {nid} (safety=none) derived_from "
                        f"{parent_id} (safety={parent.get('safety')})"
                    )

        # aqua_check__hazard_mitigated (Warning)
        if ntype == "hazard" and n.get("status") == "valid":
            mit_ids = set(n.get("mitigates_back") or []) | set(n.get("mitigated_by") or [])
            mits = [needs[m] for m in mit_ids if m in needs]
            if not any(m.get("safety") not in (None, "none") for m in mits):
                warnings.append(
                    f"[aqua_check__hazard_mitigated] {nid} has no safety-relevant mitigating requirement"
                )

        # aqua_check__sys_req_allocated (Error)
        if ntype == "sys_req" and n.get("status") == "valid":
            feats = [needs[f] for f in (n.get("satisfied_by") or []) if f in needs]
            if not any(f.get("status") == "valid" for f in feats):
                errors.append(f"[aqua_check__sys_req_allocated] {nid} not allocated to a valid feat")

        # aqua_check__sw_req_allocated (Error)
        if ntype == "sw_req" and n.get("status") == "valid":
            comps = [needs[c] for c in (n.get("satisfied_by") or []) if c in needs]
            if not any(c.get("status") == "valid" for c in comps):
                errors.append(f"[aqua_check__sw_req_allocated] {nid} not allocated to a valid comp")

        # aqua_check__hw_req_allocated (Error)
        if ntype == "hw_req" and n.get("status") == "valid":
            hw_comps = [needs[c] for c in (n.get("satisfied_by") or []) if c in needs]
            if not any(c.get("status") == "valid" for c in hw_comps):
                errors.append(f"[aqua_check__hw_req_allocated] {nid} not allocated to a valid hw_comp")

        # aqua_check__safety_req_verified (Info/Warning)
        if ntype == "sw_req" and n.get("status") == "valid" and n.get("safety") not in (None, "none"):
            if not (n.get("fully_verifies_back") or []):
                warnings.append(f"[aqua_check__safety_req_verified] {nid} (safety={n.get('safety')}) has no verifying test")

    # 6. Traceability statistics summary
    hazards = [n for n in needs.values() if n["type"] == "hazard"]
    sys_reqs = [n for n in needs.values() if n["type"] == "sys_req"]
    sw_reqs = [n for n in needs.values() if n["type"] == "sw_req"]
    hw_comps = [n for n in needs.values() if n["type"] == "hw_comp"]
    hw_reqs = [n for n in needs.values() if n["type"] == "hw_req"]
    impls = [n for n in needs.values() if n["type"] == "code_impl"]
    all_tests = [n for n in needs.values() if n["type"] == "test_case"]
    tests_with_desc = sum(1 for t in all_tests if (t.get("content") or "").strip())
    utests = [t for t in all_tests if t.get("test_level") == "unit"]
    itests = [t for t in all_tests if t.get("test_level") == "integration"]
    stests = [t for t in all_tests if t.get("test_level") == "system"]
    mtests = [t for t in all_tests if t.get("test_level") == "manual"]

    def pct(num: int, den: int) -> str:
        return "n/a" if den == 0 else f"{num}/{den} ({num / den * 100:.1f}%)"

    haz_mit = sum(1 for h in hazards if (h.get("mitigates_back") or h.get("mitigated_by")))
    sys_cov = sum(1 for s in sys_reqs if s.get("derived_from_back"))
    sw_need_impl = [s for s in sw_reqs if "needs_impl" in (s.get("tags") or [])]
    sw_has_impl = sum(1 for s in sw_need_impl if s.get("implements_back"))
    sw_need_utest = [s for s in sw_reqs if "needs_utest" in (s.get("tags") or [])]
    sw_has_utest = sum(1 for s in sw_need_utest if any("utest" in t for t in (s.get("fully_verifies_back") or [])))
    sw_need_itest = [s for s in sw_reqs if "needs_itest" in (s.get("tags") or [])]
    sw_has_itest = sum(1 for s in sw_need_itest if any("itest" in t for t in (s.get("fully_verifies_back") or [])))

    print("=== Metamodel Validation & Traceability Summary ===")
    print(f"Total needs:         {len(needs)}")
    print(f"  hazard:            {len(hazards)} (mitigated: {pct(haz_mit, len(hazards))})")
    print(f"  sys_req:           {len(sys_reqs)} (derived to sw_req/hw_req: {pct(sys_cov, len(sys_reqs))})")
    print(f"  sw_req:            {len(sw_reqs)}")
    print(f"    impl coverage:   {pct(sw_has_impl, len(sw_need_impl))}")
    print(f"    utest coverage:  {pct(sw_has_utest, len(sw_need_utest))}")
    print(f"    itest coverage:  {pct(sw_has_itest, len(sw_need_itest))}")
    print(f"  hw_comp:           {len(hw_comps)}")
    print(f"  hw_req:            {len(hw_reqs)}")
    print(f"  code_impl:         {len(impls)}")
    print(f"  test_case (unit):  {len(utests)}")
    print(f"  test_case (integ): {len(itests)}")
    print(f"  test_case (sys):   {len(stests)}")
    print(f"  test_case (man):   {len(mtests)}")
    print(f"    descriptions:    {pct(tests_with_desc, len(all_tests))}")
    print(f"Warnings: {len(warnings)} | Errors: {len(errors)}")
    for w in warnings:
        print(f"  WARN: {w}")
    for e in errors:
        print(f"  ERROR: {e}", file=sys.stderr)

    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
