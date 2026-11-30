"""Korean statute XML parser, static linter, and Lean 4 certificate generator."""

from formalizelaw_kr.linter.certgen import (
    generate_lean_certificate,
    write_lean_certificate,
)
from formalizelaw_kr.linter.checks import (
    Finding,
    check_broken_junyong,
    check_dead_references,
    check_drafting_typos,
    check_duplicate_designations,
    check_expired_sunset_refs,
    check_unclosed_parens,
    extract_junyong_substitutions,
    extract_sunset_dates,
    lint_statute,
)
from formalizelaw_kr.linter.xml_parser import (
    Addendum,
    Article,
    Item,
    Paragraph,
    Statute,
    Subparagraph,
    fetch_statute_xml,
    normalize_article_key,
    parse_statute_file,
    parse_statute_xml,
)

__all__ = [
    "Addendum",
    "Article",
    "Finding",
    "Item",
    "Paragraph",
    "Statute",
    "Subparagraph",
    "check_broken_junyong",
    "check_dead_references",
    "check_drafting_typos",
    "check_duplicate_designations",
    "check_expired_sunset_refs",
    "check_unclosed_parens",
    "extract_junyong_substitutions",
    "extract_sunset_dates",
    "fetch_statute_xml",
    "generate_lean_certificate",
    "lint_statute",
    "normalize_article_key",
    "parse_statute_file",
    "parse_statute_xml",
    "write_lean_certificate",
]
