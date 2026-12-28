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

"""Record version-linked test results for any AquariumControl repository.

Writes a standardized JSON artifact to ``<repo>/docs/test_results/latest.json``
(and optionally ``<repo>/docs/test_results/<version>.json`` with ``--snapshot``)
so ``scripts/sync_components.py`` can populate live ``TC__*`` pass/fail results,
emit ``VREP__*`` release verification reports, and detect stale results whenever
non-``docs/`` source code changes after the last recorded test run.

Supported input modes (can be run independently per repository on any host):
  * ``--junit <file_or_dir>``      — Cargo nextest, Hurl, pytest, or Gradle TEST-*.xml directory
  * ``--xcresult <bundle_or_json>``— Xcode ``.xcresult`` bundle or exported ``xcresulttool`` JSON
  * ``--manual``                   — Interactive CLI checklist for manual ``TC__*`` cases in
                                     ``<repo>/docs/verification.rst`` (or non-interactive via
                                     repeated ``--set TC__id=passed``)
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

DOC_REPO_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = DOC_REPO_ROOT.parent

REPO_MAP = {
    "core": "aquariumcontrol-core",
    "relayactuator": "aquariumcontrol-relayactuator",
    "database": "aquariumcontrol-database",
    "api": "aquariumcontrol-api",
    "website": "aquariumcontrol-website",
    "android": "aquariumcontrol-android",
    "ios": "aquariumcontrol-ios",
    "hardware": "aquariumcontrol-hardware",
    "e2e": "aquariumcontrol-e2e",
}

SEMVER_RE = re.compile(r"^v?(\d+)\.(\d+)(?:\.(\d+))?")
VALID_RESULTS = {"passed", "failed", "skipped", "not_run"}


def normalize_semver(raw: str | None) -> str:
    """Normalize a version string such as ``0.24.0`` or ``1.1`` into ``vX.Y.Z``."""
    if raw:
        m = SEMVER_RE.match(raw.strip())
        if m:
            major, minor, patch = m.group(1), m.group(2), m.group(3) or "0"
            return f"v{int(major)}.{int(minor)}.{int(patch)}"
    return "v0.0.0"


def run_git(repo_dir: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.stdout.strip() if proc.returncode == 0 else ""


def detect_version(short_repo: str, repo_dir: Path) -> tuple[str, str]:
    """Return ``(raw_version, normalized_semver)`` from the repository's native version source."""
    raw = ""
    if short_repo == "core":
        cargo_toml = repo_dir / "Cargo.toml"
        if cargo_toml.exists():
            m = re.search(r'(?m)^version\s*=\s*"([^"]+)"', cargo_toml.read_text(encoding="utf-8"))
            if m:
                raw = m.group(1)
    elif short_repo == "android":
        gradle = repo_dir / "app" / "build.gradle.kts"
        if gradle.exists():
            m = re.search(r'versionName\s*=\s*"([^"]+)"', gradle.read_text(encoding="utf-8"))
            if m:
                raw = m.group(1)
    elif short_repo == "ios":
        pbx = repo_dir / "AquariumControl.xcodeproj" / "project.pbxproj"
        if pbx.exists():
            m = re.search(r"MARKETING_VERSION\s*=\s*([0-9.]+)\s*;", pbx.read_text(encoding="utf-8"))
            if m:
                raw = m.group(1)

    if not raw:
        tag = run_git(repo_dir, "describe", "--tags", "--abbrev=0")
        if tag:
            raw = tag

    semver = normalize_semver(raw)
    return (raw or semver), semver


def detect_git_provenance(repo_dir: Path) -> dict[str, object]:
    """Capture exact HEAD commit, latest non-docs code commit, and dirty flag."""
    head = run_git(repo_dir, "rev-parse", "HEAD")
    code_commit = run_git(repo_dir, "log", "-1", "--format=%H", "--", ".", ":(exclude)docs")
    if not code_commit:
        code_commit = head
    dirty_out = run_git(repo_dir, "status", "--porcelain", "--", ".", ":(exclude)docs")
    branch = run_git(repo_dir, "rev-parse", "--abbrev-ref", "HEAD")
    return {
        "git_branch": branch or "unknown",
        "git_commit": head or "unknown",
        "code_commit": code_commit or "unknown",
        "git_dirty": bool(dirty_out),
    }


