"""Cross-statute and 3-tier hierarchy reference checker for Korean statutes."""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from formalizelaw_kr.linter.checks import (
    _RE_EXTERNAL_MARKER,
    _RE_INTERNAL_REF,
    _RE_THIS_LAW_MARKER,
    Finding,
    _build_article_index,
    _check_target_exists,
    _external_ignored_spans,
    _format_citation_parts,
    _inside_any_span,
    _is_pure_chain_gap,
    _scan_offset_for_article_text,
    check_dead_references,
)
from formalizelaw_kr.linter.law_go_kr import (
    CORE_TAX_3TIER_STATUTES,
    CORE_TAX_FAMILIES,
    EXTERNAL_MINISTRY_STATUTES,
    KOREAN_TAX_STATUTES,
    LawGoKrMetadata,
    download_statute_html,
    parse_law_go_kr_file,
    resolve_full_3tier_statutes,
)
from formalizelaw_kr.linter.xml_parser import Article, Statute

_RE_LOCAL_ALIAS = re.compile(
    r"「([^」]+)」\s*\([^)]{0,120}?이하[^)]{0,60}?"
    r"[“\"'「]([가-힣]{1,12})[”\"'」](?:이?라\s*한다)?[^)]*\)"
)
_RE_HISTORICAL_OR_ADDENDUM = re.compile(
    r"(?:"
    r"종전(?:의)?"
    r"|개정(?:되기)?\s*전(?:의)?"
    r"|폐지(?:되기)?\s*전(?:의)?"
    r"|삭제(?:되기)?\s*전(?:의)?"
    r"|(?<![가-힣])구\s+(?=「|법(?![가-힣])|영(?![가-힣])|규칙(?![가-힣])|제\d+조)"
    r"|부칙"
    r")"
)
_RE_GAP_PAREN_STRIP = re.compile(
    r"\([^)]{0,250}(?:이하[^)]{0,80}(?:한다|같다)|말한다|제외한다|포함한다|한정한다|해당한다)\)"
)
_RE_QUOTED_TITLE = re.compile(r"^[「『]([^」』]+)[」』]$")
_RE_SAME_LAW = re.compile(
    r"^(?:같은\s*(법|영|규칙)|동법)(?:\s*(시행령|시행규칙))?$"
)
_RE_UNQUOTED_NAMED_STATUTE = re.compile(
    r"^([가-힣]{2,}(?:법|령|규칙|규정|조례)(?:\s*(?:시행령|시행규칙))?)$"
)
_RE_MISSING_LAW_WORD = re.compile(r"(?<![가-힣])같은\s*$")
_RE_SENTENCE_END = re.compile(r"(?<!\d)\.(?:\s|$)")


@dataclass(frozen=True)
class StatuteEntry:
    """Pre-indexed statute for fast article/paragraph/subparagraph lookups."""

    statute: Statute
    active_articles: dict[str, Article]
    repealed_keys: set[str]
    sub_index: dict[str, dict[str, tuple[bool, dict[str, bool]]]]


class MultiStatuteIndex:
    """Multi-statute index supporting explicit name lookup and 3-tier hierarchy resolution."""

    def __init__(self, statutes: Sequence[Statute]) -> None:
        self.entries: dict[str, StatuteEntry] = {}
        self._norm_to_name: dict[str, str] = {}
        for st in statutes:
            active_articles, repealed_keys, sub_index = _build_article_index(st)
            self.entries[st.name] = StatuteEntry(
                statute=st,
                active_articles=active_articles,
                repealed_keys=repealed_keys,
                sub_index=sub_index,
            )
            norm = re.sub(r"\s+", "", st.name)
            self._norm_to_name.setdefault(norm, st.name)

    def resolve_name(self, name: str) -> str | None:
        """Resolve a statute name (exact or whitespace-normalized) to canonical name in index."""
        cleaned = name.strip()
        if cleaned in self.entries:
            return cleaned
        norm = re.sub(r"\s+", "", cleaned)
        return self._norm_to_name.get(norm)

    def get(self, name: str) -> StatuteEntry | None:
        """Return the `StatuteEntry` for `name` if loaded."""
        canonical = self.resolve_name(name)
        return self.entries.get(canonical) if canonical is not None else None

    @staticmethod
    def parent_law_name(statute_name: str) -> str | None:
        """Return parent `법률` name for a `시행령` or `시행규칙`, else None."""
        s = statute_name.strip()
        if s.endswith("시행령"):
            return s[: -len("시행령")].strip()
        if s.endswith("시행규칙"):
            return s[: -len("시행규칙")].strip()
        return None

    @staticmethod
    def parent_decree_name(statute_name: str) -> str | None:
        """Return parent `시행령` name for a `시행규칙`, else None."""
        s = statute_name.strip()
        if s.endswith("시행규칙"):
            base = s[: -len("시행규칙")].strip()
            return f"{base} 시행령"
        return None

    def check_target(
        self,
        target_statute_name: str,
        article_key: str,
        para_no: str | None = None,
        sub_no: str | None = None,
    ) -> tuple[bool, str, str]:
        """Check whether `(article_key, para_no, sub_no)` is dead in `target_statute_name`."""
        entry = self.get(target_statute_name)
        if entry is None:
            return False, article_key, ""
        full_ref = article_key
        if para_no is not None:
            full_ref += f"제{para_no}항"
        if sub_no is not None:
            full_ref += f"제{sub_no}호"
        from formalizelaw_kr.linter.checks import _Citation

        cit = _Citation(
            article_key=article_key,
            para_no=para_no,
            sub_no=sub_no,
            full_ref=full_ref,
            start=0,
            end=0,
        )
        return _check_target_exists(
            cit, entry.active_articles, entry.repealed_keys, entry.sub_index
        )


