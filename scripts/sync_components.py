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
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path

DOC_REPO_ROOT = Path(__file__).resolve().parent.parent
STAGING_ROOT = DOC_REPO_ROOT / "docs" / "_components"

DISPLAY_NAMES: dict[str, str] = {
    "core": "Core Application",
    "relayactuator": "Relay Actuator Firmware",
    "database": "Database",
    "api": "REST API",
    "website": "Website",
    "android": "Android App",
    "ios": "iOS App",
    "hardware": "Hardware",
    "e2e": "System E2E",
}

# Native Sphinx-Needs trace tags in Rust/component comments
TRACE_TAG_RE = re.compile(
    r"\[(impl|utest|itest)->(SW_REQ__[a-z0-9_]+__[a-z0-9_]+)\]"
)

# Level-1 cross-repository system E2E trace tags
SYSTEM_TRACE_TAG_RE = re.compile(
    r"\[stest->(SYS_REQ__[a-z0-9_]+__[a-z0-9_]+)\]"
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
    kind: str  # "impl" | "utest" | "itest" | "stest"
    rel_file: str
    line: int
    symbol: str
    targets: list[str] = field(default_factory=list)
    description: str = ""


ANY_TRACE_TAG_RE = re.compile(r"\[(?:impl|utest|itest|stest)->[A-Za-z0-9_]+\]")
LICENSE_MARKERS = (
    "permission is hereby granted",
    "the software is provided",
    "above copyright notice",
)


def _strip_trace_tags(text: str) -> str:
    return ANY_TRACE_TAG_RE.sub("", text).strip()


def extract_test_description(lines: list[str], decl_line: int, rel_file: str) -> str:
    """Extract a human-readable explanatory comment/docstring attached to a test."""
    if not lines:
        return ""

    # 1. Hurl files: top header comment block before the first HTTP request
    if rel_file.endswith(".hurl"):
        parts: list[str] = []
        for raw in lines[:40]:
            s = raw.strip()
            if s.startswith("#"):
                cleaned = _strip_trace_tags(s.lstrip("#").strip())
                if (
                    cleaned
                    and not re.fullmatch(r"[-=*#]+", cleaned)
                    and not cleaned.lower().startswith("copyright")
                ):
                    parts.append(cleaned)
            elif re.match(r"^(GET|POST|PUT|DELETE|OPTIONS|PATCH)\s", s):
                break
        return " ".join(parts).strip()

    idx = max(0, min(len(lines) - 1, decl_line - 1))

    # 2. Python tests: prefer function docstring directly below `def ...:`
    if rel_file.endswith(".py"):
        j = idx
        while j < min(len(lines), idx + 8) and not lines[j].rstrip().endswith(":"):
            j += 1
        j += 1
        while j < len(lines) and not lines[j].strip():
            j += 1
        if j < len(lines) and lines[j].strip()[:3] in ('"""', "'''"):
            quote = lines[j].strip()[:3]
            doc_parts: list[str] = []
            first = lines[j].strip()[3:]
            if quote in first:
                doc_parts.append(first.split(quote)[0].strip())
            else:
                if first:
                    doc_parts.append(first)
                for k in range(j + 1, min(len(lines), j + 30)):
                    if quote in lines[k]:
                        before = lines[k].split(quote)[0].strip()
                        if before:
                            doc_parts.append(before)
                        break
                    doc_parts.append(lines[k].strip())
            cleaned = _strip_trace_tags(" ".join(p for p in doc_parts if p))
            if cleaned:
                return cleaned

    # 3. Rust / Kotlin / Swift / Python fallback: comment or KDoc block above declaration
    collected: list[str] = []
    in_block = False
    for k in range(idx - 1, max(-1, idx - 45), -1):
        s = lines[k].strip()
        if not s:
            if collected:
                break
            continue
        if s.startswith("#[") or s.startswith("@"):
            continue
        if s.startswith("*/") or (s.endswith("*/") and not s.startswith("/*")):
            in_block = True
            c = _strip_trace_tags(s.rstrip("*/").lstrip("/*").strip())
            if c and not c.lower().startswith("copyright"):
                collected.append(c)
            continue
        if in_block:
            if s.startswith("/*"):
                in_block = False
                c = _strip_trace_tags(s.lstrip("/*").rstrip("*/").strip())
                if c and not c.lower().startswith("copyright"):
                    collected.append(c)
            else:
                c = _strip_trace_tags(s.lstrip("*").strip())
                if c and not c.lower().startswith("copyright"):
                    collected.append(c)
            continue
        if s.startswith("/*") and s.endswith("*/"):
            c = _strip_trace_tags(s[2:-2].strip())
            if c and not c.lower().startswith("copyright"):
                collected.append(c)
            continue
        if s.startswith("///") or s.startswith("//") or s.startswith("#"):
            c = re.sub(r"^(///+|//|#)\s*", "", s)
            c = _strip_trace_tags(c)
            if c and not re.fullmatch(r"[-=*#]+", c) and not c.lower().startswith("copyright"):
                collected.append(c)
            continue
        break

    joined = " ".join(reversed(collected)).strip()
    low = joined.lower()
    if any(marker in low for marker in LICENSE_MARKERS):
        return ""
    return re.sub(r"\s+", " ", joined).strip()


def sanitize_rst_body(text: str) -> str:
    """Convert a plain/Markdown code comment into warning-free Sphinx RST prose."""
    if not text:
        return ""
    # Normalize whitespace into a single clean paragraph
    s = re.sub(r"\s+", " ", text).strip()
    # Strip leading Markdown heading markers like '# Test' or '##'
    s = re.sub(r"(?:^|\s)#{1,6}\s+", " ", s).strip()

    # Split on Markdown/RST inline code spans (``...`` or `...`) so code spans
    # stay clean RST literals while prose around them is escaped safely.
    tokens = re.split(r"(``[^`]+``|`[^`]+`)", s)
    out: list[str] = []
    for tok in tokens:
        if not tok:
            continue
        is_code = False
        if tok.startswith("``") and tok.endswith("``") and len(tok) > 4:
            inner = tok[2:-2].strip()
            piece = f"``{inner}``" if inner else ""
            is_code = bool(piece)
        elif tok.startswith("`") and tok.endswith("`") and len(tok) > 2:
            inner = tok[1:-1].strip()
            piece = f"``{inner}``" if inner else ""
            is_code = bool(piece)
        else:
            esc = tok
            esc = esc.replace("\\", "\\\\")
            esc = esc.replace("*", "\\*")
            esc = esc.replace("|", "\\|")
            esc = esc.replace("`", "\\`")
            # Escape trailing underscores that RST would interpret as hyperlink refs
            esc = re.sub(r"([A-Za-z0-9])_(?=(?:\s|$|[.,;:!?)}\]]))", r"\1\\_", esc)
            # Escape double-colon at end of word which starts an RST literal block
            esc = esc.replace("::", "\\::")
            piece = esc

        if not piece:
            continue
        # RST requires whitespace/punctuation immediately outside ``...`` spans
        if is_code and out and out[-1] and out[-1][-1].isalnum():
            out.append(" ")
        elif not is_code and out and out[-1].endswith("``") and piece[0].isalnum():
            out.append(" ")
        out.append(piece)

    return "".join(out).strip()


def append_rst_description(lines: list[str], description: str) -> None:
    """Append an indented RST paragraph body to a need directive if non-empty."""
    safe = sanitize_rst_body(description)
    if safe:
        lines.append("")
        lines.append(f"   {safe}")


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


def load_recorded_test_results(
    repo_dir: Path,
) -> tuple[dict | None, dict[str, tuple[str, str]]]:
    """Load ``<repo>/docs/test_results/latest.json`` if present."""
    latest = repo_dir / "docs" / "test_results" / "latest.json"
    if not latest.exists():
        return None, {}
    try:
        payload = json.loads(latest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"[sync_components] WARNING: failed to parse {latest}: {exc}", file=sys.stderr)
        return None, {}

    results: dict[str, tuple[str, str]] = {}
    for key, rec in (payload.get("cases") or {}).items():
        if isinstance(rec, dict) and rec.get("result"):
            results[key] = (str(rec["result"]), str(rec.get("message") or ""))
    return payload, results


def load_ios_xcresult_json(json_path: Path | None) -> dict[str, tuple[str, str]]:
    """Parse an exported ``xcrun xcresulttool get test-results tests`` JSON file."""
    results: dict[str, tuple[str, str]] = {}
    if not json_path or not json_path.exists():
        return results
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return results

    def map_status(raw: str) -> str:
        val = (raw or "").strip().lower()
        if val in ("passed", "success"):
            return "passed"
        if val in ("failed", "failure"):
            return "failed"
        if val in ("skipped", "expected failure"):
            return "skipped"
        return "not_run"

    def walk(node: dict) -> None:
        ntype = (node.get("nodeType") or "").lower()
        name = node.get("name") or ""
        st = map_status(node.get("result") or "")
        if ("suite" in ntype or "class" in ntype) and name and st != "not_run":
            results[name] = (st, "")
        if ntype == "test case" and name and st != "not_run":
            results[name.rstrip("()")] = (st, "")
        for child in node.get("children") or []:
            if isinstance(child, dict):
                walk(child)

    for top in data.get("testNodes") or []:
        if isinstance(top, dict):
            walk(top)
    return results


def apply_results_to_manual_verification_rst(
    ver_rst_path: Path,
    results_map: dict[str, tuple[str, str]],
) -> None:
    """Patch ``:result:`` inside staged ``verification.rst`` for recorded manual ``TC__*`` IDs."""
    if not results_map or not ver_rst_path.exists():
        return
    text = ver_rst_path.read_text(encoding="utf-8")
    parts = re.split(r"(?m)(?=^\.\. test_case::)", text)
    changed = False
    out_parts: list[str] = []
    for blk in parts:
        if not blk.startswith(".. test_case::"):
            out_parts.append(blk)
            continue
        m_id = re.search(r"^\s*:id:\s*(\S+)", blk, re.M)
        if m_id and m_id.group(1) in results_map:
            status, msg = results_map[m_id.group(1)]
            if re.search(r"^\s*:result:\s*\S+", blk, re.M):
                blk = re.sub(r"^(\s*:result:\s*)\S+", rf"\g<1>{status}", blk, count=1, flags=re.M)
            if msg:
                clean_msg = " ".join(msg.splitlines())[:200]
                if re.search(r"^\s*:result_text:", blk, re.M):
                    blk = re.sub(
                        r"^(\s*:result_text:).*$",
                        rf"\g<1> {clean_msg}",
                        blk,
                        count=1,
                        flags=re.M,
                    )
                else:
                    blk = re.sub(
                        r"^(\s*:result:\s*\S+\n)",
                        rf"\g<1>   :result_text: {clean_msg}\n",
                        blk,
                        count=1,
                        flags=re.M,
                    )
            changed = True
        out_parts.append(blk)
    if changed:
        ver_rst_path.write_text("".join(out_parts), encoding="utf-8")


def detect_current_code_commit(repo_dir: Path) -> str:
    """Return the latest Git commit touching non-``docs/`` files in ``repo_dir``."""
    if not repo_dir.exists():
        return ""
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), "log", "-1", "--format=%H", "--", ".", ":(exclude)docs"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout.strip()
    proc2 = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc2.stdout.strip() if proc2.returncode == 0 else ""


