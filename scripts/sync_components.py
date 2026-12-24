#!/usr/bin/env python3
"""Synchronize component-repo docs and extract Rust code/test traces (Option B).

Option B architecture ("Central Sphinx Build over Distributed Component Docs"):
  * Component repositories (starting with ``aquariumcontrol-core``) keep their
    ``sw_req`` and ``comp`` definitions as plain Sphinx-Needs RST files under
    ``<repo>/docs/`` without needing Python or Sphinx installed locally.
  * This script copies each component repository's ``docs/`` into the gitignored
    staging directory ``aquariumcontrol-doc/docs/_components/<component>/``.
  * It scans Rust sources (``src/**/*.rs``) and tests (``tests/**/*.rs``) for
    both native Sphinx-Needs tags (``[impl->SW_REQ__...]``,
    ``[utest->SW_REQ__...]``, ``[itest->SW_REQ__...]``) and legacy OpenFastTrace
    tags (``[impl->swreq~...~N]``, ``[utest->swreq~...~N]``,
    ``[itest->swreq~...~N]``), resolving legacy IDs via ``:legacy_id:`` fields
    in ``docs/requirements/*.rst``.
  * It emits ``generated_traces.rst`` containing ``code_impl`` (``IMPL__*``) and
    ``test_case`` (``TC__*``) needs, optionally enriched with pass/fail results
    from a JUnit XML file (e.g. from ``cargo nextest``).
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path

DOC_REPO_ROOT = Path(__file__).resolve().parent.parent
STAGING_ROOT = DOC_REPO_ROOT / "docs" / "_components"

# Match both new Sphinx-Needs IDs and legacy OpenFastTrace IDs in Rust comments
TRACE_TAG_RE = re.compile(
    r"\[(impl|utest|itest)->(SW_REQ__[a-z0-9_]+__[a-z0-9_]+|swreq~[a-z0-9_]+~\d+)\]"
)

RUST_ITEM_RE = re.compile(
    r"^\s*(?:pub(?:\([^)]*\))?\s+)?"
    r"(?:async\s+)?(?:unsafe\s+)?(?:const\s+)?"
    r"(?:(fn|struct|enum|trait|impl|mod)\s+([A-Za-z0-9_]+)|(macro_rules!)\s+([A-Za-z0-9_]+))"
)


@dataclass
class TraceEntry:
    kind: str  # "impl" | "utest" | "itest"
    rel_file: str
    line: int
    symbol: str
    targets: list[str] = field(default_factory=list)
    legacy_targets: list[str] = field(default_factory=list)


def sanitize_ident(text: str) -> str:
    """Convert a file/symbol fragment into a lowercase single-underscore identifier."""
    s = re.sub(r"[^a-zA-Z0-9]+", "_", text.lower()).strip("_")
    s = re.sub(r"_+", "_", s)
    return s or "item"


def parse_sw_req_legacy_map(req_dir: Path) -> tuple[dict[str, str], set[str]]:
    """Read ``:id:`` and ``:legacy_id:`` pairs from ``docs/requirements/*.rst``."""
    legacy_to_sw: dict[str, str] = {}
    valid_sw_ids: set[str] = set()

    if not req_dir.exists():
        return legacy_to_sw, valid_sw_ids

    for rst_file in sorted(req_dir.glob("*.rst")):
        text = rst_file.read_text(encoding="utf-8")
        blocks = re.split(r"(?m)(?=^\.\. sw_req::)", text)
        for blk in blocks:
            if not blk.startswith(".. sw_req::"):
                continue
            m_id = re.search(r"^\s*:id:\s*(\S+)", blk, re.M)
            if not m_id:
                continue
            sw_id = m_id.group(1)
            valid_sw_ids.add(sw_id)
            m_leg = re.search(r"^\s*:legacy_id:\s*(\S+)", blk, re.M)
            if m_leg:
                legacy_to_sw[m_leg.group(1)] = sw_id

    return legacy_to_sw, valid_sw_ids


def resolve_rust_symbol(lines: list[str], tag_idx: int) -> tuple[str, int]:
    """Resolve the Rust function/macro/item associated with a trace comment."""
    # 1. Look forward across comments, attributes, and blank lines for an item declaration
    for j in range(tag_idx + 1, min(len(lines), tag_idx + 18)):
        stripped = lines[j].strip()
        if (
            not stripped
            or stripped.startswith("//")
            or stripped.startswith("#[")
            or stripped.startswith("/*")
            or stripped.startswith("*")
        ):
            continue
        m = RUST_ITEM_RE.match(lines[j])
        if m:
            sym = m.group(2) or m.group(4)
            return sym, j + 1
        break

    # 2. Otherwise look backward for an enclosing function or macro
    for j in range(tag_idx - 1, -1, -1):
        m = RUST_ITEM_RE.match(lines[j])
        if m and (m.group(1) == "fn" or m.group(3) == "macro_rules!"):
            sym = m.group(2) or m.group(4)
            return sym, j + 1

    # 3. Fallback to any enclosing item
    for j in range(tag_idx - 1, -1, -1):
        m = RUST_ITEM_RE.match(lines[j])
        if m:
            sym = m.group(2) or m.group(4)
            return sym, j + 1

    return "module_scope", tag_idx + 1


def load_junit_results(junit_path: Path | None) -> dict[str, tuple[str, str]]:
    """Parse optional JUnit XML test results keyed by test function name."""
    results: dict[str, tuple[str, str]] = {}
    if not junit_path or not junit_path.exists():
        return results

    tree = ET.parse(junit_path)
    root = tree.getroot()
    for tc in root.iter("testcase"):
        name = tc.attrib.get("name", "")
        short_name = name.split("::")[-1]
        if tc.find("failure") is not None or tc.find("error") is not None:
            node = tc.find("failure") if tc.find("failure") is not None else tc.find("error")
            msg = (node.attrib.get("message", "") if node is not None else "").strip()
            status = ("failed", msg)
        elif tc.find("skipped") is not None:
            node = tc.find("skipped")
            msg = (node.attrib.get("message", "") if node is not None else "").strip()
            status = ("skipped", msg)
        else:
            status = ("passed", "")
        results[short_name] = status
        results[name] = status
    return results


def scan_rust_traces(
    core_dir: Path,
    legacy_to_sw: dict[str, str],
    valid_sw_ids: set[str],
) -> tuple[list[TraceEntry], list[str]]:
    """Scan ``src/`` and ``tests/`` in ``aquariumcontrol-core`` for trace tags."""
    grouped: OrderedDict[tuple[str, str, int, str], TraceEntry] = OrderedDict()
    unresolved: list[str] = []

    for sub in ("src", "tests"):
        sub_path = core_dir / sub
        if not sub_path.exists():
            continue
        for rs_file in sorted(sub_path.rglob("*.rs")):
            rel_file = rs_file.relative_to(core_dir).as_posix()
            lines = rs_file.read_text(encoding="utf-8", errors="ignore").splitlines()
            for idx, line in enumerate(lines):
                for m in TRACE_TAG_RE.finditer(line):
                    kind, raw_target = m.groups()
                    if raw_target.startswith("SW_REQ__"):
                        if raw_target not in valid_sw_ids:
                            unresolved.append(f"{rel_file}:{idx + 1}: unknown {raw_target}")
                            continue
                        sw_id = raw_target
                        leg = None
                    else:
                        sw_id = legacy_to_sw.get(raw_target)
                        if not sw_id:
                            unresolved.append(f"{rel_file}:{idx + 1}: unmapped legacy {raw_target}")
                            continue
                        leg = raw_target

                    symbol, decl_line = resolve_rust_symbol(lines, idx)
                    key = (kind, rel_file, decl_line, symbol)
                    if key not in grouped:
                        grouped[key] = TraceEntry(
                            kind=kind,
                            rel_file=rel_file,
                            line=decl_line,
                            symbol=symbol,
                        )
                    entry = grouped[key]
                    if sw_id not in entry.targets:
                        entry.targets.append(sw_id)
                    if leg and leg not in entry.legacy_targets:
                        entry.legacy_targets.append(leg)

    return list(grouped.values()), unresolved


def render_generated_traces_rst(
    entries: list[TraceEntry],
    junit_results: dict[str, tuple[str, str]],
    github_ref: str,
) -> tuple[str, dict[str, int]]:
    """Render ``code_impl`` and ``test_case`` needs into an RST file."""
    github_base = f"https://github.com/aquariumcontrol/aquariumcontrol-core/blob/{github_ref}"

    impls = [e for e in entries if e.kind == "impl"]
    utests = [e for e in entries if e.kind == "utest"]
    itests = [e for e in entries if e.kind == "itest"]

    used_ids: set[str] = set()

    def make_unique_id(prefix: str, rel_file: str, symbol: str, line: int) -> str:
        stem = sanitize_ident(Path(rel_file).with_suffix("").as_posix())
        # Drop leading src_ or tests_ for readability
        for drop in ("src_", "tests_"):
            if stem.startswith(drop):
                stem = stem[len(drop):]
        sym_clean = sanitize_ident(symbol)
        # Avoid repeating identical stem/symbol fragments
        body = sym_clean if sym_clean.startswith(stem) else f"{stem}_{sym_clean}"
        cand = f"{prefix}{body}"
        if cand in used_ids:
            cand = f"{cand}_l{line}"
        used_ids.add(cand)
        return cand

    lines: list[str] = [
        "============================================",
        "Auto-Extracted Rust Implementation & Tests",
        "============================================",
        "",
        "This page is **automatically generated** by ``scripts/sync_components.py`` from",
        "source and test annotations inside ``aquariumcontrol-core`` (``src/`` and",
        "``tests/``). Do not edit manually.",
        "",
        f"* **Implementation traces (``code_impl``):** {len(impls)}",
        f"* **Unit tests (``test_case``, ``unit``):** {len(utests)}",
        f"* **Integration tests (``test_case``, ``integration``):** {len(itests)}",
        "",
        "Implementation Traces (``IMPL__``)",
        "==================================",
        "",
    ]

    for e in impls:
        nid = make_unique_id("IMPL__core__", e.rel_file, e.symbol, e.line)
        url = f"{github_base}/{e.rel_file}#L{e.line}"
        lines.extend([
            f".. code_impl:: {e.symbol} ({e.rel_file}:{e.line})",
            f"   :id: {nid}",
            f"   :repo: aquariumcontrol-core",
            f"   :language: rust",
            f"   :file: {e.rel_file}",
            f"   :line: {e.line}",
            f"   :symbol: {e.symbol}",
            f"   :source_code_link: {url}",
            f"   :implements: {', '.join(e.targets)}",
            f"   :version: 1",
            f"   :collapse: true",
            "",
        ])

    lines.extend([
        "Unit Tests (``TC__core_utest__``)",
        "=================================",
        "",
    ])

    for e in utests:
        nid = make_unique_id("TC__core_utest__", e.rel_file, e.symbol, e.line)
        url = f"{github_base}/{e.rel_file}#L{e.line}"
        res_status, res_text = junit_results.get(e.symbol, ("not_run", ""))
        lines.extend([
            f".. test_case:: {e.symbol}",
            f"   :id: {nid}",
            f"   :repo: aquariumcontrol-core",
            f"   :test_level: unit",
            f"   :framework: cargo_test",
            f"   :name: {e.symbol}",
            f"   :file: {e.rel_file}",
            f"   :line: {e.line}",
            f"   :result: {res_status}",
            f"   :testlink: {url}",
            f"   :fully_verifies: {', '.join(e.targets)}",
            f"   :tags: core_utest",
            f"   :version: 1",
            f"   :collapse: true",
        ])
        if res_text:
            clean_msg = " ".join(res_text.splitlines())[:200]
            lines.append(f"   :result_text: {clean_msg}")
        lines.append("")

    lines.extend([
        "Integration Tests (``TC__core_itest__``)",
        "========================================",
        "",
    ])

    for e in itests:
        nid = make_unique_id("TC__core_itest__", e.rel_file, e.symbol, e.line)
        url = f"{github_base}/{e.rel_file}#L{e.line}"
        res_status, res_text = junit_results.get(e.symbol, ("not_run", ""))
        lines.extend([
            f".. test_case:: {e.symbol}",
            f"   :id: {nid}",
            f"   :repo: aquariumcontrol-core",
            f"   :test_level: integration",
            f"   :framework: cargo_test",
            f"   :name: {e.symbol}",
            f"   :file: {e.rel_file}",
            f"   :line: {e.line}",
            f"   :result: {res_status}",
            f"   :testlink: {url}",
            f"   :fully_verifies: {', '.join(e.targets)}",
            f"   :tags: core_itest",
            f"   :version: 1",
            f"   :collapse: true",
        ])
        if res_text:
            clean_msg = " ".join(res_text.splitlines())[:200]
            lines.append(f"   :result_text: {clean_msg}")
        lines.append("")

    counts = {
        "impl": len(impls),
        "utest": len(utests),
        "itest": len(itests),
    }
    return "\n".join(lines), counts


def write_missing_core_placeholder(core_stage: Path, expected_path: Path) -> None:
    """Create a minimal placeholder when aquariumcontrol-core is not checked out."""
    core_stage.mkdir(parents=True, exist_ok=True)
    (core_stage / "index.rst").write_text(
        "=========================\n"
        "aquariumcontrol-core Docs\n"
        "=========================\n\n"
        ".. note::\n\n"
        f"   ``aquariumcontrol-core`` was not found at ``{expected_path}`` during this build.\n"
        "   Check out ``aquariumcontrol-core`` alongside ``aquariumcontrol-doc`` (or set\n"
        "   ``AQUARIUMCONTROL_CORE_DIR``) and run ``make html`` to include component\n"
        "   requirements and Rust code/test traceability.\n",
        encoding="utf-8",
    )


def main() -> int:
    default_core = os.environ.get(
        "AQUARIUMCONTROL_CORE_DIR",
        str((DOC_REPO_ROOT.parent / "aquariumcontrol-core").resolve()),
    )
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--core-dir",
        type=Path,
        default=Path(default_core),
        help="Path to local aquariumcontrol-core checkout (default: ../aquariumcontrol-core)",
    )
    parser.add_argument(
        "--junit-xml",
        type=Path,
        default=None,
        help="Optional JUnit XML test report (e.g. from cargo nextest) to populate test results",
    )
    parser.add_argument(
        "--github-ref",
        default="main",
        help="Git ref used in generated GitHub source/test permalinks (default: main)",
    )
    parser.add_argument(
        "--allow-missing",
        action="store_true",
        help="Generate placeholder page instead of failing when component repo is absent",
    )
    args = parser.parse_args()

    core_dir: Path = args.core_dir.resolve()
    core_stage = STAGING_ROOT / "core"

    if core_stage.exists():
        shutil.rmtree(core_stage)

    core_docs_src = core_dir / "docs"
    if not core_docs_src.exists():
        if args.allow_missing:
            print(f"[sync_components] WARNING: {core_docs_src} not found; writing placeholder.")
            write_missing_core_placeholder(core_stage, core_dir)
            return 0
        print(f"[sync_components] ERROR: {core_docs_src} does not exist.", file=sys.stderr)
        return 1

    shutil.copytree(core_docs_src, core_stage)

    legacy_to_sw, valid_sw_ids = parse_sw_req_legacy_map(core_stage / "requirements")
    entries, unresolved = scan_rust_traces(core_dir, legacy_to_sw, valid_sw_ids)
    junit_results = load_junit_results(args.junit_xml)

    traces_rst, counts = render_generated_traces_rst(entries, junit_results, args.github_ref)
    (core_stage / "generated_traces.rst").write_text(traces_rst, encoding="utf-8")

    print(
        f"[sync_components] Synced aquariumcontrol-core: "
        f"{len(valid_sw_ids)} sw_req, "
        f"{counts['impl']} code_impl, "
        f"{counts['utest']} unit test_case, "
        f"{counts['itest']} integration test_case"
    )
    if unresolved:
        print(f"[sync_components] ERROR: {len(unresolved)} unresolved Rust trace tags:", file=sys.stderr)
        for item in unresolved[:20]:
            print(f"  - {item}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