def _extract_article_aliases(article: Article) -> dict[str, str]:
    """Extract explicit short aliases defined within an article (e.g., `「...」(이하 "법"이라 한다)`)."""
    aliases: dict[str, str] = {}
    for _, text in article.all_texts():
        for m in _RE_LOCAL_ALIAS.finditer(text):
            target = m.group(1).strip()
            alias = m.group(2).strip()
            aliases.setdefault(alias, target)
    return aliases


def _resolve_same_law_target(
    marker: str,
    last_quoted_statute: str | None,
    source_name: str,
    index: MultiStatuteIndex,
) -> tuple[str | None, str]:
    """Resolve `같은 법` / `같은 영` / `같은 규칙` / `동법` based on context."""
    m = _RE_SAME_LAW.match(marker.strip())
    if m is None:
        return None, "unknown"
    kind = m.group(1) or "법"
    sub_tier = m.group(2)

    if kind == "법":
        if last_quoted_statute is None:
            return None, "unknown"
        base = index.parent_law_name(last_quoted_statute) or last_quoted_statute
        candidate = f"{base} {sub_tier}" if sub_tier else base
        resolved = index.resolve_name(candidate)
        return resolved, "same_law"
    if kind == "영":
        if last_quoted_statute and last_quoted_statute.endswith("시행령"):
            return index.resolve_name(last_quoted_statute), "same_law"
        if last_quoted_statute:
            cand = index.resolve_name(f"{last_quoted_statute} 시행령")
            if cand:
                return cand, "same_law"
        parent_decree = index.parent_decree_name(source_name)
        if parent_decree:
            return index.resolve_name(parent_decree), "rule_to_decree"
        return None, "unknown"
    if kind == "규칙":
        if last_quoted_statute and last_quoted_statute.endswith("시행규칙"):
            return index.resolve_name(last_quoted_statute), "same_law"
        return None, "unknown"
    return None, "unknown"


