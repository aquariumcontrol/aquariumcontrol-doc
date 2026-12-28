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

"""Build and bundle native Rust API documentation (rustdoc) into Sphinx HTML output.

Runs ``cargo doc --no-deps --document-private-items`` inside ``aquariumcontrol-core``
(when Cargo and ``Cargo.toml`` are present) and copies ``target/doc/`` into
``docs/_build/html/rustdoc/`` so Sphinx and rustdoc ship together as one self-contained
HTML bundle (working both offline via ``file://`` and on GitHub Pages).
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

DOC_REPO_ROOT = Path(__file__).resolve().parent.parent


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
        "--output-dir",
        type=Path,
        default=DOC_REPO_ROOT / "docs" / "_build" / "html" / "rustdoc",
        help="Target directory inside Sphinx HTML output (default: docs/_build/html/rustdoc)",
    )
    parser.add_argument(
        "--skip-build",
        action="store_true",
        help="Skip invoking cargo doc and only copy an existing target/doc/ if present",
    )
    parser.add_argument(
        "--allow-missing",
        action="store_true",
        help="Warn instead of failing if Cargo or aquariumcontrol-core is unavailable",
    )
    args = parser.parse_args()

    core_dir = args.core_dir.resolve()
    manifest = core_dir / "Cargo.toml"
    target_doc = core_dir / "target" / "doc"
    output_dir = args.output_dir.resolve()

    if not manifest.exists():
        msg = f"[sync_rustdoc] Cargo.toml not found at {manifest}"
        if args.allow_missing:
            print(f"WARNING: {msg}; skipping rustdoc bundling.")
            return 0
        print(f"ERROR: {msg}", file=sys.stderr)
        return 1

    if not args.skip_build:
        cargo = shutil.which("cargo")
        if not cargo:
            msg = "[sync_rustdoc] 'cargo' not found in PATH"
            if args.allow_missing:
                print(f"WARNING: {msg}; checking for pre-built target/doc/.")
            else:
                print(f"ERROR: {msg}", file=sys.stderr)
                return 1
        else:
            cmd = [
                cargo,
                "doc",
                "--no-deps",
                "--document-private-items",
                "--manifest-path",
                str(manifest),
            ]
            print(f"[sync_rustdoc] Running: {' '.join(cmd)}")
            res = subprocess.run(cmd, cwd=core_dir)
            if res.returncode != 0:
                print(
                    f"[sync_rustdoc] ERROR: cargo doc failed with exit code {res.returncode}",
                    file=sys.stderr,
                )
                return res.returncode

    if not (target_doc / "aquarium_control" / "index.html").exists():
        msg = f"[sync_rustdoc] Built rustdoc not found at {target_doc / 'aquarium_control' / 'index.html'}"
        if args.allow_missing:
            print(f"WARNING: {msg}; skipping rustdoc bundling.")
            return 0
        print(f"ERROR: {msg}", file=sys.stderr)
        return 1

    if output_dir.exists():
        shutil.rmtree(output_dir)

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        target_doc,
        output_dir,
        ignore=shutil.ignore_patterns(".lock"),
    )

    # Provide a clean redirect at rustdoc/index.html -> aquarium_control/index.html
    (output_dir / "index.html").write_text(
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        '  <meta http-equiv="refresh" content="0; url=aquarium_control/index.html">\n'
        "  <title>AquariumControl Rust API Documentation</title>\n"
        "</head>\n"
        "<body>\n"
        '  <p>Redirecting to <a href="aquarium_control/index.html">aquarium_control rustdoc</a>…</p>\n'
        "</body>\n"
        "</html>\n",
        encoding="utf-8",
    )

    crates = sorted(
        p.name
        for p in output_dir.iterdir()
        if p.is_dir() and (p / "index.html").exists()
    )
    print(f"[sync_rustdoc] Bundled rustdoc ({', '.join(crates)}) into {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