def render_verification_summary_rst(
    records: list[tuple[str, str, Path, dict | None]],
) -> str:
    """Render the per-repository recorded test freshness table and ``VREP__*`` needs."""
    lines: list[str] = [
        ".. list-table:: Recorded Verification Runs & Version Freshness",
        "   :header-rows: 1",
        "   :widths: 20 12 12 18 18 20",
        "",
        "   * - Component",
        "     - Tested Version",
        "     - Code Commit",
        "     - Freshness",
        "     - Recorded (UTC)",
        "     - Native Suite Summary",
    ]
    vrep_blocks: list[str] = []

    for short_name, repo_name, repo_dir, payload in records:
        display_name = DISPLAY_NAMES.get(short_name, repo_name)
        target_doc = "/system/test_plan" if short_name == "e2e" else f"/_components/{short_name}/verification"
        comp_link = f":doc:`{display_name} <{target_doc}>`"
        if not payload:
            lines.extend([
                f"   * - {comp_link}",
                "     - —",
                "     - —",
                "     - Not recorded",
                "     - —",
                "     - Run ``record_test_results.py``",
            ])
            continue

        semver = str(payload.get("semver") or "v0.0.0")
        raw_ver = str(payload.get("version") or semver)
        rec_code = str(payload.get("code_commit") or payload.get("git_commit") or "")
        short_code = rec_code[:7] if rec_code and rec_code != "unknown" else "unknown"
        cur_code = detect_current_code_commit(repo_dir)
        git_dirty = bool(payload.get("git_dirty", False))
        ts = str(payload.get("timestamp_utc") or "—")

        if git_dirty:
            freshness = "Dirty tree at test time"
        elif cur_code and rec_code and cur_code == rec_code:
            freshness = "Up to date"
        elif cur_code and rec_code:
            freshness = f"Stale (HEAD code {cur_code[:7]})"
        else:
            freshness = "Recorded"

        summ = payload.get("summary") or {}
        total = int(summ.get("total", 0) or 0)
        passed = int(summ.get("passed", 0) or 0)
        failed = int(summ.get("failed", 0) or 0)
        skipped = int(summ.get("skipped", 0) or 0)
        pct_str = f"{(passed / total * 100.0):.1f}" if total > 0 else ""
        if total > 0:
            summary_cell = f"{passed}/{total} passed ({pct_str}%)"
            if failed:
                summary_cell += f", {failed} failed"
            if skipped:
                summary_cell += f", {skipped} skipped"
        else:
            summary_cell = "0 executed"

        lines.extend([
            f"   * - {comp_link}",
            f"     - ``{raw_ver}``",
            f"     - ``{short_code}``",
            f"     - {freshness}",
            f"     - ``{ts}``",
            f"     - {summary_cell}",
        ])

        # Emit metamodel-compliant ver_report (VREP__) need
        vrep_id = f"VREP__{short_name}__{semver.replace('.', '_')}"
        vrep_status = "valid" if (total > 0 and failed == 0 and not git_dirty) else "draft"
        cov = payload.get("coverage") or {}
        env_str = str(payload.get("environment") or "unknown")
        runner_str = str(payload.get("runner") or payload.get("source_kind") or "recorded")

        if short_name == "e2e":
            belongs_to_target = "SYS_ARC__system__deployment"
        elif short_name == "hardware":
            belongs_to_target = "HW_COMP__control_cabinet"
        else:
            belongs_to_target = f"MOD__{short_name}"
        blk = [
            f".. ver_report:: Release Verification Summary {repo_name} {semver}",
            f"   :id: {vrep_id}",
            f"   :status: {vrep_status}",
            f"   :release_version: {semver}",
            f"   :belongs_to: {belongs_to_target}",
            f"   :report_artifact: docs/test_results/latest.json",
            f"   :version: 1",
            f"   :collapse: true",
        ]
        if pct_str:
            blk.insert(4, f"   :tests_passed_percent: {pct_str}")
        if cov.get("tarpaulin_percent") is not None:
            blk.insert(4, f"   :line_coverage_tarpaulin_percent: {cov['tarpaulin_percent']}")
        if cov.get("llvm_cov_percent") is not None:
            blk.insert(4, f"   :line_coverage_llvm_percent: {cov['llvm_cov_percent']}")
        blk.extend([
            "",
            f"   Recorded at ``{ts}`` on ``{env_str}`` (code commit ``{short_code}``, "
            f"freshness: {freshness}) via ``{runner_str}`` — {summary_cell}.",
            "",
        ])
        vrep_blocks.extend(blk)

    lines.append("")
    if vrep_blocks:
        lines.extend([
            "Recorded Release Verification Reports (``VREP__``)",
            "--------------------------------------------------",
            "",
            *vrep_blocks,
        ])
    return "\n".join(lines)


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
                        desc = (
                            extract_test_description(lines, decl_line, rel_file)
                            if kind in ("utest", "itest")
                            else ""
                        )
                        grouped[key] = TraceEntry(
                            kind=kind,
                            rel_file=rel_file,
                            line=decl_line,
                            symbol=symbol,
                            description=desc,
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
                    desc = (
                        extract_test_description(lines, decl_line, rel_file)
                        if kind in ("utest", "itest")
                        else ""
                    )
                    grouped[key] = TraceEntry(
                        kind=kind,
                        rel_file=rel_file,
                        line=decl_line,
                        symbol=symbol,
                        description=desc,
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
                    desc = (
                        extract_test_description(lines, decl_line, rel_file)
                        if kind in ("utest", "itest")
                        else ""
                    )
                    grouped[key] = TraceEntry(
                        kind=kind,
                        rel_file=rel_file,
                        line=decl_line,
                        symbol=symbol,
                        description=desc,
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

            # Also aggregate by <testcase classname="..."> so engines that wrap
            # multiple classes in one suite (e.g. Preview Screenshot Test Engine)
            # map cleanly to their Kotlin test class names.
            by_class: dict[str, list[tuple[str, str]]] = {}
            for tc in suite.findall("testcase"):
                cname = tc.attrib.get("classname", "")
                if not cname:
                    continue
                fail_el = tc.find("failure")
                err_el = tc.find("error")
                skip_el = tc.find("skipped")
                if fail_el is not None:
                    tc_res = ("failed", (fail_el.attrib.get("message") or fail_el.text or "").strip())
                elif err_el is not None:
                    tc_res = ("failed", (err_el.attrib.get("message") or err_el.text or "").strip())
                elif skip_el is not None:
                    tc_res = ("skipped", (skip_el.attrib.get("message") or "").strip())
                else:
                    tc_res = ("passed", "")
                by_class.setdefault(cname, []).append(tc_res)

            for cname, tc_list in by_class.items():
                csimple = cname.split(".")[-1]
                failed_tc = [r for r in tc_list if r[0] == "failed"]
                skipped_tc = [r for r in tc_list if r[0] == "skipped"]
                if failed_tc:
                    cstatus = ("failed", f"{len(failed_tc)} failure(s) of {len(tc_list)} tests")
                elif len(skipped_tc) == len(tc_list):
                    cstatus = ("skipped", f"all {len(tc_list)} tests skipped")
                else:
                    cstatus = ("passed", "")
                for key in (cname, csimple):
                    if key:
                        results[key] = cstatus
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
                    description=extract_test_description(lines, 1, rel_file),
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
                        description=extract_test_description(lines, decl_line, rel_file),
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
    display_name = DISPLAY_NAMES.get(short_name, repo_name)
    title = (
        f"Auto-Extracted {display_name} Implementation & Test Traces"
        if has_tests
        else f"Auto-Extracted {display_name} Implementation Traces"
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
            append_rst_description(lines, e.description)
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
            append_rst_description(lines, e.description)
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
        "============================================================",
        "Auto-Extracted Core Application Implementation & Test Traces",
        "============================================================",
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
        append_rst_description(lines, e.description)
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
        append_rst_description(lines, e.description)
        lines.append("")

    counts = {
        "impl": len(impls),
        "utest": len(utests),
        "itest": len(itests),
    }
    return "\n".join(lines), counts


def parse_valid_sys_req_ids(sys_req_rst: Path) -> set[str]:
    """Extract all valid ``SYS_REQ__*`` IDs from ``docs/system/requirements.rst``."""
    ids: set[str] = set()
    if not sys_req_rst.exists():
        return ids
    text = sys_req_rst.read_text(encoding="utf-8")
    for m in re.finditer(r"^\s*:id:\s*(SYS_REQ__[a-z0-9_]+__[a-z0-9_]+)\s*$", text, re.M):
        ids.add(m.group(1))
    return ids


def scan_system_e2e_traces(
    android_dir: Path,
    valid_sys_ids: set[str],
) -> tuple[list[TraceEntry], list[str]]:
    """Scan KMP ``shared/src/jvmTest/**/e2e/*.kt`` for ``[stest->SYS_REQ__...]`` tags."""
    entries: list[TraceEntry] = []
    errors: list[str] = []
    e2e_root = android_dir / "shared" / "src" / "jvmTest" / "kotlin"
    if not e2e_root.exists():
        return entries, errors

    kt_files = sorted(p for p in e2e_root.rglob("*.kt") if "e2e" in p.parts)
    for kt_file in kt_files:
        rel_file = kt_file.relative_to(android_dir).as_posix()
        lines = kt_file.read_text(encoding="utf-8").splitlines()
        grouped: OrderedDict[tuple[str, int], list[str]] = OrderedDict()

        for idx, line in enumerate(lines):
            matches = SYSTEM_TRACE_TAG_RE.findall(line)
            if not matches:
                continue
            symbol, sym_line = resolve_kotlin_symbol(lines, idx)
            key = (symbol, sym_line)
            bucket = grouped.setdefault(key, [])
            for target_id in matches:
                if valid_sys_ids and target_id not in valid_sys_ids:
                    errors.append(
                        f"{rel_file}:{idx + 1}: unknown system requirement ID '{target_id}'"
                    )
                elif target_id not in bucket:
                    bucket.append(target_id)

        for (symbol, sym_line), targets in grouped.items():
            if targets:
                entries.append(
                    TraceEntry(
                        kind="stest",
                        rel_file=rel_file,
                        line=sym_line,
                        symbol=symbol,
                        targets=targets,
                        description=extract_test_description(lines, sym_line, rel_file),
                    )
                )

    return entries, errors


def render_system_e2e_traces_inc(
    entries: list[TraceEntry],
    junit_results: dict[str, tuple[str, str]],
    github_ref: str,
) -> str:
    """Render Level-1 ``TC__sys__*`` system E2E test_case needs into an RST include."""
    if not entries:
        return (
            ".. note::\n\n"
            "   No Level-1 ``[stest->SYS_REQ__...]`` traces were found during this build.\n"
        )

    github_base = f"https://github.com/aquariumcontrol/aquariumcontrol-android/blob/{github_ref}"
    used_ids: set[str] = set()
    lines: list[str] = []

    for e in entries:
        sym_clean = sanitize_ident(e.symbol)
        cand = f"TC__sys__{sym_clean}"
        if cand in used_ids:
            cand = f"{cand}_l{e.line}"
        used_ids.add(cand)
        url = f"{github_base}/{e.rel_file}#L{e.line}"
        res_status, res_text = junit_results.get(e.symbol) or ("not_run", "")
        lines.extend([
            f".. test_case:: {e.symbol}",
            f"   :id: {cand}",
            f"   :repo: aquariumcontrol-e2e",
            f"   :test_level: system",
            f"   :framework: junit_gradle",
            f"   :name: {e.symbol}",
            f"   :file: {e.rel_file}",
            f"   :line: {e.line}",
            f"   :result: {res_status}",
            f"   :testlink: {url}",
            f"   :fully_verifies: {', '.join(e.targets)}",
            f"   :tags: system_e2e",
            f"   :version: 1",
            f"   :collapse: true",
        ])
        if res_text:
            clean_msg = " ".join(res_text.splitlines())[:200]
            lines.append(f"   :result_text: {clean_msg}")
        append_rst_description(lines, e.description)
        lines.append("")

    return "\n".join(lines)


def write_missing_repo_placeholder(
    stage_dir: Path,
    repo_name: str,
    env_var: str,
    expected_path: Path,
) -> None:
    """Create a minimal placeholder when a component repo is not checked out."""
    stage_dir.mkdir(parents=True, exist_ok=True)
    title = DISPLAY_NAMES.get(stage_dir.name, repo_name)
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
    hw_ids: set[str] = set()
    req_dir = stage_dir / "requirements"
    if req_dir.exists():
        for rst in sorted(req_dir.rglob("*.rst")):
            hw_ids.update(re.findall(r":id:\s*(HW_REQ__[a-z0-9_]+__[a-z0-9_]+)", rst.read_text(encoding="utf-8")))
    if hw_ids and not sw_ids:
        print(f"[sync_components] Synced {repo_name}: {len(hw_ids)} hw_req")
    else:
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
    default_e2e = os.environ.get(
        "AQUARIUMCONTROL_E2E_DIR",
        str((DOC_REPO_ROOT.parent / "aquariumcontrol-e2e").resolve()),
    )
    default_hardware = os.environ.get(
        "AQUARIUMCONTROL_HARDWARE_DIR",
        str((DOC_REPO_ROOT.parent / "aquariumcontrol-hardware").resolve()),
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
        "--e2e-dir",
        type=Path,
        default=Path(default_e2e),
        help="Path to local aquariumcontrol-e2e checkout (default: ../aquariumcontrol-e2e)",
    )
    parser.add_argument(
        "--hardware-dir",
        type=Path,
        default=Path(default_hardware),
        help="Path to local aquariumcontrol-hardware checkout (default: ../aquariumcontrol-hardware)",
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
        "--ios-xcresult-json",
        type=Path,
        default=None,
        help="Optional xcrun xcresulttool JSON export to populate iOS XCTest results",
    )
    parser.add_argument(
        "--e2e-junit-dir",
        type=Path,
        default=None,
        help="Optional JUnit XML directory from aquariumcontrol-e2e to populate TC__sys__* results",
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

    recorded_summaries: list[tuple[str, str, Path, dict | None]] = []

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
            recorded_summaries.append(("core", "aquariumcontrol-core", core_dir, None))
        else:
            print(f"[sync_components] ERROR: {core_docs_src} does not exist.", file=sys.stderr)
            return 1
    else:
        shutil.copytree(core_docs_src, core_stage)

        valid_sw_ids = parse_valid_sw_req_ids(core_stage / "requirements")
        entries, errors = scan_rust_traces(core_dir, valid_sw_ids)
        core_payload, core_recorded = load_recorded_test_results(core_dir)
        junit_results = {**core_recorded, **load_junit_results(args.junit_xml)}
        apply_results_to_manual_verification_rst(core_stage / "verification.rst", junit_results)
        recorded_summaries.append(("core", "aquariumcontrol-core", core_dir, core_payload))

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
            recorded_summaries.append(("relayactuator", "aquariumcontrol-relayactuator", ra_dir, None))
        else:
            print(f"[sync_components] ERROR: {ra_docs_src} does not exist.", file=sys.stderr)
            return 1
    else:
        shutil.copytree(ra_docs_src, ra_stage)

        ra_sw_ids = parse_valid_sw_req_ids(ra_stage / "requirements")
        ra_impl_entries, ra_impl_errors = scan_cpp_traces(ra_dir, ra_sw_ids)
        ra_test_entries, ra_test_errors = scan_python_test_traces(ra_dir, ra_sw_ids)
        ra_errors = ra_impl_errors + ra_test_errors
        ra_payload, ra_recorded = load_recorded_test_results(ra_dir)
        ra_junit_results = {**ra_recorded, **load_junit_results(args.relayactuator_junit_xml)}
        apply_results_to_manual_verification_rst(ra_stage / "verification.rst", ra_junit_results)
        recorded_summaries.append(("relayactuator", "aquariumcontrol-relayactuator", ra_dir, ra_payload))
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
    db_dir = args.database_dir.resolve()
    if sync_plain_docs_repo(
        repo_dir=db_dir,
        stage_name="database",
        repo_name="aquariumcontrol-database",
        env_var="AQUARIUMCONTROL_DATABASE_DIR",
        allow_missing=args.allow_missing,
    ) != 0:
        return 1
    db_payload, db_recorded = load_recorded_test_results(db_dir)
    apply_results_to_manual_verification_rst(STAGING_ROOT / "database" / "verification.rst", db_recorded)
    recorded_summaries.append(("database", "aquariumcontrol-database", db_dir, db_payload))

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
            recorded_summaries.append(("api", "aquariumcontrol-api", api_dir, None))
        else:
            print(f"[sync_components] ERROR: {api_docs_src} does not exist.", file=sys.stderr)
            return 1
    else:
        shutil.copytree(api_docs_src, api_stage)

        api_sw_ids = parse_valid_sw_req_ids(api_stage / "requirements")
        api_impl_entries, api_impl_errors = scan_php_traces(api_dir, api_sw_ids)
        api_test_entries, api_test_errors = scan_hurl_traces(api_dir, api_sw_ids)
        api_errors = api_impl_errors + api_test_errors
        api_payload, api_recorded = load_recorded_test_results(api_dir)
        api_junit_results = {**api_recorded, **load_junit_results(args.api_junit_xml)}
        recorded_summaries.append(("api", "aquariumcontrol-api", api_dir, api_payload))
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
            recorded_summaries.append(("website", "aquariumcontrol-website", web_dir, None))
        else:
            print(f"[sync_components] ERROR: {web_docs_src} does not exist.", file=sys.stderr)
            return 1
    else:
        shutil.copytree(web_docs_src, web_stage)

        web_sw_ids = parse_valid_sw_req_ids(web_stage / "requirements")
        web_entries, web_errors = scan_html_js_traces(web_dir, web_sw_ids)
        web_payload, web_recorded = load_recorded_test_results(web_dir)
        apply_results_to_manual_verification_rst(web_stage / "verification.rst", web_recorded)
        recorded_summaries.append(("website", "aquariumcontrol-website", web_dir, web_payload))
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
            recorded_summaries.append(("android", "aquariumcontrol-android", android_dir, None))
        else:
            print(f"[sync_components] ERROR: {android_docs_src} does not exist.", file=sys.stderr)
            return 1
    else:
        shutil.copytree(android_docs_src, android_stage)

        android_sw_ids = parse_valid_sw_req_ids(android_stage / "requirements")
        android_entries, android_errors = scan_kotlin_traces(android_dir, android_sw_ids)
        android_payload, android_recorded = load_recorded_test_results(android_dir)
        android_junit = {**android_recorded, **load_gradle_junit_results(args.android_junit_dir)}
        recorded_summaries.append(("android", "aquariumcontrol-android", android_dir, android_payload))
        android_traces_rst, android_counts = render_impl_generated_traces_rst(
            repo_name="aquariumcontrol-android",
            short_name="android",
            language="kotlin",
            entries=android_entries,
            github_ref=args.github_ref,
            utest_framework="junit_gradle",
            itest_framework="junit_gradle",
            junit_results=android_junit,
        )
        (android_stage / "generated_traces.rst").write_text(android_traces_rst, encoding="utf-8")

        print(
            f"[sync_components] Synced aquariumcontrol-android: "
            f"{len(android_sw_ids)} sw_req, "
            f"{android_counts['impl']} code_impl, "
            f"{android_counts['utest']} unit test_case, "
            f"{android_counts['itest']} integration test_case"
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
            recorded_summaries.append(("ios", "aquariumcontrol-ios", ios_dir, None))
        else:
            print(f"[sync_components] ERROR: {ios_docs_src} does not exist.", file=sys.stderr)
            return 1
    else:
        shutil.copytree(ios_docs_src, ios_stage)

        ios_sw_ids = parse_valid_sw_req_ids(ios_stage / "requirements")
        ios_entries, ios_errors = scan_swift_traces(ios_dir, ios_sw_ids)
        ios_payload, ios_recorded = load_recorded_test_results(ios_dir)
        ios_results = {**ios_recorded, **load_ios_xcresult_json(args.ios_xcresult_json)}
        recorded_summaries.append(("ios", "aquariumcontrol-ios", ios_dir, ios_payload))
        ios_traces_rst, ios_counts = render_impl_generated_traces_rst(
            repo_name="aquariumcontrol-ios",
            short_name="ios",
            language="swift",
            entries=ios_entries,
            github_ref=args.github_ref,
            utest_framework="xctest",
            junit_results=ios_results,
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

    # 8. Sync aquariumcontrol-hardware (physical hardware docs, photos & schematics)
    hw_dir = args.hardware_dir.resolve()
    if sync_plain_docs_repo(
        repo_dir=hw_dir,
        stage_name="hardware",
        repo_name="aquariumcontrol-hardware",
        env_var="AQUARIUMCONTROL_HARDWARE_DIR",
        allow_missing=args.allow_missing,
    ) != 0:
        return 1
    hw_payload, hw_recorded = load_recorded_test_results(hw_dir)
    apply_results_to_manual_verification_rst(STAGING_ROOT / "hardware" / "verification.rst", hw_recorded)
    recorded_summaries.append(("hardware", "aquariumcontrol-hardware", hw_dir, hw_payload))

    # 9. Extract Level-1 cross-repository system E2E traces (TC__sys__*)
    e2e_dir: Path = args.e2e_dir.resolve()
    valid_sys_ids = parse_valid_sys_req_ids(DOC_REPO_ROOT / "docs" / "system" / "requirements.rst")
    e2e_entries, e2e_errors = scan_system_e2e_traces(android_dir, valid_sys_ids)
    e2e_payload, e2e_recorded = load_recorded_test_results(e2e_dir)
    e2e_junit = {**e2e_recorded, **load_gradle_junit_results(args.e2e_junit_dir)}
    recorded_summaries.append(("e2e", "aquariumcontrol-e2e", e2e_dir, e2e_payload))
    STAGING_ROOT.mkdir(parents=True, exist_ok=True)
    (STAGING_ROOT / "system_e2e_traces.inc").write_text(
        render_system_e2e_traces_inc(e2e_entries, e2e_junit, args.github_ref),
        encoding="utf-8",
    )
    print(f"[sync_components] Synced aquariumcontrol-e2e: {len(e2e_entries)} system test_case")
    if e2e_errors:
        print(
            f"[sync_components] ERROR: {len(e2e_errors)} system E2E trace error(s):",
            file=sys.stderr,
        )
        for item in e2e_errors[:20]:
            print(f"  - {item}", file=sys.stderr)
        return 1

    # 9. Emit cross-repository verification summary & VREP__ needs
    summary_rst = render_verification_summary_rst(recorded_summaries)
    (STAGING_ROOT / "verification_summary.inc").write_text(summary_rst, encoding="utf-8")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