def _classify_external_marker(
    marker_text: str,
    source_name: str,
    index: MultiStatuteIndex,
    local_aliases: dict[str, str],
    last_quoted_statute: str | None,
) -> tuple[str, str | None, str, str | None]:
    """Return `(scope_kind, target_statute_name, pattern_kind, new_last_quoted)`."""
    tok = marker_text.strip()

    qm = _RE_QUOTED_TITLE.match(tok)
    if qm:
        raw_title = qm.group(1).strip()
        if raw_title.startswith("구 "):
            return "HISTORICAL", None, "historical", last_quoted_statute
        resolved = index.resolve_name(raw_title)
        if resolved is None and raw_title in local_aliases:
            resolved = index.resolve_name(local_aliases[raw_title])
        if resolved is None:
            return "UNKNOWN_EXTERNAL", None, "unindexed_quoted", raw_title
        if resolved == source_name:
            return "SELF", None, "self_quoted", resolved
        return "STATUTE", resolved, "explicit_quoted", resolved

    if tok == "부칙" or tok == "협정":
        return "UNKNOWN_EXTERNAL", None, "non_statute_marker", last_quoted_statute

    if _RE_SAME_LAW.match(tok):
        resolved, pat = _resolve_same_law_target(
            tok, last_quoted_statute, source_name, index
        )
        if resolved is None:
            return "UNKNOWN_EXTERNAL", None, "unresolved_same_law", last_quoted_statute
        if resolved == source_name:
            return "SELF", None, "self_same_law", last_quoted_statute
        return "STATUTE", resolved, pat, last_quoted_statute

    if tok == "법":
        if "법" in local_aliases:
            aliased = index.resolve_name(local_aliases["법"])
            if aliased is None:
                return "UNKNOWN_EXTERNAL", None, "unindexed_alias", last_quoted_statute
            if aliased == source_name:
                return "SELF", None, "self_alias", last_quoted_statute
            pat = (
                "decree_to_law"
                if source_name.endswith("시행령")
                and aliased == index.parent_law_name(source_name)
                else (
                    "rule_to_law"
                    if source_name.endswith("시행규칙")
                    and aliased == index.parent_law_name(source_name)
                    else "alias_law"
                )
            )
            return "STATUTE", aliased, pat, last_quoted_statute
        parent_law = index.parent_law_name(source_name)
        if parent_law:
            resolved = index.resolve_name(parent_law)
            if resolved:
                pat = (
                    "decree_to_law"
                    if source_name.endswith("시행령")
                    else "rule_to_law"
                )
                return "STATUTE", resolved, pat, last_quoted_statute
        return "UNKNOWN_EXTERNAL", None, "bare_law", last_quoted_statute

    if tok == "영":
        if "영" in local_aliases:
            aliased = index.resolve_name(local_aliases["영"])
            if aliased is None:
                return "UNKNOWN_EXTERNAL", None, "unindexed_alias", last_quoted_statute
            if aliased == source_name:
                return "SELF", None, "self_alias", last_quoted_statute
            pat = (
                "rule_to_decree"
                if source_name.endswith("시행규칙")
                and aliased == index.parent_decree_name(source_name)
                else "alias_decree"
            )
            return "STATUTE", aliased, pat, last_quoted_statute
        parent_decree = index.parent_decree_name(source_name)
        if parent_decree:
            resolved = index.resolve_name(parent_decree)
            if resolved:
                return "STATUTE", resolved, "rule_to_decree", last_quoted_statute
        return "UNKNOWN_EXTERNAL", None, "bare_decree", last_quoted_statute

    if tok == "규칙":
        if "규칙" in local_aliases:
            aliased = index.resolve_name(local_aliases["규칙"])
            if aliased == source_name:
                return "SELF", None, "self_alias", last_quoted_statute
            if aliased:
                return "STATUTE", aliased, "alias_rule", last_quoted_statute
        return "UNKNOWN_EXTERNAL", None, "bare_rule", last_quoted_statute

    unq = _RE_UNQUOTED_NAMED_STATUTE.match(tok)
    if unq:
        raw_unq = unq.group(1)
        resolved = index.resolve_name(raw_unq)
        if resolved is None and raw_unq in local_aliases:
            resolved = index.resolve_name(local_aliases[raw_unq])
            if resolved is not None:
                if resolved == source_name:
                    return "SELF", None, "self_alias", last_quoted_statute
                return "STATUTE", resolved, "alias_named", resolved
        if resolved is None:
            return "UNKNOWN_EXTERNAL", None, "unindexed_named", last_quoted_statute
        if resolved == source_name:
            return "SELF", None, "self_named", last_quoted_statute
        return "STATUTE", resolved, "unquoted_named", resolved

    return "UNKNOWN_EXTERNAL", None, "other", last_quoted_statute


