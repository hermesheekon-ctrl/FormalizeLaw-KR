"""Adapter and audit runner for the `lexifina/south-korea-law` Markdown corpus."""

from __future__ import annotations

import argparse
import datetime
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from formalizelaw_kr.linter.certgen import (
    _collect_index_fields,
    _finding_theorem_lines,
    _lean_str,
    _lean_str_list,
    _lean_sunset_list,
)
from formalizelaw_kr.linter.checks import Finding, extract_sunset_dates, lint_statute
from formalizelaw_kr.linter.xml_parser import (
    _CIRCLED_MAP,
    Addendum,
    Article,
    Item,
    Paragraph,
    Statute,
    Subparagraph,
    is_repealed_article,
    is_repealed_child,
    normalize_article_key,
    normalize_item_number,
    normalize_paragraph_number,
    normalize_subparagraph_number,
)

_RE_ART_FILENAME = re.compile(r"^art-(\d{4})(?:-(\d{2}))?\.md$")
_RE_BUCHIK_FILENAME = re.compile(r"^buchik-(\d{8})-(\d+)\.md$")
_RE_ART_TITLE = re.compile(r"^제\s*\d+\s*조(?:\s*의\s*\d+)?\s*\(([^)]+)\)")
_RE_SUB_LINE = re.compile(r"^\s*(\d+(?:\s*의\s*\d+)?)\.(?!\d)")
_RE_ITEM_LINE = re.compile(r"^\s*([가-힣])\.(?!\d)")
_RE_README_ROW = re.compile(r"^\|\s*(\d{4}-\d{2}-\d{2})\s*\|")
_RE_IMAGE_PLACEHOLDER = re.compile(r"^!\[\]\(\s*\)$")

TAX_STATUTE_KEYWORDS: tuple[str, ...] = (
    "세법",
    "조세",
    "국세",
    "지방세",
    "관세",
    "상속세",
    "인지세",
    "주세",
    "교육세",
    "과세",
    "세무사",
    "세입납부",
    "자산재평가법",
)


@dataclass
class _MutableItem:
    number: str
    normalized_number: str
    content: str


@dataclass
class _MutableSub:
    number: str
    normalized_number: str
    content: str
    items: list[_MutableItem]


@dataclass
class _MutablePara:
    number: str
    normalized_number: str
    content: str
    subparagraphs: list[_MutableSub]


def _parse_article_filename(path: Path) -> tuple[str, str | None, tuple[int, int]] | None:
    m = _RE_ART_FILENAME.match(path.name)
    if m is None:
        return None
    art_int = int(m.group(1))
    branch_int = int(m.group(2)) if m.group(2) is not None else 0
    branch = str(branch_int) if branch_int != 0 else None
    return str(art_int), branch, (art_int, branch_int)


def _extract_article_title(first_line: str) -> str:
    m = _RE_ART_TITLE.match(first_line.strip())
    if m:
        return m.group(1).strip()
    if is_repealed_article(first_line):
        return "삭제"
    return ""


