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

"""Verify that every REST API action in aquariumcontrol-android WebApiUrls.kt exists in api.php.

Zero-dependency static contract check between the Shared KMP module
(``aquariumcontrol-android/shared/.../WebApiUrls.kt``, shared by Android and
iOS) and the PHP REST API router (``aquariumcontrol-api/api.php``). Exits
non-zero if any mobile endpoint references an unknown or misspelled ``action``.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

DOC_REPO_ROOT = Path(__file__).resolve().parent.parent

API_CASE_RE = re.compile(r"^\s*case\s+['\"]([a-z0-9_]+)['\"]\s*:")
WEB_API_URL_RE = re.compile(
    r'const\s+val\s+([A-Z0-9_]+)\s*=\s*"(?:\$\{BASE_URL\}|/api\.php\?action=)([a-z0-9_]+)'
)


def extract_api_actions(api_php: Path) -> set[str]:
    actions: set[str] = set()
    for line in api_php.read_text(encoding="utf-8", errors="ignore").splitlines():
        m = API_CASE_RE.match(line)
        if m:
            actions.add(m.group(1))
    return actions


def extract_android_calls(web_api_urls: Path) -> list[tuple[int, str, str]]:
    calls: list[tuple[int, str, str]] = []
    for line_no, line in enumerate(
        web_api_urls.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1
    ):
        m = WEB_API_URL_RE.search(line)
        if m:
            calls.append((line_no, m.group(1), m.group(2)))
    return calls


def main() -> int:
    default_android = os.environ.get(
        "AQUARIUMCONTROL_ANDROID_DIR",
        str((DOC_REPO_ROOT.parent / "aquariumcontrol-android").resolve()),
    )
    default_api = os.environ.get(
        "AQUARIUMCONTROL_API_DIR",
        str((DOC_REPO_ROOT.parent / "aquariumcontrol-api").resolve()),
    )
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--android-dir",
        type=Path,
        default=Path(default_android),
        help="Path to local aquariumcontrol-android checkout (default: ../aquariumcontrol-android)",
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

    android_dir = args.android_dir.resolve()
    api_php = args.api_dir.resolve() / "api.php"
    web_api_urls = (
        android_dir
        / "shared"
        / "src"
        / "commonMain"
        / "kotlin"
        / "com"
        / "laimburggasse"
        / "aquariumcontrol"
        / "common"
        / "data"
        / "remote"
        / "WebApiUrls.kt"
    )

    if not web_api_urls.exists() or not api_php.exists():
        msg = (
            f"[check_android_api_contract] Missing inputs "
            f"(WebApiUrls.kt={web_api_urls.exists()}, api.php={api_php.exists()})"
        )
        if args.allow_missing:
            print(f"WARNING: {msg}; skipping contract check.")
            return 0
        print(f"ERROR: {msg}", file=sys.stderr)
        return 1

    api_actions = extract_api_actions(api_php)
    android_calls = extract_android_calls(web_api_urls)

    if not android_calls:
        print(
            f"[check_android_api_contract] ERROR: no API action constants found in {web_api_urls}",
            file=sys.stderr,
        )
        return 1

    missing = [
        (line_no, const_name, action)
        for line_no, const_name, action in android_calls
        if action not in api_actions
    ]

    unique_actions = sorted({action for _, _, action in android_calls})

    if missing:
        print(
            f"[check_android_api_contract] FAIL: {len(missing)} unknown API action(s) in WebApiUrls.kt:",
            file=sys.stderr,
        )
        for line_no, const_name, action in missing:
            print(
                f"  - WebApiUrls.kt:{line_no} ({const_name}): action '{action}' not found in api.php",
                file=sys.stderr,
            )
        return 1

    print(
        f"[check_android_api_contract] OK: {len(unique_actions)} distinct API actions "
        f"({len(android_calls)} URL constants in :shared WebApiUrls.kt) "
        f"verified against {len(api_actions)} endpoints in api.php."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
