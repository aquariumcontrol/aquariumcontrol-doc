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

"""Verify that every REST API action referenced by aquariumcontrol-website exists in api.php.

Zero-dependency static contract check between the Vue.js HTML frontend
(``aquariumcontrol-website/*.html``) and the PHP REST API router
(``aquariumcontrol-api/api.php``). Exits non-zero if any frontend page calls an
unknown or misspelled ``action`` parameter.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

DOC_REPO_ROOT = Path(__file__).resolve().parent.parent

API_CASE_RE = re.compile(r"^\s*case\s+['\"]([a-z0-9_]+)['\"]\s*:")

# Patterns matching API actions invoked from aquariumcontrol-website/*.html:
#   - api('load_balling_set_vals') / api(`execute_feed_profile&profileId=${id}`)
#   - api.php?action=load_overview_signals
#   - action: 'load_refill_log'
WEBSITE_ACTION_PATTERNS = [
    re.compile(r"\bapi\(\s*[`\"']([a-z0-9_]+)"),
    re.compile(r"api\.php\?action=([a-z0-9_]+)"),
    re.compile(r"\baction\s*:\s*['\"]([a-z0-9_]+)['\"]"),
]


def extract_api_actions(api_php: Path) -> set[str]:
    actions: set[str] = set()
    for line in api_php.read_text(encoding="utf-8", errors="ignore").splitlines():
        m = API_CASE_RE.match(line)
        if m:
            actions.add(m.group(1))
    return actions


def extract_website_calls(website_dir: Path) -> list[tuple[str, int, str]]:
    calls: list[tuple[str, int, str]] = []
    for html_file in sorted(website_dir.glob("*.html")):
        lines = html_file.read_text(encoding="utf-8", errors="ignore").splitlines()
        for line_no, line in enumerate(lines, start=1):
            seen_on_line: set[str] = set()
            for pat in WEBSITE_ACTION_PATTERNS:
                for m in pat.finditer(line):
                    action = m.group(1)
                    if action not in seen_on_line:
                        seen_on_line.add(action)
                        calls.append((html_file.name, line_no, action))
    return calls


def main() -> int:
    default_website = os.environ.get(
        "AQUARIUMCONTROL_WEBSITE_DIR",
        str((DOC_REPO_ROOT.parent / "aquariumcontrol-website").resolve()),
    )
    default_api = os.environ.get(
        "AQUARIUMCONTROL_API_DIR",
        str((DOC_REPO_ROOT.parent / "aquariumcontrol-api").resolve()),
    )
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--website-dir",
        type=Path,
        default=Path(default_website),
        help="Path to local aquariumcontrol-website checkout (default: ../aquariumcontrol-website)",
    )
    parser.add_argument(
        "--api-dir",
        type=Path,
        default=Path(default_api),
        help="Path to local aquariumcontrol-api checkout (default: ../aquariumcontrol-api)",
    )
    parser.add_argument(
        "--allow-missing",
        action="store_true",
        help="Warn and succeed if either repository is not checked out locally",
    )
    args = parser.parse_args()

    website_dir = args.website_dir.resolve()
    api_php = args.api_dir.resolve() / "api.php"

    if not website_dir.exists() or not api_php.exists():
        msg = (
            f"[check_website_api_contract] Missing inputs "
            f"(website_dir={website_dir.exists()}, api.php={api_php.exists()})"
        )
        if args.allow_missing:
            print(f"WARNING: {msg}; skipping contract check.")
            return 0
        print(f"ERROR: {msg}", file=sys.stderr)
        return 1

    api_actions = extract_api_actions(api_php)
    website_calls = extract_website_calls(website_dir)

    if not website_calls:
        print(
            f"[check_website_api_contract] ERROR: no API action calls found in {website_dir}/*.html",
            file=sys.stderr,
        )
        return 1

    missing = [
        (fname, line_no, action)
        for fname, line_no, action in website_calls
        if action not in api_actions
    ]

    unique_pages = sorted({fname for fname, _, _ in website_calls})
    unique_actions = sorted({action for _, _, action in website_calls})

    if missing:
        print(
            f"[check_website_api_contract] FAIL: {len(missing)} unknown API action(s) referenced by website:",
            file=sys.stderr,
        )
        for fname, line_no, action in missing:
            print(f"  - {fname}:{line_no}: action '{action}' not found in api.php", file=sys.stderr)
        return 1

    print(
        f"[check_website_api_contract] OK: {len(unique_actions)} distinct API actions "
        f"({len(website_calls)} call sites across {len(unique_pages)} HTML pages) "
        f"verified against {len(api_actions)} endpoints in api.php."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
