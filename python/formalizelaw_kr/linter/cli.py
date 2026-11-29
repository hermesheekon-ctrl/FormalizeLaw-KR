"""CLI entrypoint for the Korean statute static linter and Lean 4 cert generator."""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path
from typing import Sequence

from formalizelaw_kr.linter.certgen import write_lean_certificate
from formalizelaw_kr.linter.checks import Finding, lint_statute
from formalizelaw_kr.linter.xml_parser import Statute, parse_statute_file


def _parse_date(value: str) -> datetime.date:
    try:
        return datetime.date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Invalid date '{value}'; expected YYYY-MM-DD."
        ) from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="formalizelaw_kr.linter.cli",
        description="Lint an open.law.go.kr Korean statute XML and optionally emit a Lean 4 verification certificate.",
    )
    parser.add_argument(
        "--xml",
        required=True,
        type=Path,
        help="Path to the open.law.go.kr statute XML file.",
    )
    parser.add_argument(
        "--ref-date",
        type=_parse_date,
        default=None,
        help="Reference date for sunset checks (YYYY-MM-DD). Defaults to today.",
    )
    parser.add_argument(
        "--emit-lean",
        type=Path,
        default=None,
        help="Optional path to write a Lean 4 verification certificate module.",
    )
    parser.add_argument(
        "--module-name",
        default="FormalizeLawKR.Linter.Cert",
        help="Lean 4 namespace/module name for --emit-lean (default: FormalizeLawKR.Linter.Cert).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit findings as JSON.",
    )
    return parser


def _format_json(
    statute: Statute,
    findings: list[Finding],
    ref_date: datetime.date,
    emitted_lean: Path | None,
) -> str:
    payload = {
        "statute": {
            "name": statute.name,
            "effective_date": statute.effective_date,
            "law_type": statute.law_type,
            "article_count": len(statute.articles),
        },
        "reference_date": ref_date.isoformat(),
        "finding_count": len(findings),
        "findings": [f.to_dict() for f in findings],
        "emitted_lean": str(emitted_lean) if emitted_lean is not None else None,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _format_text(
    statute: Statute,
    findings: list[Finding],
    ref_date: datetime.date,
    emitted_lean: Path | None,
) -> str:
    lines = [
        f"Statute: {statute.name} ({statute.law_type}, effective {statute.effective_date})",
        f"Reference Date: {ref_date.isoformat()}",
        f"Articles Parsed: {len(statute.articles)}",
        f"Findings: {len(findings)}",
    ]
    for i, f in enumerate(findings):
        lines.append(f"  [{i}] {f.code} @ {f.location} -> {f.target_ref}: {f.message}")
    if emitted_lean is not None:
        lines.append(f"Lean Certificate Written: {emitted_lean}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    ref_date = args.ref_date or datetime.date.today()
    statute = parse_statute_file(args.xml)
    findings = lint_statute(statute, reference_date=ref_date)

    emitted_path: Path | None = None
    if args.emit_lean is not None:
        emitted_path = write_lean_certificate(
            output_path=args.emit_lean,
            statute=statute,
            findings=findings,
            reference_date=ref_date,
            module_name=args.module_name,
        )

    if args.json:
        print(_format_json(statute, findings, ref_date, emitted_path))
    else:
        print(_format_text(statute, findings, ref_date, emitted_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
