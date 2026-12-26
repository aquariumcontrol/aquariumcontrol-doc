#!/usr/bin/env python3
"""Synchronize component-repo docs and extract Rust code/test traces (Option B).

Option B architecture ("Central Sphinx Build over Distributed Component Docs"):
  * Component repositories (``aquariumcontrol-core``,
    ``aquariumcontrol-relayactuator``, etc.) keep their ``sw_req``, ``sw_mod``,
    ``comp``, and manual ``test_case`` definitions as plain Sphinx-Needs RST
    files under ``<repo>/docs/`` without needing Python or Sphinx installed
    locally.
  * This script copies each component repository's ``docs/`` into the gitignored
    staging directory ``aquariumcontrol-doc/docs/_components/<component>/``.
  * It scans Rust sources/tests (``aquariumcontrol-core``), C++/Arduino
    sources (``aquariumcontrol-relayactuator``), PHP sources + Hurl tests
    (``aquariumcontrol-api``), HTML/JavaScript sources
    (``aquariumcontrol-website``), Kotlin/KMP sources + JUnit tests
    (``aquariumcontrol-android``), and Swift sources + XCTest suites
    (``aquariumcontrol-ios``) for Sphinx-Needs trace tags
    (``[impl->SW_REQ__...]``, ``[utest->SW_REQ__...]``,
    ``[itest->SW_REQ__...]``) and rejects any unknown or legacy ``swreq~`` tags.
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

# Native Sphinx-Needs trace tags in Rust comments
TRACE_TAG_RE = re.compile(
    r"\[(impl|utest|itest)->(SW_REQ__[a-z0-9_]+__[a-z0-9_]+)\]"
)

# Guard against accidental reintroduction of retired OpenFastTrace tags
LEGACY_TAG_RE = re.compile(r"\b(?:swreq|sysreq)~[a-z0-9_]+")

RUST_ITEM_RE = re.compile(
    r"^\s*(?:pub(?:\([^)]*\))?\s+)?"
    r"(?:async\s+)?(?:unsafe\s+)?(?:const\s+)?"
    r"(?:(fn|struct|enum|trait|impl|mod)\s+([A-Za-z0-9_]+)|(macro_rules!)\s+([A-Za-z0-9_]+))"
)

CPP_FUNC_RE = re.compile(
    r"^\s*(?:(?:static|inline|const|unsigned|signed|volatile)\s+)*"
    r"(?:void|bool|char|int|long|short|float|double|uint8_t|uint16_t|uint32_t|int8_t|int16_t|int32_t|size_t)\s*\*?\s*"
    r"([A-Za-z_][A-Za-z0-9_]*)\s*\("
)

PHP_FUNC_RE = re.compile(r"^\s*function\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(")
PHP_CASE_RE = re.compile(r"^\s*case\s+['\"]([A-Za-z0-9_]+)['\"]\s*:")
PHP_DEFAULT_RE = re.compile(r"^\s*default\s*:")

JS_FUNC_RE = re.compile(
    r"^\s*(?:(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*(?:async\s*)?\(|"
    r"(?:async\s+)?function\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*\()"
)

KOTLIN_ITEM_RE = re.compile(
    r"^\s*(?:@[A-Za-z0-9_]+(?:\([^)]*\))?\s+)*"
    r"(?:(?:public|internal|private|protected|open|abstract|sealed|data|value|enum|annotation|expect|actual|suspend|override|inline)\s+)*"
    r"(?:class|interface|object|fun)\s+([A-Za-z_][A-Za-z0-9_]*)\b"
)

SWIFT_ITEM_RE = re.compile(
    r"^\s*(?:@[A-Za-z0-9_]+(?:\([^)]*\))?\s+)*"
    r"(?:(?:public|internal|private|fileprivate|open|final|static|override|nonisolated)\s+)*"
    r"(?:class|struct|enum|actor|protocol|func)\s+([A-Za-z_][A-Za-z0-9_]*)\b"
)

PYTHON_FUNC_RE = re.compile(r"^\s*(?:async\s+)?def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(")


@dataclass
class TraceEntry:
    kind: str  # "impl" | "utest" | "itest"
    rel_file: str
    line: int
    symbol: str
    targets: list[str] = field(default_factory=list)


def sanitize_ident(text: str) -> str:
    """Convert a file/symbol fragment into a lowercase single-underscore identifier."""
    s = re.sub(r"[^a-zA-Z0-9]+", "_", text.lower()).strip("_")
    s = re.sub(r"_+", "_", s)
    return s or "item"


def parse_valid_sw_req_ids(req_dir: Path) -> set[str]:
    """Read all ``sw_req`` ``:id:`` values from ``docs/requirements/*.rst``."""
    valid_sw_ids: set[str] = set()
    if not req_dir.exists():
        return valid_sw_ids

    for rst_file in sorted(req_dir.glob("*.rst")):
        text = rst_file.read_text(encoding="utf-8")
        blocks = re.split(r"(?m)(?=^\.\. sw_req::)", text)
        for blk in blocks:
            if not blk.startswith(".. sw_req::"):
                continue
            m_id = re.search(r"^\s*:id:\s*(\S+)", blk, re.M)
            if m_id:
                valid_sw_ids.add(m_id.group(1))

    return valid_sw_ids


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


def resolve_cpp_symbol(lines: list[str], tag_idx: int) -> tuple[str, int]:
    """Resolve the C/C++/Arduino function associated with a trace comment."""
    # 1. Look forward across comments and blank lines for a function definition
    for j in range(tag_idx + 1, min(len(lines), tag_idx + 10)):
        stripped = lines[j].strip()
        if not stripped or stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*"):
            continue
        m = CPP_FUNC_RE.match(lines[j])
        if m:
            return m.group(1), j + 1
        break

    # 2. Otherwise look backward for the enclosing function definition
    for j in range(tag_idx - 1, -1, -1):
        m = CPP_FUNC_RE.match(lines[j])
        if m:
            return m.group(1), j + 1

    return "file_scope", tag_idx + 1


def resolve_js_symbol(lines: list[str], tag_idx: int) -> tuple[str, int]:
    """Resolve the JavaScript function or const arrow handler for a trace comment."""
    for j in range(tag_idx + 1, min(len(lines), tag_idx + 10)):
        stripped = lines[j].strip()
        if not stripped or stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*"):
            continue
        m = JS_FUNC_RE.match(lines[j])
        if m:
            return (m.group(1) or m.group(2)), j + 1
        break

    for j in range(tag_idx - 1, -1, -1):
        m = JS_FUNC_RE.match(lines[j])
        if m:
            return (m.group(1) or m.group(2)), j + 1

    return "script_scope", tag_idx + 1


def scan_html_js_traces(
    repo_dir: Path,
    valid_sw_ids: set[str],
) -> tuple[list[TraceEntry], list[str]]:
    """Scan ``*.html`` and ``*.js`` files for JS implementation trace tags."""
    grouped: OrderedDict[tuple[str, str, int, str], TraceEntry] = OrderedDict()
    errors: list[str] = []

    src_files = sorted(
        p
        for ext in ("*.html", "*.js")
        for p in repo_dir.rglob(ext)
        if ".git" not in p.parts and "docs" not in p.parts
    )
    for src_file in src_files:
        rel_file = src_file.relative_to(repo_dir).as_posix()
        lines = src_file.read_text(encoding="utf-8", errors="ignore").splitlines()
        for idx, line in enumerate(lines):
            if LEGACY_TAG_RE.search(line):
                errors.append(f"{rel_file}:{idx + 1}: retired OpenFastTrace tag found ({line.strip()})")
            for m in TRACE_TAG_RE.finditer(line):
                kind, sw_id = m.groups()
                if sw_id not in valid_sw_ids:
                    errors.append(f"{rel_file}:{idx + 1}: unknown {sw_id}")
                    continue

                symbol, decl_line = resolve_js_symbol(lines, idx)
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

    return list(grouped.values()), errors


def resolve_php_symbol(lines: list[str], tag_idx: int) -> tuple[str, int]:
    """Resolve the PHP function, switch action case, or top-level guard for a trace comment."""
    # 1. Look forward across comments and blank lines
    for j in range(tag_idx + 1, min(len(lines), tag_idx + 10)):
        stripped = lines[j].strip()
        if not stripped or stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*"):
            continue
        m_case = PHP_CASE_RE.match(lines[j])
        if m_case:
            return m_case.group(1), j + 1
        if PHP_DEFAULT_RE.match(lines[j]):
            return "default_action", j + 1
        m_func = PHP_FUNC_RE.match(lines[j])
        if m_func:
            return m_func.group(1), j + 1
        if "REQUEST_METHOD" in stripped and "OPTIONS" in stripped:
            return "cors_preflight", j + 1
        if "PHP_AUTH_USER" in stripped:
            return "basic_auth", j + 1
        return "top_level", j + 1

    # 2. Otherwise look backward for an enclosing function or switch case
    for j in range(tag_idx - 1, -1, -1):
        m_func = PHP_FUNC_RE.match(lines[j])
        if m_func:
            return m_func.group(1), j + 1
        m_case = PHP_CASE_RE.match(lines[j])
        if m_case:
            return m_case.group(1), j + 1

    return "file_scope", tag_idx + 1


def resolve_js_symbol(lines: list[str], tag_idx: int) -> tuple[str, int]:
    """Resolve the JavaScript function or const arrow handler for a trace comment."""
    for j in range(tag_idx + 1, min(len(lines), tag_idx + 10)):
        stripped = lines[j].strip()
        if not stripped or stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*"):
            continue
        m = JS_FUNC_RE.match(lines[j])
        if m:
            return (m.group(1) or m.group(2)), j + 1
        break

    for j in range(tag_idx - 1, -1, -1):
        m = JS_FUNC_RE.match(lines[j])
        if m:
            return (m.group(1) or m.group(2)), j + 1

    return "script_scope", tag_idx + 1


def scan_html_js_traces(
    repo_dir: Path,
    valid_sw_ids: set[str],
) -> tuple[list[TraceEntry], list[str]]:
    """Scan ``*.html`` and ``*.js`` files for JS implementation trace tags."""
    grouped: OrderedDict[tuple[str, str, int, str], TraceEntry] = OrderedDict()
    errors: list[str] = []

    src_files = sorted(
        p
        for ext in ("*.html", "*.js")
        for p in repo_dir.rglob(ext)
        if ".git" not in p.parts and "docs" not in p.parts
    )
    for src_file in src_files:
        rel_file = src_file.relative_to(repo_dir).as_posix()
        lines = src_file.read_text(encoding="utf-8", errors="ignore").splitlines()
        for idx, line in enumerate(lines):
            if LEGACY_TAG_RE.search(line):
                errors.append(f"{rel_file}:{idx + 1}: retired OpenFastTrace tag found ({line.strip()})")
            for m in TRACE_TAG_RE.finditer(line):
                kind, sw_id = m.groups()
                if sw_id not in valid_sw_ids:
                    errors.append(f"{rel_file}:{idx + 1}: unknown {sw_id}")
                    continue

                symbol, decl_line = resolve_js_symbol(lines, idx)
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

    return list(grouped.values()), errors


def load_junit_results(junit_path: Path | None) -> dict[str, tuple[str, str]]:
    """Parse optional JUnit XML test results keyed by test function name."""
    results: dict[str, tuple[str, str]] = {}
    if not junit_path or not junit_path.exists():
        return results

    tree = ET.parse(junit_path)
    root = tree.getroot()
    for tc in root.iter("testcase"):
        name = tc.attrib.get("name", "")
        tc_id = tc.attrib.get("id", "")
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
        for key in (short_name, name, tc_id, Path(name).name if name else "", Path(tc_id).name if tc_id else ""):
            if key:
                results[key] = status
    return results


def scan_rust_traces(
    core_dir: Path,
    valid_sw_ids: set[str],
) -> tuple[list[TraceEntry], list[str]]:
    """Scan ``src/`` and ``tests/`` in ``aquariumcontrol-core`` for trace tags."""
    grouped: OrderedDict[tuple[str, str, int, str], TraceEntry] = OrderedDict()
    errors: list[str] = []

    for sub in ("src", "tests"):
        sub_path = core_dir / sub
        if not sub_path.exists():
            continue
        for rs_file in sorted(sub_path.rglob("*.rs")):
            rel_file = rs_file.relative_to(core_dir).as_posix()
            lines = rs_file.read_text(encoding="utf-8", errors="ignore").splitlines()
            for idx, line in enumerate(lines):
                if LEGACY_TAG_RE.search(line):
                    errors.append(f"{rel_file}:{idx + 1}: retired OpenFastTrace tag found ({line.strip()})")
                for m in TRACE_TAG_RE.finditer(line):
                    kind, sw_id = m.groups()
                    if sw_id not in valid_sw_ids:
                        errors.append(f"{rel_file}:{idx + 1}: unknown {sw_id}")
                        continue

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

    return list(grouped.values()), errors


def scan_cpp_traces(
    repo_dir: Path,
    valid_sw_ids: set[str],
) -> tuple[list[TraceEntry], list[str]]:
    """Scan C++/Arduino files (``*.ino``, ``*.cpp``, ``*.h``) for trace tags."""
    grouped: OrderedDict[tuple[str, str, int, str], TraceEntry] = OrderedDict()
    errors: list[str] = []

    src_files = sorted(
        p
        for ext in ("*.ino", "*.cpp", "*.h")
        for p in repo_dir.rglob(ext)
        if ".git" not in p.parts and "docs" not in p.parts
    )
    for src_file in src_files:
        rel_file = src_file.relative_to(repo_dir).as_posix()
        lines = src_file.read_text(encoding="utf-8", errors="ignore").splitlines()
        for idx, line in enumerate(lines):
            if LEGACY_TAG_RE.search(line):
                errors.append(f"{rel_file}:{idx + 1}: retired OpenFastTrace tag found ({line.strip()})")
            for m in TRACE_TAG_RE.finditer(line):
                kind, sw_id = m.groups()
                if sw_id not in valid_sw_ids:
                    errors.append(f"{rel_file}:{idx + 1}: unknown {sw_id}")
                    continue

                symbol, decl_line = resolve_cpp_symbol(lines, idx)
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

    return list(grouped.values()), errors


def scan_php_traces(
    repo_dir: Path,
    valid_sw_ids: set[str],
) -> tuple[list[TraceEntry], list[str]]:
    """Scan production PHP files (excluding ``test*.php``) for trace tags."""
    grouped: OrderedDict[tuple[str, str, int, str], TraceEntry] = OrderedDict()
    errors: list[str] = []

    src_files = sorted(
        p
        for p in repo_dir.rglob("*.php")
        if ".git" not in p.parts
        and "docs" not in p.parts
        and not p.name.startswith("test")
    )
    for src_file in src_files:
        rel_file = src_file.relative_to(repo_dir).as_posix()
        lines = src_file.read_text(encoding="utf-8", errors="ignore").splitlines()
        for idx, line in enumerate(lines):
            if LEGACY_TAG_RE.search(line):
                errors.append(f"{rel_file}:{idx + 1}: retired OpenFastTrace tag found ({line.strip()})")
            for m in TRACE_TAG_RE.finditer(line):
                kind, sw_id = m.groups()
                if sw_id not in valid_sw_ids:
                    errors.append(f"{rel_file}:{idx + 1}: unknown {sw_id}")
                    continue

                symbol, decl_line = resolve_php_symbol(lines, idx)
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

    return list(grouped.values()), errors


def resolve_kotlin_symbol(lines: list[str], tag_idx: int) -> tuple[str, int]:
    """Resolve the Kotlin class, interface, object, or function for a trace comment."""
    for j in range(tag_idx + 1, min(len(lines), tag_idx + 18)):
        stripped = lines[j].strip()
        if (
            not stripped
            or stripped.startswith("//")
            or stripped.startswith("/*")
            or stripped.startswith("*")
            or (stripped.startswith("@") and not KOTLIN_ITEM_RE.match(lines[j]))
        ):
            continue
        m = KOTLIN_ITEM_RE.match(lines[j])
        if m:
            return m.group(1), j + 1
        break

    for j in range(tag_idx - 1, -1, -1):
        m = KOTLIN_ITEM_RE.match(lines[j])
        if m:
            return m.group(1), j + 1

    return "file_scope", tag_idx + 1


def scan_kotlin_traces(
    repo_dir: Path,
    valid_sw_ids: set[str],
) -> tuple[list[TraceEntry], list[str]]:
    """Scan Kotlin source and JUnit test files across Gradle modules."""
    grouped: OrderedDict[tuple[str, str, int, str], TraceEntry] = OrderedDict()
    errors: list[str] = []

    skip_parts = {".git", ".gradle", ".kotlin", ".idea", "build", "docs"}
    src_files = sorted(
        p
        for p in repo_dir.rglob("*.kt")
        if not (skip_parts & set(p.parts))
    )
    for src_file in src_files:
        rel_file = src_file.relative_to(repo_dir).as_posix()
        lines = src_file.read_text(encoding="utf-8", errors="ignore").splitlines()
        for idx, line in enumerate(lines):
            if LEGACY_TAG_RE.search(line):
                errors.append(f"{rel_file}:{idx + 1}: retired OpenFastTrace tag found ({line.strip()})")
            for m in TRACE_TAG_RE.finditer(line):
                kind, sw_id = m.groups()
                if sw_id not in valid_sw_ids:
                    errors.append(f"{rel_file}:{idx + 1}: unknown {sw_id}")
                    continue

                symbol, decl_line = resolve_kotlin_symbol(lines, idx)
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

    return list(grouped.values()), errors


def resolve_swift_symbol(lines: list[str], tag_idx: int) -> tuple[str, int]:
    """Resolve the Swift struct, class, enum, actor, protocol, or func for a trace comment."""
    for j in range(tag_idx + 1, min(len(lines), tag_idx + 18)):
        stripped = lines[j].strip()
        if (
            not stripped
            or stripped.startswith("//")
            or stripped.startswith("/*")
            or stripped.startswith("*")
            or (stripped.startswith("@") and not SWIFT_ITEM_RE.match(lines[j]))
        ):
            continue
        m = SWIFT_ITEM_RE.match(lines[j])
        if m:
            return m.group(1), j + 1
        break

    for j in range(tag_idx - 1, -1, -1):
        m = SWIFT_ITEM_RE.match(lines[j])
        if m:
            return m.group(1), j + 1

    return "file_scope", tag_idx + 1


def scan_swift_traces(
    repo_dir: Path,
    valid_sw_ids: set[str],
) -> tuple[list[TraceEntry], list[str]]:
    """Scan Swift source and XCTest files in ``AquariumControl/`` and ``AquariumControlTests/``."""
    grouped: OrderedDict[tuple[str, str, int, str], TraceEntry] = OrderedDict()
    errors: list[str] = []

    skip_parts = {".git", ".build", "build", "DerivedData", "docs"}
    src_files = sorted(
        p
        for p in repo_dir.rglob("*.swift")
        if not (skip_parts & set(p.parts))
    )
    for src_file in src_files:
        rel_file = src_file.relative_to(repo_dir).as_posix()
        lines = src_file.read_text(encoding="utf-8", errors="ignore").splitlines()
        for idx, line in enumerate(lines):
            if LEGACY_TAG_RE.search(line):
                errors.append(f"{rel_file}:{idx + 1}: retired OpenFastTrace tag found ({line.strip()})")
            for m in TRACE_TAG_RE.finditer(line):
                kind, sw_id = m.groups()
                if sw_id not in valid_sw_ids:
                    errors.append(f"{rel_file}:{idx + 1}: unknown {sw_id}")
                    continue

                symbol, decl_line = resolve_swift_symbol(lines, idx)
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

    return list(grouped.values()), errors


def load_gradle_junit_results(junit_dir: Path | None) -> dict[str, tuple[str, str]]:
    """Parse Gradle JUnit XML testsuite reports under ``**/test-results/**/TEST-*.xml``."""
    results: dict[str, tuple[str, str]] = {}
    if not junit_dir or not junit_dir.exists():
        return results

    xml_files = (
        [junit_dir]
        if junit_dir.is_file()
        else sorted(junit_dir.rglob("TEST-*.xml"))
    )
    for xf in xml_files:
        try:
            root = ET.parse(xf).getroot()
        except ET.ParseError:
            continue
        suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
        for suite in suites:
            sname = suite.attrib.get("name", "")
            simple = sname.split(".")[-1]
            failures = int(suite.attrib.get("failures", "0") or 0)
            errors_cnt = int(suite.attrib.get("errors", "0") or 0)
            skipped = int(suite.attrib.get("skipped", "0") or 0)
            tests = int(suite.attrib.get("tests", "0") or 0)
            if failures > 0 or errors_cnt > 0:
                status = ("failed", f"{failures} failure(s), {errors_cnt} error(s) of {tests} tests")
            elif tests > 0 and skipped == tests:
                status = ("skipped", f"all {tests} tests skipped")
            elif tests > 0:
                status = ("passed", "")
            else:
                continue
            for key in (sname, simple):
                if key:
                    results[key] = status
    return results


def scan_hurl_traces(
    repo_dir: Path,
    valid_sw_ids: set[str],
) -> tuple[list[TraceEntry], list[str]]:
    """Scan Hurl integration test files (``tests/*.hurl``) for ``[itest->...]`` tags.

    Emits one ``TraceEntry`` per ``.hurl`` file, matching Hurl's JUnit XML
    ``<testcase>`` granularity 1:1.
    """
    entries: list[TraceEntry] = []
    errors: list[str] = []

    tests_dir = repo_dir / "tests"
    if not tests_dir.exists():
        return entries, errors

    for hurl_file in sorted(tests_dir.rglob("*.hurl")):
        rel_file = hurl_file.relative_to(repo_dir).as_posix()
        lines = hurl_file.read_text(encoding="utf-8", errors="ignore").splitlines()
        targets: list[str] = []
        for idx, line in enumerate(lines):
            if LEGACY_TAG_RE.search(line):
                errors.append(f"{rel_file}:{idx + 1}: retired OpenFastTrace tag found ({line.strip()})")
            for m in TRACE_TAG_RE.finditer(line):
                kind, sw_id = m.groups()
                if sw_id not in valid_sw_ids:
                    errors.append(f"{rel_file}:{idx + 1}: unknown {sw_id}")
                    continue
                if kind != "itest":
                    errors.append(f"{rel_file}:{idx + 1}: expected [itest->...] in Hurl test, found [{kind}->...]")
                    continue
                if sw_id not in targets:
                    targets.append(sw_id)
        if targets:
            entries.append(
                TraceEntry(
                    kind="itest",
                    rel_file=rel_file,
                    line=1,
                    symbol=hurl_file.stem,
                    targets=targets,
                )
            )

    return entries, errors


def resolve_python_symbol(lines: list[str], tag_idx: int) -> tuple[str, int]:
    """Resolve the Python test function associated with a trace comment."""
    for j in range(tag_idx + 1, min(len(lines), tag_idx + 12)):
        stripped = lines[j].strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("@"):
            continue
        m = PYTHON_FUNC_RE.match(lines[j])
        if m:
            return m.group(1), j + 1
        break

    for j in range(tag_idx - 1, -1, -1):
        m = PYTHON_FUNC_RE.match(lines[j])
        if m:
            return m.group(1), j + 1

    return "module_scope", tag_idx + 1


def scan_python_test_traces(
    repo_dir: Path,
    valid_sw_ids: set[str],
) -> tuple[list[TraceEntry], list[str]]:
    """Scan Python pytest files under ``tests/*.py`` for ``[itest->...]`` / ``[utest->...]`` tags."""
    grouped: OrderedDict[tuple[str, str, int, str], TraceEntry] = OrderedDict()
    errors: list[str] = []

    tests_dir = repo_dir / "tests"
    if not tests_dir.exists():
        return [], errors

    for py_file in sorted(tests_dir.rglob("*.py")):
        if ".git" in py_file.parts or "__pycache__" in py_file.parts:
            continue
        rel_file = py_file.relative_to(repo_dir).as_posix()
        lines = py_file.read_text(encoding="utf-8", errors="ignore").splitlines()
        for idx, line in enumerate(lines):
            if LEGACY_TAG_RE.search(line):
                errors.append(f"{rel_file}:{idx + 1}: retired OpenFastTrace tag found ({line.strip()})")
            for m in TRACE_TAG_RE.finditer(line):
                kind, sw_id = m.groups()
                if sw_id not in valid_sw_ids:
                    errors.append(f"{rel_file}:{idx + 1}: unknown {sw_id}")
                    continue
                if kind not in ("itest", "utest"):
                    errors.append(
                        f"{rel_file}:{idx + 1}: expected [itest->...] or [utest->...] in Python test, found [{kind}->...]"
                    )
                    continue
                symbol, decl_line = resolve_python_symbol(lines, idx)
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

    return list(grouped.values()), errors


KOTLIN_PKG_PATH_RE = re.compile(
    r"/src/(?:commonMain|main|androidMain|iosMain|iosArm64Main|iosSimulatorArm64Main|jvmMain|test)/kotlin/com/laimburggasse/aquariumcontrol/"
)


def short_display_path(rel_file: str) -> str:
    """Abbreviate verbose Java/Kotlin package prefixes for readable need titles."""
    return KOTLIN_PKG_PATH_RE.sub("/(...)/", rel_file)


def render_impl_generated_traces_rst(
    repo_name: str,
    short_name: str,
    language: str,
    entries: list[TraceEntry],
    github_ref: str,
    utest_framework: str = "junit_gradle",
    itest_framework: str = "hurl",
    junit_results: dict[str, tuple[str, str]] | None = None,
) -> tuple[str, dict[str, int]]:
    """Render ``code_impl`` and optional unit/integration ``test_case`` needs into an RST file."""
    github_base = f"https://github.com/aquariumcontrol/{repo_name}/blob/{github_ref}"
    impls = [e for e in entries if e.kind == "impl"]
    utests = [e for e in entries if e.kind == "utest"]
    itests = [e for e in entries if e.kind == "itest"]
    junit_map = junit_results or {}
    used_ids: set[str] = set()

    def make_unique_id(prefix: str, rel_file: str, symbol: str, line: int) -> str:
        rel_path = Path(rel_file)
        if language == "kotlin" and len(rel_path.parts) >= 2:
            # Keep Gradle/Kotlin IDs concise: <gradle_module>_<symbol>
            stem = sanitize_ident(rel_path.parts[0])
        elif language == "swift" and len(rel_path.parts) >= 2:
            # Keep Xcode/Swift IDs concise: <folder>_<symbol> (drop AquariumControl[Tests] prefix)
            folder = rel_path.parts[1] if len(rel_path.parts) >= 3 else rel_path.stem
            stem = sanitize_ident(folder)
        elif rel_path.parent.name == rel_path.stem:
            stem = sanitize_ident(rel_path.stem)
        else:
            stem = sanitize_ident(rel_path.with_suffix("").as_posix())
        for drop in ("tests_",):
            if stem.startswith(drop):
                stem = stem[len(drop):]
        sym_clean = sanitize_ident(symbol)
        body = sym_clean if sym_clean.startswith(stem) else f"{stem}_{sym_clean}"
        cand = f"{prefix}{body}"
        if cand in used_ids:
            cand = f"{cand}_l{line}"
        used_ids.add(cand)
        return cand

    has_tests = bool(utests or itests)
    title = (
        f"Auto-Extracted {repo_name} Implementation & Test Traces"
        if has_tests
        else f"Auto-Extracted {repo_name} Implementation Traces"
    )
    underline = "=" * len(title)
    lines: list[str] = [
        underline,
        title,
        underline,
        "",
        f"This page is **automatically generated** by ``scripts/sync_components.py`` from",
        f"source annotations inside ``{repo_name}``. Do not edit manually.",
        "",
        f"* **Implementation traces** (``code_impl``): {len(impls)}",
    ]
    if utests:
        lines.append(f"* **Unit tests** (``test_case``, ``{utest_framework}``): {len(utests)}")
    if itests:
        lines.append(f"* **Integration tests** (``test_case``, ``{itest_framework}``): {len(itests)}")
    lines.extend([
        "",
        "Implementation Traces (``IMPL__``)",
        "==================================",
        "",
    ])

    for e in impls:
        nid = make_unique_id(f"IMPL__{short_name}__", e.rel_file, e.symbol, e.line)
        url = f"{github_base}/{e.rel_file}#L{e.line}"
        display_file = short_display_path(e.rel_file)
        lines.extend([
            f".. code_impl:: {e.symbol} ({display_file}:{e.line})",
            f"   :id: {nid}",
            f"   :repo: {repo_name}",
            f"   :language: {language}",
            f"   :file: {e.rel_file}",
            f"   :line: {e.line}",
            f"   :symbol: {e.symbol}",
            f"   :source_code_link: {url}",
            f"   :implements: {', '.join(e.targets)}",
            f"   :version: 1",
            f"   :collapse: true",
            "",
        ])

    if utests:
        utest_heading = f"Unit Tests (``TC__{short_name}_utest__``)"
        lines.extend([
            utest_heading,
            "=" * len(utest_heading),
            "",
        ])
        for e in utests:
            nid = make_unique_id(f"TC__{short_name}_utest__", e.rel_file, e.symbol, e.line)
            url = f"{github_base}/{e.rel_file}#L{e.line}"
            res_status, res_text = (
                junit_map.get(e.symbol)
                or junit_map.get(Path(e.rel_file).stem)
                or ("not_run", "")
            )
            lines.extend([
                f".. test_case:: {e.symbol}",
                f"   :id: {nid}",
                f"   :repo: {repo_name}",
                f"   :test_level: unit",
                f"   :framework: {utest_framework}",
                f"   :name: {e.symbol}",
                f"   :file: {e.rel_file}",
                f"   :line: {e.line}",
                f"   :result: {res_status}",
                f"   :testlink: {url}",
                f"   :fully_verifies: {', '.join(e.targets)}",
                f"   :tags: {short_name}_utest",
                f"   :version: 1",
                f"   :collapse: true",
            ])
            if res_text:
                clean_msg = " ".join(res_text.splitlines())[:200]
                lines.append(f"   :result_text: {clean_msg}")
            lines.append("")

    if itests:
        itest_heading = f"Integration Tests (``TC__{short_name}_itest__``)"
        lines.extend([
            itest_heading,
            "=" * len(itest_heading),
            "",
        ])
        for e in itests:
            nid = make_unique_id(f"TC__{short_name}_itest__", e.rel_file, e.symbol, e.line)
            url = f"{github_base}/{e.rel_file}#L{e.line}" if e.line > 1 else f"{github_base}/{e.rel_file}"
            name_val = e.symbol if e.line > 1 else e.rel_file
            res_status, res_text = (
                junit_map.get(e.rel_file)
                or junit_map.get(Path(e.rel_file).name)
                or junit_map.get(e.symbol)
                or ("not_run", "")
            )
            lines.extend([
                f".. test_case:: {e.symbol} ({e.rel_file})",
                f"   :id: {nid}",
                f"   :repo: {repo_name}",
                f"   :test_level: integration",
                f"   :framework: {itest_framework}",
                f"   :name: {name_val}",
                f"   :file: {e.rel_file}",
                f"   :line: {e.line}",
                f"   :result: {res_status}",
                f"   :testlink: {url}",
                f"   :fully_verifies: {', '.join(e.targets)}",
                f"   :tags: {short_name}_itest",
                f"   :version: 1",
                f"   :collapse: true",
            ])
            if res_text:
                clean_msg = " ".join(res_text.splitlines())[:200]
                lines.append(f"   :result_text: {clean_msg}")
            lines.append("")

    return "\n".join(lines), {"impl": len(impls), "utest": len(utests), "itest": len(itests)}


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
        for drop in ("src_", "tests_"):
            if stem.startswith(drop):
                stem = stem[len(drop):]
        sym_clean = sanitize_ident(symbol)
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
        f"* **Implementation traces** (``code_impl``): {len(impls)}",
        f"* **Unit tests** (``test_case``, ``unit``): {len(utests)}",
        f"* **Integration tests** (``test_case``, ``integration``): {len(itests)}",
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


def write_missing_repo_placeholder(
    stage_dir: Path,
    repo_name: str,
    env_var: str,
    expected_path: Path,
) -> None:
    """Create a minimal placeholder when a component repo is not checked out."""
    stage_dir.mkdir(parents=True, exist_ok=True)
    title = f"{repo_name} Docs"
    underline = "=" * len(title)
    (stage_dir / "index.rst").write_text(
        f"{underline}\n"
        f"{title}\n"
        f"{underline}\n\n"
        ".. note::\n\n"
        f"   ``{repo_name}`` was not found at ``{expected_path}`` during this build.\n"
        f"   Check out ``{repo_name}`` alongside ``aquariumcontrol-doc`` (or set\n"
        f"   ``{env_var}``) and run ``make html`` to include component\n"
        "   requirements and code/test traceability.\n",
        encoding="utf-8",
    )


def sync_plain_docs_repo(
    repo_dir: Path,
    stage_name: str,
    repo_name: str,
    env_var: str,
    allow_missing: bool,
) -> int:
    """Copy a component repository's ``docs/`` folder without source-tag scanning."""
    stage_dir = STAGING_ROOT / stage_name
    if stage_dir.exists():
        shutil.rmtree(stage_dir)

    docs_src = repo_dir / "docs"
    if not docs_src.exists():
        if allow_missing:
            print(f"[sync_components] WARNING: {docs_src} not found; writing placeholder.")
            write_missing_repo_placeholder(stage_dir, repo_name, env_var, repo_dir)
            return 0
        print(f"[sync_components] ERROR: {docs_src} does not exist.", file=sys.stderr)
        return 1

    shutil.copytree(docs_src, stage_dir)
    sw_ids = parse_valid_sw_req_ids(stage_dir / "requirements")
    print(f"[sync_components] Synced {repo_name}: {len(sw_ids)} sw_req")
    return 0


def main() -> int:
    default_core = os.environ.get(
        "AQUARIUMCONTROL_CORE_DIR",
        str((DOC_REPO_ROOT.parent / "aquariumcontrol-core").resolve()),
    )
    default_relayactuator = os.environ.get(
        "AQUARIUMCONTROL_RELAYACTUATOR_DIR",
        str((DOC_REPO_ROOT.parent / "aquariumcontrol-relayactuator").resolve()),
    )
    default_database = os.environ.get(
        "AQUARIUMCONTROL_DATABASE_DIR",
        str((DOC_REPO_ROOT.parent / "aquariumcontrol-database").resolve()),
    )
    default_api = os.environ.get(
        "AQUARIUMCONTROL_API_DIR",
        str((DOC_REPO_ROOT.parent / "aquariumcontrol-api").resolve()),
    )
    default_website = os.environ.get(
        "AQUARIUMCONTROL_WEBSITE_DIR",
        str((DOC_REPO_ROOT.parent / "aquariumcontrol-website").resolve()),
    )
    default_android = os.environ.get(
        "AQUARIUMCONTROL_ANDROID_DIR",
        str((DOC_REPO_ROOT.parent / "aquariumcontrol-android").resolve()),
    )
    default_ios = os.environ.get(
        "AQUARIUMCONTROL_IOS_DIR",
        str((DOC_REPO_ROOT.parent / "aquariumcontrol-ios").resolve()),
    )
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--core-dir",
        type=Path,
        default=Path(default_core),
        help="Path to local aquariumcontrol-core checkout (default: ../aquariumcontrol-core)",
    )
    parser.add_argument(
        "--relayactuator-dir",
        type=Path,
        default=Path(default_relayactuator),
        help="Path to local aquariumcontrol-relayactuator checkout (default: ../aquariumcontrol-relayactuator)",
    )
    parser.add_argument(
        "--database-dir",
        type=Path,
        default=Path(default_database),
        help="Path to local aquariumcontrol-database checkout (default: ../aquariumcontrol-database)",
    )
    parser.add_argument(
        "--api-dir",
        type=Path,
        default=Path(default_api),
        help="Path to local aquariumcontrol-api checkout (default: ../aquariumcontrol-api)",
    )
    parser.add_argument(
        "--website-dir",
        type=Path,
        default=Path(default_website),
        help="Path to local aquariumcontrol-website checkout (default: ../aquariumcontrol-website)",
    )
    parser.add_argument(
        "--android-dir",
        type=Path,
        default=Path(default_android),
        help="Path to local aquariumcontrol-android checkout (default: ../aquariumcontrol-android)",
    )
    parser.add_argument(
        "--ios-dir",
        type=Path,
        default=Path(default_ios),
        help="Path to local aquariumcontrol-ios checkout (default: ../aquariumcontrol-ios)",
    )
    parser.add_argument(
        "--junit-xml",
        type=Path,
        default=None,
        help="Optional JUnit XML test report (e.g. from cargo nextest) to populate Rust test results",
    )
    parser.add_argument(
        "--relayactuator-junit-xml",
        type=Path,
        default=None,
        help="Optional JUnit XML test report from pytest (--junitxml) to populate relayactuator HIL test results",
    )
    parser.add_argument(
        "--api-junit-xml",
        type=Path,
        default=None,
        help="Optional JUnit XML test report from Hurl (--report-junit) to populate API test results",
    )
    parser.add_argument(
        "--android-junit-dir",
        type=Path,
        default=None,
        help="Optional directory (e.g. aquariumcontrol-android root) to scan Gradle TEST-*.xml JUnit reports",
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

    # 1. Sync aquariumcontrol-core (Rust)
    core_dir: Path = args.core_dir.resolve()
    core_stage = STAGING_ROOT / "core"

    if core_stage.exists():
        shutil.rmtree(core_stage)

    core_docs_src = core_dir / "docs"
    if not core_docs_src.exists():
        if args.allow_missing:
            print(f"[sync_components] WARNING: {core_docs_src} not found; writing placeholder.")
            write_missing_repo_placeholder(
                core_stage, "aquariumcontrol-core", "AQUARIUMCONTROL_CORE_DIR", core_dir
            )
        else:
            print(f"[sync_components] ERROR: {core_docs_src} does not exist.", file=sys.stderr)
            return 1
    else:
        shutil.copytree(core_docs_src, core_stage)

        valid_sw_ids = parse_valid_sw_req_ids(core_stage / "requirements")
        entries, errors = scan_rust_traces(core_dir, valid_sw_ids)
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
        if errors:
            print(f"[sync_components] ERROR: {len(errors)} Rust trace error(s):", file=sys.stderr)
            for item in errors[:20]:
                print(f"  - {item}", file=sys.stderr)
            return 1

    # 2. Sync aquariumcontrol-relayactuator (Arduino / C++)
    ra_dir: Path = args.relayactuator_dir.resolve()
    ra_stage = STAGING_ROOT / "relayactuator"

    if ra_stage.exists():
        shutil.rmtree(ra_stage)

    ra_docs_src = ra_dir / "docs"
    if not ra_docs_src.exists():
        if args.allow_missing:
            print(f"[sync_components] WARNING: {ra_docs_src} not found; writing placeholder.")
            write_missing_repo_placeholder(
                ra_stage,
                "aquariumcontrol-relayactuator",
                "AQUARIUMCONTROL_RELAYACTUATOR_DIR",
                ra_dir,
            )
        else:
            print(f"[sync_components] ERROR: {ra_docs_src} does not exist.", file=sys.stderr)
            return 1
    else:
        shutil.copytree(ra_docs_src, ra_stage)

        ra_sw_ids = parse_valid_sw_req_ids(ra_stage / "requirements")
        ra_impl_entries, ra_impl_errors = scan_cpp_traces(ra_dir, ra_sw_ids)
        ra_test_entries, ra_test_errors = scan_python_test_traces(ra_dir, ra_sw_ids)
        ra_errors = ra_impl_errors + ra_test_errors
        ra_junit_results = load_junit_results(args.relayactuator_junit_xml)
        ra_traces_rst, ra_counts = render_impl_generated_traces_rst(
            repo_name="aquariumcontrol-relayactuator",
            short_name="relayactuator",
            language="cpp_arduino",
            entries=ra_impl_entries + ra_test_entries,
            github_ref=args.github_ref,
            itest_framework="pytest",
            junit_results=ra_junit_results,
        )
        (ra_stage / "generated_traces.rst").write_text(ra_traces_rst, encoding="utf-8")

        print(
            f"[sync_components] Synced aquariumcontrol-relayactuator: "
            f"{len(ra_sw_ids)} sw_req, "
            f"{ra_counts['impl']} code_impl, "
            f"{ra_counts['itest']} integration test_case"
        )
        if ra_errors:
            print(
                f"[sync_components] ERROR: {len(ra_errors)} relayactuator trace error(s):",
                file=sys.stderr,
            )
            for item in ra_errors[:20]:
                print(f"  - {item}", file=sys.stderr)
            return 1

    # 3. Sync aquariumcontrol-database (MariaDB SQL & cleanup scripts)
    if sync_plain_docs_repo(
        repo_dir=args.database_dir.resolve(),
        stage_name="database",
        repo_name="aquariumcontrol-database",
        env_var="AQUARIUMCONTROL_DATABASE_DIR",
        allow_missing=args.allow_missing,
    ) != 0:
        return 1

    # 4. Sync aquariumcontrol-api (PHP REST API)
    api_dir: Path = args.api_dir.resolve()
    api_stage = STAGING_ROOT / "api"

    if api_stage.exists():
        shutil.rmtree(api_stage)

    api_docs_src = api_dir / "docs"
    if not api_docs_src.exists():
        if args.allow_missing:
            print(f"[sync_components] WARNING: {api_docs_src} not found; writing placeholder.")
            write_missing_repo_placeholder(
                api_stage,
                "aquariumcontrol-api",
                "AQUARIUMCONTROL_API_DIR",
                api_dir,
            )
        else:
            print(f"[sync_components] ERROR: {api_docs_src} does not exist.", file=sys.stderr)
            return 1
    else:
        shutil.copytree(api_docs_src, api_stage)

        api_sw_ids = parse_valid_sw_req_ids(api_stage / "requirements")
        api_impl_entries, api_impl_errors = scan_php_traces(api_dir, api_sw_ids)
        api_test_entries, api_test_errors = scan_hurl_traces(api_dir, api_sw_ids)
        api_errors = api_impl_errors + api_test_errors
        api_junit_results = load_junit_results(args.api_junit_xml)
        api_traces_rst, api_counts = render_impl_generated_traces_rst(
            repo_name="aquariumcontrol-api",
            short_name="api",
            language="php",
            entries=api_impl_entries + api_test_entries,
            github_ref=args.github_ref,
            itest_framework="hurl",
            junit_results=api_junit_results,
        )
        (api_stage / "generated_traces.rst").write_text(api_traces_rst, encoding="utf-8")

        print(
            f"[sync_components] Synced aquariumcontrol-api: "
            f"{len(api_sw_ids)} sw_req, "
            f"{api_counts['impl']} code_impl, "
            f"{api_counts['itest']} integration test_case"
        )
        if api_errors:
            print(
                f"[sync_components] ERROR: {len(api_errors)} api trace error(s):",
                file=sys.stderr,
            )
            for item in api_errors[:20]:
                print(f"  - {item}", file=sys.stderr)
            return 1

    # 5. Sync aquariumcontrol-website (HTML / Vue.js frontend)
    web_dir: Path = args.website_dir.resolve()
    web_stage = STAGING_ROOT / "website"

    if web_stage.exists():
        shutil.rmtree(web_stage)

    web_docs_src = web_dir / "docs"
    if not web_docs_src.exists():
        if args.allow_missing:
            print(f"[sync_components] WARNING: {web_docs_src} not found; writing placeholder.")
            write_missing_repo_placeholder(
                web_stage,
                "aquariumcontrol-website",
                "AQUARIUMCONTROL_WEBSITE_DIR",
                web_dir,
            )
        else:
            print(f"[sync_components] ERROR: {web_docs_src} does not exist.", file=sys.stderr)
            return 1
    else:
        shutil.copytree(web_docs_src, web_stage)

        web_sw_ids = parse_valid_sw_req_ids(web_stage / "requirements")
        web_entries, web_errors = scan_html_js_traces(web_dir, web_sw_ids)
        web_traces_rst, web_counts = render_impl_generated_traces_rst(
            repo_name="aquariumcontrol-website",
            short_name="website",
            language="javascript",
            entries=web_entries,
            github_ref=args.github_ref,
        )
        (web_stage / "generated_traces.rst").write_text(web_traces_rst, encoding="utf-8")

        print(
            f"[sync_components] Synced aquariumcontrol-website: "
            f"{len(web_sw_ids)} sw_req, "
            f"{web_counts['impl']} code_impl"
        )
        if web_errors:
            print(
                f"[sync_components] ERROR: {len(web_errors)} website trace error(s):",
                file=sys.stderr,
            )
            for item in web_errors[:20]:
                print(f"  - {item}", file=sys.stderr)
            return 1

    # 6. Sync aquariumcontrol-android (Kotlin / KMP + Jetpack Compose)
    android_dir: Path = args.android_dir.resolve()
    android_stage = STAGING_ROOT / "android"

    if android_stage.exists():
        shutil.rmtree(android_stage)

    android_docs_src = android_dir / "docs"
    if not android_docs_src.exists():
        if args.allow_missing:
            print(f"[sync_components] WARNING: {android_docs_src} not found; writing placeholder.")
            write_missing_repo_placeholder(
                android_stage,
                "aquariumcontrol-android",
                "AQUARIUMCONTROL_ANDROID_DIR",
                android_dir,
            )
        else:
            print(f"[sync_components] ERROR: {android_docs_src} does not exist.", file=sys.stderr)
            return 1
    else:
        shutil.copytree(android_docs_src, android_stage)

        android_sw_ids = parse_valid_sw_req_ids(android_stage / "requirements")
        android_entries, android_errors = scan_kotlin_traces(android_dir, android_sw_ids)
        android_junit = load_gradle_junit_results(args.android_junit_dir)
        android_traces_rst, android_counts = render_impl_generated_traces_rst(
            repo_name="aquariumcontrol-android",
            short_name="android",
            language="kotlin",
            entries=android_entries,
            github_ref=args.github_ref,
            utest_framework="junit_gradle",
            junit_results=android_junit,
        )
        (android_stage / "generated_traces.rst").write_text(android_traces_rst, encoding="utf-8")

        print(
            f"[sync_components] Synced aquariumcontrol-android: "
            f"{len(android_sw_ids)} sw_req, "
            f"{android_counts['impl']} code_impl, "
            f"{android_counts['utest']} unit test_case"
        )
        if android_errors:
            print(
                f"[sync_components] ERROR: {len(android_errors)} android trace error(s):",
                file=sys.stderr,
            )
            for item in android_errors[:20]:
                print(f"  - {item}", file=sys.stderr)
            return 1

    # 7. Sync aquariumcontrol-ios (Swift / SwiftUI + XCTest)
    ios_dir: Path = args.ios_dir.resolve()
    ios_stage = STAGING_ROOT / "ios"

    if ios_stage.exists():
        shutil.rmtree(ios_stage)

    ios_docs_src = ios_dir / "docs"
    if not ios_docs_src.exists():
        if args.allow_missing:
            print(f"[sync_components] WARNING: {ios_docs_src} not found; writing placeholder.")
            write_missing_repo_placeholder(
                ios_stage,
                "aquariumcontrol-ios",
                "AQUARIUMCONTROL_IOS_DIR",
                ios_dir,
            )
        else:
            print(f"[sync_components] ERROR: {ios_docs_src} does not exist.", file=sys.stderr)
            return 1
    else:
        shutil.copytree(ios_docs_src, ios_stage)

        ios_sw_ids = parse_valid_sw_req_ids(ios_stage / "requirements")
        ios_entries, ios_errors = scan_swift_traces(ios_dir, ios_sw_ids)
        ios_traces_rst, ios_counts = render_impl_generated_traces_rst(
            repo_name="aquariumcontrol-ios",
            short_name="ios",
            language="swift",
            entries=ios_entries,
            github_ref=args.github_ref,
            utest_framework="xctest",
        )
        (ios_stage / "generated_traces.rst").write_text(ios_traces_rst, encoding="utf-8")

        print(
            f"[sync_components] Synced aquariumcontrol-ios: "
            f"{len(ios_sw_ids)} sw_req, "
            f"{ios_counts['impl']} code_impl, "
            f"{ios_counts['utest']} unit test_case"
        )
        if ios_errors:
            print(
                f"[sync_components] ERROR: {len(ios_errors)} ios trace error(s):",
                file=sys.stderr,
            )
            for item in ios_errors[:20]:
                print(f"  - {item}", file=sys.stderr)
            return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