def parse_junit_input(junit_path: Path) -> tuple[dict[str, dict[str, str]], dict[str, int]]:
    """Parse a JUnit XML file or Gradle directory into per-case results and summary counts."""
    if not junit_path.exists():
        raise FileNotFoundError(f"JUnit path does not exist: {junit_path}")

    cases: dict[str, dict[str, str]] = {}
    summary = {"total": 0, "passed": 0, "failed": 0, "skipped": 0}

    xml_files = [junit_path] if junit_path.is_file() else sorted(junit_path.rglob("TEST-*.xml"))
    if not xml_files and junit_path.is_dir():
        xml_files = sorted(junit_path.rglob("*.xml"))

    if not xml_files:
        raise FileNotFoundError(f"No JUnit XML files found under {junit_path}")

    for xf in xml_files:
        try:
            root = ET.parse(xf).getroot()
        except ET.ParseError:
            continue

        # Record suite-level entries (needed for Gradle class-level TC__android_utest__*)
        suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
        for suite in suites:
            sname = suite.attrib.get("name", "")
            if sname and "." in sname:
                simple = sname.split(".")[-1]
                failures = int(suite.attrib.get("failures", "0") or 0)
                errors_cnt = int(suite.attrib.get("errors", "0") or 0)
                skipped = int(suite.attrib.get("skipped", "0") or 0)
                tests = int(suite.attrib.get("tests", "0") or 0)
                if tests > 0:
                    if failures > 0 or errors_cnt > 0:
                        st = "failed"
                        msg = f"{failures} failure(s), {errors_cnt} error(s) of {tests} tests"
                    elif skipped == tests:
                        st = "skipped"
                        msg = f"all {tests} tests skipped"
                    else:
                        st = "passed"
                        msg = ""
                    for key in (sname, simple):
                        cases[key] = {"result": st, "message": msg}

            # Also aggregate by <testcase classname="..."> so engines that wrap
            # multiple classes in one suite (e.g. Preview Screenshot Test Engine)
            # map cleanly to their Kotlin test class names.
            by_class: dict[str, list[str]] = {}
            for tc in suite.findall("testcase"):
                cname = tc.attrib.get("classname", "")
                if not cname or "." not in cname:
                    continue
                if tc.find("failure") is not None or tc.find("error") is not None:
                    tc_st = "failed"
                elif tc.find("skipped") is not None:
                    tc_st = "skipped"
                else:
                    tc_st = "passed"
                by_class.setdefault(cname, []).append(tc_st)

            for cname, statuses in by_class.items():
                csimple = cname.split(".")[-1]
                failed_cnt = statuses.count("failed")
                skipped_cnt = statuses.count("skipped")
                if failed_cnt > 0:
                    cst = "failed"
                    cmsg = f"{failed_cnt} failure(s) of {len(statuses)} tests"
                elif skipped_cnt == len(statuses):
                    cst = "skipped"
                    cmsg = f"all {len(statuses)} tests skipped"
                else:
                    cst = "passed"
                    cmsg = ""
                for key in (cname, csimple):
                    cases[key] = {"result": cst, "message": cmsg}

        for tc in root.iter("testcase"):
            name = tc.attrib.get("name", "")
            tc_id = tc.attrib.get("id", "")
            short_name = name.split("::")[-1] if name else ""
            if tc.find("failure") is not None or tc.find("error") is not None:
                node = tc.find("failure") if tc.find("failure") is not None else tc.find("error")
                msg = (node.attrib.get("message", "") if node is not None else "").strip()
                st = "failed"
                summary["failed"] += 1
            elif tc.find("skipped") is not None:
                node = tc.find("skipped")
                msg = (node.attrib.get("message", "") if node is not None else "").strip()
                st = "skipped"
                summary["skipped"] += 1
            else:
                msg = ""
                st = "passed"
                summary["passed"] += 1
            summary["total"] += 1

            record = {"result": st, "message": " ".join(msg.splitlines())[:200]}
            for key in (
                short_name,
                name,
                tc_id,
                Path(name).name if name else "",
                Path(tc_id).name if tc_id else "",
            ):
                if key:
                    cases[key] = record

    return cases, summary