def check_cross_statute_references(
    statute: Statute,
    index: MultiStatuteIndex,
    *,
    include_sub_units: bool = True,
) -> list[Finding]:
    """Check cross-statute and 3-tier hierarchy references emitted from `statute`."""
    findings: list[Finding] = []
    source_name = statute.name

    for art in statute.articles:
        if art.is_repealed:
            continue
        local_aliases = _extract_article_aliases(art)

        for loc, text in art.all_texts():
            offset = _scan_offset_for_article_text(loc, art.key, text)
            ignored_spans = _external_ignored_spans(text)
            prev_end = offset
            scope_kind = "SELF"
            scope_statute: str | None = None
            scope_pattern = "self"
            last_quoted_statute: str | None = None
            in_historical = False
            paren_stack: list[tuple[str, str | None, str, bool]] = []

            for m in _RE_INTERNAL_REF.finditer(text, offset):
                if _inside_any_span(m.start(), m.end(), ignored_spans):
                    continue

                gap = text[prev_end : m.start()]
                prev_end = m.end()

                gap_clean = _RE_GAP_PAREN_STRIP.sub("", gap)
                # Preserve historical warning if it was inside a stripped parenthetical (e.g. `(개정되기 전의 것을 말한다)`)
                stripped_historical = bool(_RE_HISTORICAL_OR_ADDENDUM.search(gap)) and not bool(
                    _RE_HISTORICAL_OR_ADDENDUM.search(gap_clean)
                )

                segments: list[str | tuple[str]] = []
                buf: list[str] = []
                open_delta = 0
                for ch in gap_clean:
                    if ch == "(":
                        if buf:
                            segments.append("".join(buf))
                            buf.clear()
                        segments.append(("(",))
                        open_delta += 1
                    elif ch == ")" and (len(paren_stack) + open_delta) > 0:
                        if buf:
                            segments.append("".join(buf))
                            buf.clear()
                        segments.append((")",))
                        open_delta -= 1
                    else:
                        buf.append(ch)
                if buf:
                    segments.append("".join(buf))

                for seg in segments:
                    if seg == ("(",):
                        paren_stack.append(
                            (scope_kind, scope_statute, scope_pattern, in_historical)
                        )
                        continue
                    if seg == (")",):
                        if paren_stack:
                            (
                                scope_kind,
                                scope_statute,
                                scope_pattern,
                                in_historical,
                            ) = paren_stack.pop()
                        continue
                    assert isinstance(seg, str)

                    if _RE_SENTENCE_END.search(seg):
                        in_historical = False
                    seg_hist = bool(_RE_HISTORICAL_OR_ADDENDUM.search(seg))

                    this_matches = list(_RE_THIS_LAW_MARKER.finditer(seg))
                    this_spans = [(tm.start(), tm.end()) for tm in this_matches]
                    ext_matches = [
                        em
                        for em in _RE_EXTERNAL_MARKER.finditer(seg)
                        if not _inside_any_span(em.start(), em.end(), this_spans)
                    ]
                    last_ext = ext_matches[-1] if ext_matches else None
                    last_this = this_matches[-1] if this_matches else None

                    if last_this is not None and (
                        last_ext is None or last_this.end() >= last_ext.end()
                    ):
                        scope_kind = "SELF"
                        scope_statute = None
                        scope_pattern = "self"
                        in_historical = seg_hist
                    elif last_ext is not None:
                        tail = seg[last_ext.end() :]
                        if _is_pure_chain_gap(tail, from_external=True) or re.fullmatch(
                            r"[\s제\d편장절관의()“”\"'중,ㆍ및또는]*", tail
                        ):
                            prev_statute = scope_statute
                            (
                                scope_kind,
                                scope_statute,
                                scope_pattern,
                                last_quoted_statute,
                            ) = _classify_external_marker(
                                last_ext.group(0),
                                source_name,
                                index,
                                local_aliases,
                                last_quoted_statute,
                            )
                            if seg_hist:
                                in_historical = True
                            elif scope_pattern != "same_law" and scope_statute != prev_statute:
                                in_historical = False
                        else:
                            scope_kind = "SELF"
                            scope_statute = None
                            scope_pattern = "self"
                            in_historical = seg_hist
                    else:
                        if seg_hist:
                            in_historical = True
                        if scope_kind != "SELF" and not _is_pure_chain_gap(
                            seg, from_external=True
                        ):
                            scope_kind = "SELF"
                            scope_statute = None
                            scope_pattern = "self"

                if stripped_historical:
                    in_historical = True

                if scope_kind == "SELF" and _RE_MISSING_LAW_WORD.search(text[: m.start()]):
                    # e.g., `같은 제38조의3` where `법` was omitted; cannot resolve reliably
                    continue

                if in_historical or scope_kind == "HISTORICAL":
                    continue

                if scope_kind != "STATUTE" or scope_statute is None:
                    continue

                art_key, para_no, sub_no, full_ref = _format_citation_parts(m)
                if not include_sub_units:
                    para_no = None
                    sub_no = None
                    full_ref = art_key

                is_dead, target_ref, reason = index.check_target(
                    scope_statute, art_key, para_no, sub_no
                )
                if is_dead:
                    findings.append(
                        Finding(
                            code="CROSS_STATUTE_DEAD_REF",
                            location=loc,
                            message=(
                                f"Cross-statute citation '{scope_statute} {full_ref}' "
                                f"at {source_name} {loc} refers to a {reason.replace('_', ' ')}."
                            ),
                            target_ref=f"{scope_statute} {target_ref}",
                            detail={
                                "source_statute": source_name,
                                "target_statute": scope_statute,
                                "article_key": art_key,
                                "sub_key": target_ref if para_no is not None else None,
                                "full_ref": full_ref,
                                "reason": reason,
                                "pattern": scope_pattern,
                                "context": text,
                            },
                        )
                    )

    return findings