def parse_corpus_article_file(path: Path) -> Article:
    """Parse a single `art-NNNN.md` or `art-NNNN-MM.md` file into an `Article`."""
    parsed_name = _parse_article_filename(path)
    if parsed_name is None:
        raise ValueError(f"Invalid corpus article filename: {path.name}")
    raw_no, branch, _ = parsed_name
    key = normalize_article_key(raw_no, branch)

    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    first_line = lines[0].strip() if lines else ""
    title = _extract_article_title(first_line)

    article_lines: list[str] = [first_line] if first_line else []
    paras: list[_MutablePara] = []
    cur_para: _MutablePara | None = None
    cur_sub: _MutableSub | None = None
    cur_item: _MutableItem | None = None

    for raw_line in lines[1:]:
        line = raw_line.strip()
        if not line or _RE_IMAGE_PLACEHOLDER.match(line):
            continue

        first_ch = line[0]
        if first_ch in _CIRCLED_MAP:
            cur_para = _MutablePara(
                number=first_ch,
                normalized_number=normalize_paragraph_number(first_ch),
                content=line,
                subparagraphs=[],
            )
            paras.append(cur_para)
            cur_sub = None
            cur_item = None
            continue

        sub_m = _RE_SUB_LINE.match(line)
        if sub_m is not None:
            if cur_para is None:
                cur_para = _MutablePara(
                    number="",
                    normalized_number="",
                    content="",
                    subparagraphs=[],
                )
                paras.append(cur_para)
            raw_sub = f"{sub_m.group(1)}."
            cur_sub = _MutableSub(
                number=raw_sub,
                normalized_number=normalize_subparagraph_number(raw_sub),
                content=line,
                items=[],
            )
            cur_para.subparagraphs.append(cur_sub)
            cur_item = None
            continue

        item_m = _RE_ITEM_LINE.match(line)
        if item_m is not None and cur_sub is not None:
            raw_item = f"{item_m.group(1)}."
            cur_item = _MutableItem(
                number=raw_item,
                normalized_number=normalize_item_number(raw_item),
                content=line,
            )
            cur_sub.items.append(cur_item)
            continue

        # Continuation line (e.g. sub-item `1)`, formula, markdown table, wrapped text)
        if cur_item is not None:
            cur_item.content = f"{cur_item.content}\n{line}"
        elif cur_sub is not None:
            cur_sub.content = f"{cur_sub.content}\n{line}"
        elif cur_para is not None:
            cur_para.content = f"{cur_para.content}\n{line}" if cur_para.content else line
        else:
            article_lines.append(line)

    frozen_paras: list[Paragraph] = []
    for p in paras:
        frozen_subs: list[Subparagraph] = []
        for s in p.subparagraphs:
            frozen_items = tuple(
                Item(
                    number=it.number,
                    normalized_number=it.normalized_number,
                    content=it.content,
                )
                for it in s.items
            )
            frozen_subs.append(
                Subparagraph(
                    number=s.number,
                    normalized_number=s.normalized_number,
                    content=s.content,
                    items=frozen_items,
                    is_repealed=is_repealed_child(s.content) and not frozen_items,
                )
            )
        frozen_paras.append(
            Paragraph(
                number=p.number,
                normalized_number=p.normalized_number,
                content=p.content,
                subparagraphs=tuple(frozen_subs),
                is_repealed=bool(p.content) and is_repealed_child(p.content) and not frozen_subs,
            )
        )

    article_content = "\n".join(article_lines)
    repealed = is_repealed_article(article_content, title) and not frozen_paras

    return Article(
        key=key,
        number=raw_no,
        branch_number=branch,
        title=title,
        content=article_content,
        paragraphs=tuple(frozen_paras),
        is_repealed=repealed,
    )


def _read_readme_metadata(statute_dir: Path) -> tuple[str, str]:
    readme = statute_dir / "README.md"
    if not readme.is_file():
        return statute_dir.name, ""

    lines = readme.read_text(encoding="utf-8").splitlines()
    name = statute_dir.name
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("# "):
            name = stripped[2:].strip()
            break

    effective_date = ""
    for line in lines:
        m = _RE_README_ROW.match(line.strip())
        if m:
            effective_date = m.group(1).replace("-", "")
    return name, effective_date


def _infer_law_type(statute_dir: Path) -> str:
    if statute_dir.name == "헌법":
        return "헌법"
    parts = statute_dir.parts
    if len(parts) >= 3:
        return parts[-3]
    return "법률"


def _parse_addenda_files(statute_dir: Path) -> tuple[Addendum, ...]:
    addenda: list[Addendum] = []
    for path in sorted(statute_dir.glob("buchik-*.md")):
        m = _RE_BUCHIK_FILENAME.match(path.name)
        if m is None:
            continue
        prom_date = m.group(1)
        prom_no = f"제{int(m.group(2))}호"
        content = path.read_text(encoding="utf-8").strip()
        addenda.append(
            Addendum(
                promulgation_date=prom_date,
                promulgation_number=prom_no,
                content=content,
            )
        )
    return tuple(addenda)


def parse_corpus_statute_dir(statute_dir: str | Path) -> Statute:
    """Parse a `lexifina/south-korea-law` statute directory into a `Statute`."""
    root = Path(statute_dir)
    if not root.is_dir():
        raise FileNotFoundError(f"Statute directory not found: {root}")

    name, effective_date = _read_readme_metadata(root)
    law_type = _infer_law_type(root)

    art_entries: list[tuple[tuple[int, int], Path]] = []
    for art_path in root.glob("art-*.md"):
        parsed = _parse_article_filename(art_path)
        if parsed is not None:
            art_entries.append((parsed[2], art_path))
    art_entries.sort(key=lambda item: item[0])

    articles = tuple(parse_corpus_article_file(path) for _, path in art_entries)
    addenda = _parse_addenda_files(root)
    return Statute(
        name=name,
        effective_date=effective_date,
        law_type=law_type,
        articles=articles,
        addenda=addenda,
    )


