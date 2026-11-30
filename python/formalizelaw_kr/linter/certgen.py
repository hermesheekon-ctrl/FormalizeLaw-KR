"""Lean 4 verification certificate generator for Korean statute lint findings."""

from __future__ import annotations

import datetime
from pathlib import Path

from formalizelaw_kr.linter.checks import Finding, extract_sunset_dates
from formalizelaw_kr.linter.xml_parser import Statute


def _lean_escape(s: str) -> str:
    """Escape a Python string for use inside a Lean 4 double-quoted string literal."""
    return (
        s.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )


def _lean_str(s: str) -> str:
    return f'"{_lean_escape(s)}"'


def _lean_str_list(items: list[str]) -> str:
    if not items:
        return "[]"
    joined = ", ".join(_lean_str(x) for x in items)
    return f"[{joined}]"


def _lean_sunset_list(deadlines: dict[str, datetime.date]) -> str:
    if not deadlines:
        return "[]"
    pairs = [
        f'({_lean_str(k)}, {int(dt.strftime("%Y%m%d"))})'
        for k, dt in deadlines.items()
    ]
    return f"[{', '.join(pairs)}]"


def _collect_index_fields(
    statute: Statute,
) -> tuple[list[str], list[str], list[str], list[str], list[str]]:
    active_keys: list[str] = []
    seen_active: set[str] = set()
    repealed_keys: list[str] = []
    seen_repealed: set[str] = set()
    raw_keys: list[str] = []
    active_sub_keys: list[str] = []
    seen_sub: set[str] = set()
    raw_child_keys: list[str] = []

    for art in statute.articles:
        raw_keys.append(art.key)
        if art.is_repealed:
            if art.key not in seen_repealed:
                seen_repealed.add(art.key)
                repealed_keys.append(art.key)
            continue

        is_first_active_article = art.key not in seen_active
        if is_first_active_article:
            seen_active.add(art.key)
            active_keys.append(art.key)

        for para in art.paragraphs:
            p_key = f"{art.key}제{para.normalized_number}항"
            raw_child_keys.append(p_key)
            if is_first_active_article and not para.is_repealed and p_key not in seen_sub:
                seen_sub.add(p_key)
                active_sub_keys.append(p_key)
            for sub in para.subparagraphs:
                s_key = f"{p_key}제{sub.normalized_number}호"
                raw_child_keys.append(s_key)
                if (
                    is_first_active_article
                    and not para.is_repealed
                    and not sub.is_repealed
                    and s_key not in seen_sub
                ):
                    seen_sub.add(s_key)
                    active_sub_keys.append(s_key)

    return active_keys, repealed_keys, raw_keys, active_sub_keys, raw_child_keys


def _finding_theorem_lines(idx: int, finding: Finding) -> list[str]:
    thm_name = f"cert_{idx}"
    comment = f"/-- Finding {idx}: [{finding.code}] at {finding.location} -/"
    lines: list[str] = [comment]

    if finding.code == "DEAD_REFERENCE":
        sub_key = finding.detail.get("sub_key")
        article_key = str(finding.detail.get("article_key") or finding.target_ref)
        if sub_key:
            prop = (
                f"isDeadSubRef statuteIndex {_lean_str(article_key)} "
                f"{_lean_str(str(sub_key))} = true"
            )
        else:
            prop = f"isDeadRef statuteIndex {_lean_str(finding.target_ref)} = true"
        lines.append(f"theorem {thm_name} : {prop} := by")
        lines.append("  decide")
    elif finding.code == "UNCLOSED_PAREN":
        text = str(finding.detail.get("text", ""))
        lines.append(
            f"theorem {thm_name} : hasUnbalancedParens {_lean_str(text)} = true := by"
        )
        lines.append("  decide")
    elif finding.code == "DUPLICATE_DESIGNATION":
        scope = finding.detail.get("scope", "article")
        key = str(finding.detail.get("key") or finding.target_ref)
        if scope == "child":
            prop = f"hasDuplicateKey statuteIndex.rawChildKeys {_lean_str(key)} = true"
        else:
            prop = f"hasDuplicateKey statuteIndex.rawKeys {_lean_str(key)} = true"
        lines.append(f"theorem {thm_name} : {prop} := by")
        lines.append("  decide")
    elif finding.code == "EXPIRED_SUNSET_REF":
        prop = (
            f"isExpiredSunsetRef statuteIndex {_lean_str(finding.target_ref)} "
            f"refDate = true"
        )
        lines.append(f"theorem {thm_name} : {prop} := by")
        lines.append("  decide")
    elif finding.code == "BROKEN_JUNYONG":
        sub_key = finding.detail.get("sub_key")
        article_key = str(finding.detail.get("article_key") or finding.target_ref)
        if sub_key:
            prop = (
                f"isDeadSubRef statuteIndex {_lean_str(article_key)} "
                f"{_lean_str(str(sub_key))} = true"
            )
        else:
            prop = f"isBrokenJunyong statuteIndex {_lean_str(finding.target_ref)} = true"
        lines.append(f"theorem {thm_name} : {prop} := by")
        lines.append("  decide")
    else:
        raise ValueError(f"Unsupported finding code for Lean certgen: {finding.code}")

    return lines