def _map_xcode_result(raw: str) -> str:
    val = (raw or "").strip().lower()
    if val in ("passed", "success"):
        return "passed"
    if val in ("failed", "failure"):
        return "failed"
    if val in ("skipped", "expected failure"):
        return "skipped"
    return "not_run"


def parse_xcresult_input(xcresult_path: Path) -> tuple[dict[str, dict[str, str]], dict[str, int]]:
    """Parse an Xcode ``.xcresult`` bundle or exported ``xcresulttool`` JSON file."""
    if not xcresult_path.exists():
        raise FileNotFoundError(f"xcresult path does not exist: {xcresult_path}")

    if xcresult_path.is_dir() or xcresult_path.suffix == ".xcresult":
        xcrun = shutil.which("xcrun")
        if not xcrun:
            raise RuntimeError(
                "xcrun is required to inspect .xcresult bundles (run on macOS with Xcode CLI tools, "
                "or pass an already-exported JSON file)."
            )
        proc = subprocess.run(
            [xcrun, "xcresulttool", "get", "test-results", "tests", "--path", str(xcresult_path), "--compact"],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"xcresulttool failed ({proc.returncode}): {proc.stderr.strip()}")
        data = json.loads(proc.stdout)
    else:
        data = json.loads(xcresult_path.read_text(encoding="utf-8"))

    cases: dict[str, dict[str, str]] = {}
    summary = {"total": 0, "passed": 0, "failed": 0, "skipped": 0}

    def walk(node: dict) -> None:
        ntype = (node.get("nodeType") or "").lower()
        name = node.get("name") or ""
        raw_res = node.get("result") or ""
        mapped = _map_xcode_result(raw_res)

        # Record XCTestCase suite classes (matching TC__ios_utest__* class-level traces)
        if ("suite" in ntype or "class" in ntype) and name and mapped != "not_run":
            cases[name] = {"result": mapped, "message": ""}

        if ntype == "test case" and name:
            clean_name = name.rstrip("()")
            msg = ""
            for child in node.get("children") or []:
                if (child.get("nodeType") or "").lower() in ("failure message", "failure"):
                    msg = (child.get("name") or "").strip()
                    break
            cases[clean_name] = {"result": mapped, "message": msg[:200]}
            summary["total"] += 1
            if mapped in summary:
                summary[mapped] += 1

        for child in node.get("children") or []:
            if isinstance(child, dict):
                walk(child)

    for top in data.get("testNodes") or []:
        if isinstance(top, dict):
            walk(top)

    return cases, summary


def parse_manual_test_cases(repo_dir: Path) -> list[tuple[str, str]]:
    """Extract manual ``(id, title)`` test cases from ``<repo>/docs/verification.rst``."""
    ver_file = repo_dir / "docs" / "verification.rst"
    if not ver_file.exists():
        return []
    text = ver_file.read_text(encoding="utf-8")
    blocks = re.split(r"(?m)(?=^\.\. test_case::)", text)
    found: list[tuple[str, str]] = []
    for blk in blocks:
        if not blk.startswith(".. test_case::"):
            continue
        title = blk.splitlines()[0].split(".. test_case::", 1)[1].strip()
        m_id = re.search(r"^\s*:id:\s*(\S+)", blk, re.M)
        m_lvl = re.search(r"^\s*:test_level:\s*(\S+)", blk, re.M)
        if m_id and m_lvl and m_lvl.group(1) == "manual":
            found.append((m_id.group(1), title))
    return found