def is_tax_statute_title(title: str) -> bool:
    """Return True if a statute title belongs to the Korean tax/customs law family."""
    return any(kw in title for kw in TAX_STATUTE_KEYWORDS)


def find_all_statute_dirs(corpus_root: str | Path) -> list[Path]:
    """Discover all statute directories containing `art-*.md` files in `corpus_root`."""
    root = Path(corpus_root)
    dirs: list[Path] = []
    if (root / "헌법").is_dir() and any((root / "헌법").glob("art-*.md")):
        dirs.append(root / "헌법")
    for readme in sorted(root.glob("*/*/*/README.md")):
        parent = readme.parent
        if any(parent.glob("art-*.md")):
            dirs.append(parent)
    return dirs


def find_tax_statute_dirs(corpus_root: str | Path) -> list[Path]:
    """Discover Korean tax statute directories under `corpus_root`."""
    tax_dirs: list[Path] = []
    for d in find_all_statute_dirs(corpus_root):
        name, _ = _read_readme_metadata(d)
        if is_tax_statute_title(name):
            tax_dirs.append(d)
    return tax_dirs


def get_corpus_commit_hash(corpus_root: str | Path) -> str:
    """Return the HEAD git commit hash of `corpus_root`, or `'unknown'`."""
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(corpus_root),
            capture_output=True,
            text=True,
            check=True,
        )
        return proc.stdout.strip()
    except (subprocess.SubprocessError, OSError):
        return "unknown"


@dataclass(frozen=True)
class StatuteAuditResult:
    """Audit outcome for one statute."""

    statute: Statute
    statute_dir: Path
    findings: tuple[Finding, ...]


def audit_corpus(
    corpus_root: str | Path,
    reference_date: datetime.date | None = None,
    tax_only: bool = True,
) -> list[StatuteAuditResult]:
    """Parse and lint statutes in `corpus_root`."""
    ref_date = reference_date or datetime.date.today()
    dirs = find_tax_statute_dirs(corpus_root) if tax_only else find_all_statute_dirs(corpus_root)
    results: list[StatuteAuditResult] = []
    for d in dirs:
        statute = parse_corpus_statute_dir(d)
        findings = tuple(lint_statute(statute, reference_date=ref_date))
        results.append(StatuteAuditResult(statute=statute, statute_dir=d, findings=findings))
    return results