@dataclass(frozen=True)
class CrossStatuteAuditEntry:
    """Combined intra-statute and cross-statute audit result for one statute."""

    statute: Statute
    metadata: LawGoKrMetadata | None
    intra_dead_refs: tuple[Finding, ...]
    cross_dead_refs: tuple[Finding, ...]
    all_intra_findings: tuple[Finding, ...]


@dataclass(frozen=True)
class CrossStatuteAuditReport:
    """Aggregate report across a multi-statute corpus."""

    entries: tuple[CrossStatuteAuditEntry, ...]
    reference_date: datetime.date


def run_cross_statute_audit(
    statutes_with_meta: Sequence[tuple[Statute, LawGoKrMetadata | None]],
    reference_date: datetime.date | None = None,
    include_sub_units: bool = True,
) -> CrossStatuteAuditReport:
    """Run intra-statute `DEAD_REFERENCE` and cross-statute dead-reference checks."""
    from formalizelaw_kr.linter.checks import lint_statute

    ref_date = reference_date or datetime.date.today()
    index = MultiStatuteIndex([st for st, _ in statutes_with_meta])
    audit_entries: list[CrossStatuteAuditEntry] = []

    for st, meta in statutes_with_meta:
        intra_all = tuple(lint_statute(st, reference_date=ref_date))
        intra_dead = tuple(f for f in intra_all if f.code == "DEAD_REFERENCE")
        cross_dead = tuple(
            check_cross_statute_references(
                st, index, include_sub_units=include_sub_units
            )
        )
        audit_entries.append(
            CrossStatuteAuditEntry(
                statute=st,
                metadata=meta,
                intra_dead_refs=intra_dead,
                cross_dead_refs=cross_dead,
                all_intra_findings=intra_all,
            )
        )

    return CrossStatuteAuditReport(
        entries=tuple(audit_entries),
        reference_date=ref_date,
    )


def load_cached_statutes(
    law_names: Sequence[str],
    cache_dir: Path,
    refresh: bool = False,
    delay: float = 0.25,
) -> list[tuple[Statute, LawGoKrMetadata]]:
    """Load statutes from `cache_dir` (downloading via `law_go_kr` if missing or `refresh`)."""
    loaded: list[tuple[Statute, LawGoKrMetadata]] = []
    for name in law_names:
        meta, html_path = download_statute_html(
            name, cache_dir=cache_dir, refresh=refresh, delay=delay
        )
        st = parse_law_go_kr_file(
            html_path, law_name=meta.name, effective_date=meta.ef_yd
        )
        loaded.append((st, meta))
    return loaded


def load_full_3tier_statutes(
    cache_dir: Path,
    refresh: bool = False,
    delay: float = 0.25,
    include_external: bool = True,
) -> list[tuple[Statute, LawGoKrMetadata]]:
    """Load all 35 tax laws' existing 3-tier statutes plus optional external ministry statutes."""
    resolved = resolve_full_3tier_statutes(
        tax_laws=KOREAN_TAX_STATUTES,
        external_laws=EXTERNAL_MINISTRY_STATUTES,
        cache_dir=cache_dir,
        refresh=refresh,
        delay=delay,
        include_external=include_external,
    )
    loaded: list[tuple[Statute, LawGoKrMetadata]] = []
    for meta, html_path in resolved:
        st = parse_law_go_kr_file(
            html_path, law_name=meta.name, effective_date=meta.ef_yd
        )
        loaded.append((st, meta))
    return loaded