def generate_lean_certificate(
    statute: Statute,
    findings: list[Finding],
    reference_date: datetime.date | None = None,
    module_name: str = "FormalizeLawKR.Linter.Cert",
) -> str:
    """Generate a Lean 4 module mechanically certifying each finding via `by decide`."""
    ref_date = reference_date or datetime.date.today()
    ref_yyyymmdd = int(ref_date.strftime("%Y%m%d"))
    deadlines = extract_sunset_dates(statute)
    active_keys, repealed_keys, raw_keys, active_sub_keys, raw_child_keys = (
        _collect_index_fields(statute)
    )

    max_unclosed_bytes = max(
        (
            len(str(f.detail.get("text", "")).encode("utf-8"))
            for f in findings
            if f.code == "UNCLOSED_PAREN"
        ),
        default=0,
    )

    max_list_len = max(
        len(active_keys),
        len(repealed_keys),
        len(raw_keys),
        len(active_sub_keys),
        len(raw_child_keys),
        len(deadlines),
    )

    lines: list[str] = [
        "-- Auto-generated by formalizelaw_kr.linter.certgen. Do not edit manually.",
        "import FormalizeLawKR.Linter.Kernel",
        "",
        "open FormalizeLawKR.Linter",
        "",
        f"namespace {module_name}",
        "",
    ]
    if max_unclosed_bytes > 100 or max_list_len > 200:
        rec_depth = max(4096, max_unclosed_bytes * 24, max_list_len * 16)
        lines.extend([f"set_option maxRecDepth {rec_depth}", ""])

    lines.extend(
        [
            "def statuteIndex : StatuteIndex := {",
            f"  name := {_lean_str(statute.name)}",
            f"  effectiveDate := {statute.effective_date_yyyymmdd()}",
            f"  activeKeys := {_lean_str_list(active_keys)}",
            f"  repealedKeys := {_lean_str_list(repealed_keys)}",
            f"  sunsetDates := {_lean_sunset_list(deadlines)}",
            f"  rawKeys := {_lean_str_list(raw_keys)}",
            f"  activeSubKeys := {_lean_str_list(active_sub_keys)}",
            f"  rawChildKeys := {_lean_str_list(raw_child_keys)}",
            "}",
            "",
            f"def refDate : Nat := {ref_yyyymmdd}",
            "",
        ]
    )

    cert_findings = [f for f in findings if f.code != "DRAFTING_TYPO"]
    if not cert_findings:
        lines.extend(
            [
                "/-- No duplicate article designations exist in the parsed statute. -/",
                "theorem clean_no_duplicate_articles :",
                "    statuteIndex.rawKeys.all (fun k => !hasDuplicateKey statuteIndex.rawKeys k) = true := by",
                "  decide",
                "",
            ]
        )
    else:
        for i, finding in enumerate(cert_findings):
            lines.extend(_finding_theorem_lines(i, finding))
            lines.append("")

    lines.append(f"end {module_name}")
    lines.append("")
    return "\n".join(lines)


def write_lean_certificate(
    output_path: str | Path,
    statute: Statute,
    findings: list[Finding],
    reference_date: datetime.date | None = None,
    module_name: str = "FormalizeLawKR.Linter.Cert",
) -> Path:
    """Write a generated Lean 4 certificate module to disk."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    content = generate_lean_certificate(
        statute=statute,
        findings=findings,
        reference_date=reference_date,
        module_name=module_name,
    )
    out.write_text(content, encoding="utf-8")
    return out