def generate_corpus_audit_certificate(
    certified_entries: Sequence[tuple[str, Statute, Sequence[Finding]]],
    reference_date: datetime.date,
    corpus_commit: str = "unknown",
    module_name: str = "FormalizeLawKR.Linter.RealStatuteAuditCert",
) -> str:
    """Emit a Lean 4 verification certificate module covering triaged real-statute findings."""
    ref_yyyymmdd = int(reference_date.strftime("%Y%m%d"))
    max_depth_needed = 4096

    sections: list[str] = []
    for sub_ns, statute, findings in certified_entries:
        deadlines = extract_sunset_dates(statute)
        active_keys, repealed_keys, raw_keys, active_sub_keys, raw_child_keys = (
            _collect_index_fields(statute)
        )
        needs_sub_keys = any(bool(f.detail.get("sub_key")) for f in findings)
        needs_child_keys = any(
            f.code == "DUPLICATE_DESIGNATION" and f.detail.get("scope") == "child"
            for f in findings
        )
        used_sub_keys = active_sub_keys if needs_sub_keys else []
        used_child_keys = raw_child_keys if needs_child_keys else []

        max_list_len = max(
            len(active_keys),
            len(repealed_keys),
            len(raw_keys),
            len(used_sub_keys),
            len(used_child_keys),
            len(deadlines),
        )
        max_unclosed_bytes = max(
            (
                len(str(f.detail.get("text", "")).encode("utf-8"))
                for f in findings
                if f.code == "UNCLOSED_PAREN"
            ),
            default=0,
        )
        max_depth_needed = max(
            max_depth_needed, max_list_len * 16, max_unclosed_bytes * 24
        )

        sec_lines: list[str] = [
            f"namespace {sub_ns}",
            "",
            "def statuteIndex : StatuteIndex := {",
            f"  name := {_lean_str(statute.name)}",
            f"  effectiveDate := {statute.effective_date_yyyymmdd()}",
            f"  activeKeys := {_lean_str_list(active_keys)}",
            f"  repealedKeys := {_lean_str_list(repealed_keys)}",
            f"  sunsetDates := {_lean_sunset_list(deadlines)}",
            f"  rawKeys := {_lean_str_list(raw_keys)}",
            f"  activeSubKeys := {_lean_str_list(used_sub_keys)}",
            f"  rawChildKeys := {_lean_str_list(used_child_keys)}",
            "}",
            "",
            f"def refDate : Nat := {ref_yyyymmdd}",
            "",
        ]
        cert_findings = [f for f in findings if f.code != "DRAFTING_TYPO"]
        if not cert_findings:
            sec_lines.extend(
                [
                    "theorem clean_no_duplicate_articles :",
                    "    statuteIndex.rawKeys.all (fun k => !hasDuplicateKey statuteIndex.rawKeys k) = true := by",
                    "  decide",
                    "",
                ]
            )
        else:
            for idx, finding in enumerate(cert_findings):
                sec_lines.extend(_finding_theorem_lines(idx, finding))
                sec_lines.append("")
        sec_lines.append(f"end {sub_ns}")
        sections.append("\n".join(sec_lines))

    header = [
        "-- Auto-generated by formalizelaw_kr.linter.corpus_audit from lexifina/south-korea-law.",
        f"-- Corpus commit: {corpus_commit}",
        f"-- Reference date: {reference_date.isoformat()}",
        "import FormalizeLawKR.Linter.Kernel",
        "",
        "open FormalizeLawKR.Linter",
        "",
        f"namespace {module_name}",
        "",
        f"set_option maxRecDepth {max_depth_needed}",
        "",
    ]
    footer = [f"end {module_name}", ""]
    return "\n".join(header) + "\n".join(sections) + "\n" + "\n".join(footer)


def _build_cli() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="formalizelaw_kr.linter.corpus_audit",
        description="Audit Korean statutes from the lexifina/south-korea-law corpus.",
    )
    parser.add_argument(
        "--corpus",
        required=True,
        type=Path,
        help="Path to cloned south-korea-law repository.",
    )
    parser.add_argument(
        "--ref-date",
        type=datetime.date.fromisoformat,
        default=datetime.date(2026, 11, 30),
        help="Reference date (YYYY-MM-DD) for sunset checks.",
    )
    parser.add_argument(
        "--all-statutes",
        action="store_true",
        help="Scan all statutes in the corpus instead of tax statutes only.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output machine-readable JSON summary and findings.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_cli().parse_args(argv)
    commit = get_corpus_commit_hash(args.corpus)
    results = audit_corpus(
        args.corpus,
        reference_date=args.ref_date,
        tax_only=not args.all_statutes,
    )

    by_code: dict[str, int] = {}
    total_articles = 0
    for r in results:
        total_articles += len(r.statute.articles)
        for f in r.findings:
            by_code[f.code] = by_code.get(f.code, 0) + 1

    if args.json:
        payload = {
            "corpus_commit": commit,
            "reference_date": args.ref_date.isoformat(),
            "statutes_scanned": len(results),
            "articles_scanned": total_articles,
            "total_findings": sum(by_code.values()),
            "findings_by_code": by_code,
            "statutes": [
                {
                    "name": r.statute.name,
                    "effective_date": r.statute.effective_date,
                    "articles": len(r.statute.articles),
                    "finding_count": len(r.findings),
                    "findings": [f.to_dict() for f in r.findings],
                }
                for r in results
            ],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"Corpus Commit: {commit}")
        print(f"Reference Date: {args.ref_date.isoformat()}")
        print(f"Statutes Scanned: {len(results)}")
        print(f"Articles Scanned: {total_articles}")
        print(f"Total Findings: {sum(by_code.values())} ({by_code})")
        for r in results:
            if r.findings:
                print(f"\n=== {r.statute.name} ({len(r.statute.articles)} arts, {len(r.findings)} findings) ===")
                for f in r.findings:
                    print(f"  [{f.code}] {f.location} -> {f.target_ref}: {f.message}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
