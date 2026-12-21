"""Documents must not point at source files that no longer exist.

A stale path is worse than no path: it sends the reader to a file that vanished, and the
split that removed it is exactly the change they were trying to understand. Documents that
describe an older tree on purpose opt out with a HISTORICAL marker and say where the code
lives now.
"""
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
REF = re.compile(r"(?:src|include|tests)/[\w./-]+\.(?:cpp|h|hpp|py)")
HISTORICAL = re.compile(r"HISTORICAL-DOC", re.IGNORECASE)
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)")
FENCE = re.compile(r"```.*?```", re.DOTALL)
_EXTERNAL = ("http://", "https://", "mailto:", "<")


def _prose(text: str) -> str:
    """Drop fenced code blocks so sample code paths are not treated as doc references."""
    return FENCE.sub("", text)


def _ref_exists(doc: Path, rel: str) -> bool:
    """Resolve a source path against the repo root and the document's own directory.

    Markdown links are relative to the document, so a doc under a subdir may refer to
    `include/...` or `src/...` next to itself rather than at the repo root.
    """
    return (ROOT / rel).exists() or (doc.parent / rel).exists()


def _documents():
    output = subprocess.check_output(
        ["git", "ls-files", "-z", "*.md"], cwd=ROOT, text=True
    )
    for rel in output.split("\0"):
        if not rel:
            continue
        path = ROOT / rel
        if path.is_file():
            yield path


def test_no_document_points_at_a_deleted_file():
    problems = []
    for path in _documents():
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        stale = sorted(r for r in set(REF.findall(text)) if not _ref_exists(path, r))
        if not stale:
            continue
        relative = path.relative_to(ROOT).as_posix()
        if HISTORICAL.search(text):
            continue
        problems.append(f"{relative}: {', '.join(stale[:3])}")
    assert not problems, (
        "documents reference files that do not exist; update the path or mark the document "
        "HISTORICAL-DOC with where the code lives now:\n" + "\n".join(problems))


def test_no_document_links_a_missing_file():
    """Relative markdown links must resolve to a file that still exists."""
    problems = []
    root = ROOT.resolve()
    for path in _documents():
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        if HISTORICAL.search(text):
            continue
        relative = path.relative_to(ROOT).as_posix()
        dead = []
        for target in LINK.findall(_prose(text)):
            target = target.strip()
            if not target or target.startswith(_EXTERNAL) or target.startswith(("#", "/")):
                continue
            target = target.split("#", 1)[0].strip()
            if not target:
                continue
            resolved = (path.parent / target).resolve()
            try:
                resolved.relative_to(root)
            except ValueError:
                continue  # escapes the repo root; treat as external
            if not resolved.exists():
                dead.append(target)
        if dead:
            problems.append(f"{relative}: {', '.join(dead[:3])}")
    assert not problems, (
        "documents link files that do not exist; update the path or mark the document "
        "HISTORICAL-DOC with where the file lives now:\n" + "\n".join(problems))