def collect_manual_results(
    repo_dir: Path,
    preset_entries: list[str],
) -> tuple[dict[str, dict[str, str]], dict[str, int]]:
    """Record manual test case outcomes via ``--set`` flags or interactive prompts."""
    manual_tcs = parse_manual_test_cases(repo_dir)
    if not manual_tcs:
        raise RuntimeError(f"No manual test_case directives found in {repo_dir / 'docs' / 'verification.rst'}")

    cases: dict[str, dict[str, str]] = {}
    summary = {"total": 0, "passed": 0, "failed": 0, "skipped": 0}

    preset_map: dict[str, tuple[str, str]] = {}
    for item in preset_entries:
        if "=" not in item:
            raise ValueError(f"Invalid --set entry {item!r}; expected TC__id=passed|failed|skipped[:note]")
        tc_id, val = item.split("=", 1)
        if ":" in val:
            st, note = val.split(":", 1)
        else:
            st, note = val, ""
        st = st.strip().lower()
        if st not in VALID_RESULTS:
            raise ValueError(f"Invalid result {st!r} for {tc_id}; expected one of {sorted(VALID_RESULTS)}")
        preset_map[tc_id.strip()] = (st, note.strip())

    if preset_map:
        for tc_id, _title in manual_tcs:
            if tc_id in preset_map:
                st, note = preset_map[tc_id]
                cases[tc_id] = {"result": st, "message": note}
                if st != "not_run":
                    summary["total"] += 1
                    summary[st] += 1
        return cases, summary

    print(f"\nInteractive manual verification checklist for {repo_dir.name} ({len(manual_tcs)} cases):")
    for idx, (tc_id, title) in enumerate(manual_tcs, 1):
        print(f"\n[{idx}/{len(manual_tcs)}] {tc_id}: {title}")
        while True:
            ans = input("  Result ([p]ass / [f]ail / [s]kip / [n]ot_run): ").strip().lower()
            mapping = {
                "p": "passed",
                "pass": "passed",
                "passed": "passed",
                "f": "failed",
                "fail": "failed",
                "failed": "failed",
                "s": "skipped",
                "skip": "skipped",
                "skipped": "skipped",
                "n": "not_run",
                "not_run": "not_run",
            }
            if ans in mapping:
                st = mapping[ans]
                break
            print("  Please enter p, f, s, or n.")
        note = input("  Optional note (Enter to skip): ").strip()
        cases[tc_id] = {"result": st, "message": note}
        if st != "not_run":
            summary["total"] += 1
            summary[st] += 1

    return cases, summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo",
        required=True,
        choices=sorted(REPO_MAP.keys()),
        help="Short component repository name (core, relayactuator, database, api, website, android, ios).",
    )
    parser.add_argument(
        "--repo-dir",
        type=Path,
        default=None,
        help="Optional explicit path to the component repository (default: ../aquariumcontrol-<repo>).",
    )
    parser.add_argument(
        "--junit",
        type=Path,
        default=None,
        help="JUnit XML file (cargo nextest, Hurl, pytest) or Gradle directory containing TEST-*.xml.",
    )
    parser.add_argument(
        "--xcresult",
        type=Path,
        default=None,
        help="Xcode .xcresult bundle or exported xcresulttool JSON file (for ios).",
    )
    parser.add_argument(
        "--manual",
        action="store_true",
        help="Record manual test_case outcomes from <repo>/docs/verification.rst.",
    )
    parser.add_argument(
        "--set",
        dest="preset_entries",
        action="append",
        default=[],
        help="Non-interactive manual result override: --set TC__id=passed[:note] (repeatable).",
    )
    parser.add_argument(
        "--merge",
        action="store_true",
        help="Merge newly recorded cases into existing docs/test_results/latest.json.",
    )
    parser.add_argument(
        "--version",
        default="",
        help="Override detected version string (e.g. v1.2.0).",
    )
    parser.add_argument(
        "--runner",
        default="",
        help="Command string used to execute the test suite (recorded as metadata).",
    )
    parser.add_argument(
        "--environment",
        default="",
        help="Execution environment label (default: auto-detected OS/release/arch).",
    )
    parser.add_argument(
        "--tarpaulin-percent",
        type=float,
        default=None,
        help="Optional cargo-tarpaulin line coverage percentage.",
    )
    parser.add_argument(
        "--llvm-cov-percent",
        type=float,
        default=None,
        help="Optional cargo-llvm-cov line coverage percentage.",
    )
    parser.add_argument(
        "--snapshot",
        action="store_true",
        help="Also write an immutable versioned copy docs/test_results/<version>.json.",
    )
    args = parser.parse_args()

    sources_selected = sum(bool(x) for x in (args.junit, args.xcresult, args.manual))
    if sources_selected != 1:
        parser.error("Specify exactly one of --junit, --xcresult, or --manual.")

    repo_name = REPO_MAP[args.repo]
    repo_dir = (args.repo_dir or (WORKSPACE_ROOT / repo_name)).resolve()
    if not repo_dir.exists():
        print(f"[record_test_results] ERROR: repository directory not found: {repo_dir}", file=sys.stderr)
        return 1

    if args.junit:
        cases, summary = parse_junit_input(args.junit.resolve())
        source_kind = "junit"
    elif args.xcresult:
        cases, summary = parse_xcresult_input(args.xcresult.resolve())
        source_kind = "xcresult"
    else:
        cases, summary = collect_manual_results(repo_dir, args.preset_entries)
        source_kind = "manual"

    raw_ver, semver = detect_version(args.repo, repo_dir)
    if args.version:
        raw_ver = args.version.strip()
        semver = normalize_semver(raw_ver)

    prov = detect_git_provenance(repo_dir)
    env_label = args.environment.strip() or f"{platform.system()} {platform.release()} ({platform.machine()})"
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    out_dir = repo_dir / "docs" / "test_results"
    out_dir.mkdir(parents=True, exist_ok=True)
    latest_path = out_dir / "latest.json"

    merged_cases: dict[str, dict[str, str]] = {}
    coverage: dict[str, float] = {}
    if args.merge and latest_path.exists():
        prev = json.loads(latest_path.read_text(encoding="utf-8"))
        merged_cases.update(prev.get("cases") or {})
        coverage.update(prev.get("coverage") or {})
    merged_cases.update(cases)

    if args.tarpaulin_percent is not None:
        coverage["tarpaulin_percent"] = round(args.tarpaulin_percent, 2)
    if args.llvm_cov_percent is not None:
        coverage["llvm_cov_percent"] = round(args.llvm_cov_percent, 2)

    # Recompute summary over merged cases when --merge is used
    if args.merge:
        # Count distinct outcomes conservatively across manual + primary test records
        summary = {
            "total": sum(1 for v in merged_cases.values() if v.get("result") != "not_run"),
            "passed": sum(1 for v in merged_cases.values() if v.get("result") == "passed"),
            "failed": sum(1 for v in merged_cases.values() if v.get("result") == "failed"),
            "skipped": sum(1 for v in merged_cases.values() if v.get("result") == "skipped"),
        }

    payload = {
        "schema_version": 1,
        "repo": repo_name,
        "short_name": args.repo,
        "version": raw_ver,
        "semver": semver,
        **prov,
        "timestamp_utc": now_utc,
        "environment": env_label,
        "source_kind": source_kind,
        "runner": args.runner.strip(),
        "summary": summary,
        "coverage": coverage,
        "cases": merged_cases,
    }

    encoded = json.dumps(payload, indent=2, sort_keys=False) + "\n"
    latest_path.write_text(encoded, encoding="utf-8")
    print(
        f"[record_test_results] Recorded {repo_name} @ {semver} "
        f"(code {str(prov['code_commit'])[:7]}, dirty={prov['git_dirty']}): "
        f"{summary['passed']}/{summary['total']} passed, {summary['failed']} failed, "
        f"{summary['skipped']} skipped -> {latest_path}"
    )

    if args.snapshot:
        snap_path = out_dir / f"{semver}.json"
        snap_path.write_text(encoded, encoding="utf-8")
        print(f"[record_test_results] Wrote version snapshot -> {snap_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