def _build_cli() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="formalizelaw_kr.linter.cross_statute",
        description="Audit cross-statute and 3-tier hierarchy references across Korean tax and external statutes.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--core-3tier",
        action="store_true",
        help="Audit the 27 statutes (법률, 시행령, 시행규칙) for the 9 core Korean tax laws (default).",
    )
    mode.add_argument(
        "--full-3tier",
        action="store_true",
        help="Audit all 35 tax laws' existing 3-tier statutes plus 14 external ministry statutes.",
    )
    parser.add_argument(
        "--no-external",
        action="store_true",
        help="When using --full-3tier, exclude the 14 external ministry statutes.",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path(".cache/law-go-kr"),
        help="Directory containing cached law.go.kr HTML files.",
    )
    parser.add_argument(
        "--ref-date",
        type=datetime.date.fromisoformat,
        default=datetime.date(2026, 11, 30),
        help="Reference date (YYYY-MM-DD).",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Re-download HTML from law.go.kr even if cached.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.25,
        help="Polite delay in seconds between HTTP requests.",
    )
    parser.add_argument(
        "--articles-only",
        action="store_true",
        help="Check article-level cross-references only (skip paragraph/subparagraph sub-units).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output machine-readable JSON.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_cli().parse_args(argv)
    if args.full_3tier:
        loaded = load_full_3tier_statutes(
            cache_dir=args.cache_dir,
            refresh=args.refresh,
            delay=args.delay,
            include_external=not args.no_external,
        )
        families = list(KOREAN_TAX_STATUTES)
    else:
        loaded = load_cached_statutes(
            CORE_TAX_3TIER_STATUTES,
            cache_dir=args.cache_dir,
            refresh=args.refresh,
            delay=args.delay,
        )
        families = list(CORE_TAX_FAMILIES)
    report = run_cross_statute_audit(
        loaded,
        reference_date=args.ref_date,
        include_sub_units=not args.articles_only,
    )

    total_articles = sum(len(e.statute.articles) for e in report.entries)
    total_repealed = sum(
        sum(1 for a in e.statute.articles if a.is_repealed) for e in report.entries
    )
    total_intra = sum(len(e.intra_dead_refs) for e in report.entries)
    total_cross = sum(len(e.cross_dead_refs) for e in report.entries)

    if args.json:
        payload = {
            "reference_date": report.reference_date.isoformat(),
            "families": families,
            "statutes_scanned": len(report.entries),
            "articles_scanned": total_articles,
            "repealed_articles": total_repealed,
            "intra_dead_refs": total_intra,
            "cross_dead_refs": total_cross,
            "statutes": [
                {
                    "name": e.statute.name,
                    "law_type": e.statute.law_type,
                    "effective_date": e.statute.effective_date,
                    "lsi_seq": e.metadata.lsi_seq if e.metadata else None,
                    "ef_yd": e.metadata.ef_yd if e.metadata else None,
                    "articles": len(e.statute.articles),
                    "repealed_articles": sum(
                        1 for a in e.statute.articles if a.is_repealed
                    ),
                    "intra_dead_refs": [f.to_dict() for f in e.intra_dead_refs],
                    "cross_dead_refs": [f.to_dict() for f in e.cross_dead_refs],
                }
                for e in report.entries
            ],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(
            f"3-Tier Cross-Statute Audit (ref={report.reference_date.isoformat()}, "
            f"statutes={len(report.entries)}, articles={total_articles} "
            f"[repealed {total_repealed}])"
        )
        print(
            f"Raw Intra-Statute DEAD_REFERENCE: {total_intra} | "
            f"Raw CROSS_STATUTE_DEAD_REF: {total_cross}"
        )
        for e in report.entries:
            rep = sum(1 for a in e.statute.articles if a.is_repealed)
            print(
                f"  - {e.statute.name} [{e.statute.law_type}] "
                f"(eff={e.statute.effective_date}, arts={len(e.statute.articles)} "
                f"[{rep} del], intra_dead={len(e.intra_dead_refs)}, "
                f"cross_dead={len(e.cross_dead_refs)})"
            )
        for e in report.entries:
            if e.intra_dead_refs or e.cross_dead_refs:
                print(f"\n=== {e.statute.name} ===")
                for f in e.intra_dead_refs:
                    print(
                        f"  [INTRA:{f.detail.get('reason')}] {f.location} -> {f.target_ref}"
                    )
                for f in e.cross_dead_refs:
                    print(
                        f"  [CROSS:{f.detail.get('pattern')}:{f.detail.get('reason')}] "
                        f"{f.location} -> {f.target_ref}"
                    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
