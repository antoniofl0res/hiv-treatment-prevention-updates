#!/usr/bin/env python3
"""
validate_digest.py

Lightweight schema, style, provenance, and build-compatibility validator for
HIV Drugs Evidence Digest Markdown files in:
  https://github.com/antoniofl0res/hiv-treatment-prevention-updates

Usage:
  python3 validate_digest.py [file1.md file2.md ...]
  (If no files are passed, validates all root YYYY-MM-DD_*.md files.)
"""

from __future__ import annotations

import glob
import re
import sys
from pathlib import Path

FILENAME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}_[A-Za-z0-9._-]+\.md$")
PMID_LINK_RE = re.compile(r"\[(\d{7,9})\]\(https://pubmed\.ncbi\.nlm\.nih\.gov/\1/\)")
DOI_LINK_RE = re.compile(r"\[(10\.\d{4,9}/[^\]]+)\]\(https://doi\.org/\1\)")
REVIEW_STATUS_RE = re.compile(
    r"\*\*Review status:\*\*\s*(Fully automated|Human reviewed)", re.IGNORECASE
)
COVERAGE_RE = re.compile(
    r"\*\*Coverage window:\*\*\s*(\d{4}/\d{2}/\d{2})\s+to\s+(\d{4}/\d{2}/\d{2})"
)
ITEM_HEADING_RE = re.compile(r"^##\s+(\d+)\.\s+(.+)$", re.MULTILINE)


def validate_file(path: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    if not FILENAME_RE.match(path.name):
        errors.append(
            f"Filename '{path.name}' does not match YYYY-MM-DD_Descriptive-Title.md"
        )

    text = path.read_text(encoding="utf-8")

    # 1. Zero em-dashes policy
    if "\u2014" in text:
        count = text.count("\u2014")
        errors.append(f"Contains {count} em-dash character(s) (U+2014); replace with commas, parentheses, or colons.")

    # 2. Required provenance status tag
    status_match = REVIEW_STATUS_RE.search(text)
    if not status_match:
        errors.append(
            "Missing required provenance tag: '**Review status:** Fully automated' or '**Review status:** Human reviewed'."
        )

    # 3. Required coverage window metadata
    cov_match = COVERAGE_RE.search(text)
    if not cov_match:
        errors.append(
            "Missing coverage window metadata: '**Coverage window:** YYYY/MM/DD to YYYY/MM/DD'."
        )
    else:
        start_d, end_d = cov_match.group(1), cov_match.group(2)
        if start_d > end_d:
            errors.append(f"Coverage window start ({start_d}) is after end ({end_d}).")

    # 4. Required H1 title and category bar
    if not text.lstrip().startswith("# "):
        errors.append("Missing top-level '# ' H1 heading.")
    if "🔵 Treatment" not in text or "🟢 Prevention" not in text:
        warnings.append("Standard category legend bar (🔵 Treatment · 🟢 Prevention ...) not found.")

    # 5. Sequential numbered items
    items = ITEM_HEADING_RE.findall(text)
    if not items:
        errors.append("No numbered item headings ('## 1. ...') found.")
    else:
        nums = [int(n) for n, _ in items]
        expected = list(range(1, len(nums) + 1))
        if nums != expected:
            errors.append(f"Item numbering is non-sequential: {nums} (expected {expected}).")

    # 6. PMID and DOI link integrity
    pmids = PMID_LINK_RE.findall(text)
    dois = DOI_LINK_RE.findall(text)
    if len(pmids) < len(items):
        warnings.append(
            f"Found {len(pmids)} formatted PubMed PMID links for {len(items)} numbered items."
        )
    if len(dois) < len(items):
        warnings.append(
            f"Found {len(dois)} formatted DOI links for {len(items)} numbered items."
        )
    if len(pmids) != len(set(pmids)):
        errors.append("Duplicate PMID detected within the same digest.")

    # 7. Check for malformed Markdown table rows
    for idx, line in enumerate(text.splitlines(), 1):
        if line.startswith("|") and not line.rstrip().endswith("|"):
            errors.append(f"Line {idx}: Markdown table row does not end with '|'.")

    # 8. Optional markdown render check (compatible with scripts/build_site.py)
    try:
        import markdown  # type: ignore

        html = markdown.markdown(
            text, extensions=["extra", "tables", "sane_lists", "toc", "nl2br"]
        )
        if "<h1" not in html:
            errors.append("Markdown rendering did not produce an <h1> element.")
    except ImportError:
        warnings.append("Python 'markdown' package not installed; skipped HTML render check.")

    return errors, warnings


def main(argv: list[str]) -> int:
    if len(argv) > 1:
        targets = [Path(p) for p in argv[1:]]
    else:
        targets = sorted(Path(p) for p in glob.glob("20??-??-??_*.md"))

    if not targets:
        print("No digest Markdown files found to validate.")
        return 1

    total_errors = 0
    for path in targets:
        if not path.exists():
            print(f"[ERROR] File not found: {path}")
            total_errors += 1
            continue
        errors, warnings = validate_file(path)
        status = "PASS" if not errors else "FAIL"
        print(f"[{status}] {path.name} (errors={len(errors)}, warnings={len(warnings)})")
        for err in errors:
            print(f"  ERROR: {err}")
        for warn in warnings:
            print(f"  WARN:  {warn}")
        total_errors += len(errors)

    return 0 if total_errors == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))