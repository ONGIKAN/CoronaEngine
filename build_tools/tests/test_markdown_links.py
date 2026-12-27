"""Markdown relative links must resolve to a file or directory in the tree.

Docs and a handful of bundled scripts have been removed over time; a link that
still points at one of them silently rots. This guard reads the markdown in
the source tree (excluding uninitialized submodules, build output and local
notes) and fails on any relative link whose target does not exist.
"""

import re
import urllib.parse
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# Uninitialized submodule checkouts, build output, dependencies and local notes
# are not part of the shipped source tree and must not be scanned.
EXCLUDE_DIRS = {
    ".git",
    ".workspace",
    "build",
    "node_modules",
    "CoronaEditor",
    "Horizon",
    "third_party",
}

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def _markdown_files():
    for path in REPO_ROOT.rglob("*.md"):
        rel = path.relative_to(REPO_ROOT)
        if any(part in EXCLUDE_DIRS for part in rel.parts):
            continue
        yield path


def test_markdown_relative_links_resolve():
    broken = []
    for md in _markdown_files():
        in_code_block = False
        for line_no, line in enumerate(
            md.read_text(encoding="utf-8", errors="replace").splitlines(), 1
        ):
            if line.strip().startswith("```"):
                in_code_block = not in_code_block
                continue
            if in_code_block:
                continue
            for match in LINK_RE.finditer(line):
                target = match.group(1).strip()
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                target = target.split("#", 1)[0]
                if not target:
                    continue
                target = urllib.parse.unquote(target)
                resolved = (md.parent / target).resolve()
                if not resolved.exists():
                    broken.append(f"{md.relative_to(REPO_ROOT)}:{line_no} -> {target}")

    assert not broken, "Dead markdown links:\n" + "\n".join(broken)
