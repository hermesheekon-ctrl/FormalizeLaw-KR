"""Static lint checks for parsed Korean statutes."""

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass, field
from typing import Any

from formalizelaw_kr.linter.xml_parser import Article, Statute

_RE_LEADING_ARTICLE_HEADER = re.compile(
    r"^\s*제\s*\d+\s*조(?:\s*의\s*\d+)?(?:\s*\([^)]*\))?\s*"
)
_RE_INTERNAL_REF = re.compile(
    r"제(\d+)조(?:의\s*(\d+))?(?:제(\d+)항)?(?:제(\d+)호(?:의\s*(\d+)(?!(?:\s*세대|\s*가구|\s*인|\s*개|\s*년|\s*월|\s*일|\s*차|\s*배|\s*층)))?)?"
)
_RE_JUNYONG_REF = re.compile(
    r"(제(\d+)조(?:의\s*(\d+))?(?:제(\d+)항)?(?:제(\d+)호(?:의\s*(\d+))?)?)\s*(?:을|를)\s*(?:각각\s*)?준용(?:한다|하는)"
)
_RE_EXTERNAL_PREFIX = re.compile(
    r"(?:"
    r"「[^」]+」"
    r"|『[^』]+』"
    r"|(?<![가-힣])(?:같은\s*(?:법|영|규칙)|동법)(?:\s*시행령|\s*시행규칙)?"
    r"|(?!이\s*(?:법|영|규칙))(?!관계\s*(?:법|영|규칙))(?!다른\s*(?:법|영|규칙))[가-힣]{2,}(?:법|령|규칙|규정|조례)(?:\s*시행령|\s*시행규칙)?"
    r"|(?<![가-힣])(?:법|영|규칙)(?![가-힣])"
    r"|부칙"
    r"|협정"
    r")\s*$"
)
_RE_EXTERNAL_MARKER = re.compile(
    r"(?:"
    r"「[^」]+」"
    r"|『[^』]+』"
    r"|(?<![가-힣])(?:같은\s*(?:법|영|규칙)|동법)(?:\s*시행령|\s*시행규칙)?"
    r"|(?!이\s*(?:법|영|규칙))(?!관계\s*(?:법|영|규칙))(?!다른\s*(?:법|영|규칙))[가-힣]{2,}(?:법|령|규칙|규정|조례)(?:\s*시행령|\s*시행규칙)?"
    r"|(?<![가-힣])(?:법|영|규칙)(?![가-힣])"
    r"|부칙"
    r"|협정"
    r")"
)
_RE_THIS_LAW_MARKER = re.compile(r"(?<![가-힣])(?:이\s*(?:법|영|규칙)|본(?:법|영|규칙)|이\s*조)")
_RE_QUOTED_LAW_TITLE = re.compile(r"「[^」]+」|『[^』]+』")
_RE_HISTORICAL_PREFIX = re.compile(r"(?:종전|구)\s*$")
_RE_SUNSET_DATE = re.compile(
    r"(\d{4})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일\s*까지"
)
_RE_SUNSET_RANGE_START = re.compile(
    r"\d{4}\s*년\s*\d{1,2}\s*월\s*\d{1,2}\s*일\s*부터\s*$"
)
_RE_JUNYONG_SUBSTITUTION = re.compile(
    r'["“\'「]([^"”\'」]+)["”\'」]\s*(?:은|는)\s*["“\'「]([^"”\'」]+)["”\'」]\s*(?:으로|로)\s*(?=(?:,|하고|보며|본다))'
)
_RE_JUNYONG_LHS_CLAUSE = re.compile(
    r'((?:["“][^"”]+["”]\s*(?:,|및|또는)?\s*)+)(?:은|는)\s*(?:각각\s*)?["“]'
)
_RE_EXTERNAL_JUNYONG = re.compile(
    r"(?:「[^」]+」|『[^』]+』|같은\s*법|(?!이\s*법)[가-힣]{2,}(?:법|령|규칙|규정|조례))[^.\n]*준용"
)
_RE_MISSING_LAW_WORD_PREFIX = re.compile(r"(?<![가-힣])같은\s*$")
_RE_MISSING_LAW_WORD = re.compile(
    r"(?<![가-힣])같은\s+(제\d+조(?:의\s*\d+)?(?:제\d+항)?(?:제\d+호(?:의\s*\d+)?)?)"
)
_RE_ENUM_ARTICLE_ITEM = re.compile(
    r"(제)?(\d+조(?:의\s*\d+)?(?:제\d+항)?(?:제\d+호(?:의\s*\d+)?)?)"
    r"(?=$|[\s,ㆍ()\[\]의에부터까지및또는와과이나제])"
)
_RE_ENUM_CONNECTOR = re.compile(r"^[\s,ㆍ및또는와과부터까지()]*$")
_RE_LINE_SUBITEM = re.compile(r"(?m)^\s*(?:\d+(?:의\d+)?|[가-힣])\)")
_RE_INLINE_SUBITEM_BOUND = re.compile(
    r"(?:(?<=[가-힣]목)\s*\d+(?:의\d+)?\)"
    r"|(?<=같은\s목)\s*(?:\d+(?:의\d+)?|[가-힣])\)"
    r"|(?<=[\[\ㆍ])(?:\d+(?:의\d+)?|[가-힣])\)"
    r"|(?<=\))(?:\d+(?:의\d+)?|[가-힣])\))"
)
_RE_UNMATCHED_SUBITEM_BEFORE = re.compile(
    r"(?:^|[\s,ㆍ])(?:\d{1,3}(?:의\d+)?|[가-힣])$"
)
_RE_UNMATCHED_SUBITEM_AFTER = re.compile(
    r"^\s*(?:부터|까지|및|또는|와|과|간|외|에\s*(?:따른|해당|규정)|의\s)"
)

_PAREN_OPEN_TO_CLOSE: dict[str, str] = {"(": ")", "[": "]", "「": "」"}
_PAREN_CLOSE: set[str] = set(_PAREN_OPEN_TO_CLOSE.values())


@dataclass(frozen=True)
class Finding:
    """Structured static-analysis finding emitted by the linter."""

    code: str
    location: str
    message: str
    target_ref: str
    detail: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize finding into a JSON-compatible dictionary."""
        return {
            "code": self.code,
            "location": self.location,
            "message": self.message,
            "target_ref": self.target_ref,
            "detail": dict(self.detail),
        }


@dataclass(frozen=True)
class _Citation:
    article_key: str
    para_no: str | None
    sub_no: str | None
    full_ref: str
    start: int
    end: int

    @property
    def has_sub_unit(self) -> bool:
        return self.para_no is not None


def _build_article_index(
    statute: Statute,
) -> tuple[
    dict[str, Article],
    set[str],
    dict[str, dict[str, tuple[bool, dict[str, bool]]]],
]:
    """Return active article map, repealed keys, and active paragraph/subparagraph maps."""
    active_articles: dict[str, Article] = {}
    repealed_keys: set[str] = set()
    # article_key -> para_no -> (is_active, {sub_no: is_active})
    sub_index: dict[str, dict[str, tuple[bool, dict[str, bool]]]] = {}

    for art in statute.articles:
        if art.is_repealed:
            repealed_keys.add(art.key)
            continue
        if art.key not in active_articles:
            active_articles[art.key] = art
            para_map: dict[str, tuple[bool, dict[str, bool]]] = {}
            for para in art.paragraphs:
                sub_map: dict[str, bool] = {}
                for sub in para.subparagraphs:
                    sub_map[sub.normalized_number] = not sub.is_repealed
                para_map[para.normalized_number] = (not para.is_repealed, sub_map)
            sub_index[art.key] = para_map

    return active_articles, repealed_keys, sub_index


def _format_citation_parts(match: re.Match[str]) -> tuple[str, str | None, str | None, str]:
    art_no = str(int(match.group(1)))
    branch_no = match.group(2)
    art_key = f"제{art_no}조의{int(branch_no)}" if branch_no else f"제{art_no}조"

    para_no = str(int(match.group(3))) if match.group(3) else None
    sub_raw = match.group(4)
    sub_branch = match.group(5)
    if sub_raw:
        sub_no = f"{int(sub_raw)}의{int(sub_branch)}" if sub_branch else str(int(sub_raw))
    else:
        sub_no = None

    full_ref = art_key
    if para_no is not None:
        full_ref += f"제{para_no}항"
    if sub_no is not None:
        full_ref += f"제{sub_no}호"
    return art_key, para_no, sub_no, full_ref


def _is_pure_chain_gap(gap: str, from_external: bool = False) -> bool:
    """Return True if `gap` only contains citation-list connectors between sibling citations."""
    g = re.sub(r"\([^)]{1,250}(?:제외한다|한정한다|포함한다|해당한다|이하[^)]*한다)\)", "", gap)
    if from_external:
        # Exiting an inline parenthetical (e.g. `「관세법」 제270조(제271조제2항...포함한다), 제270조의2`)
        g = re.sub(r"^[^(]{0,120}(?:포함한다|제외한다|한정한다|해당한다|말한다)\)", "", g)
        # Parallel external citations sharing a preposition (e.g. `제8조에 따른 종합계획 및 제9조`)
        g = re.sub(r"에\s*따른\s*[가-힣]{2,12}\s*(?=(?:및|또는|와|과|,))", "", g)
        # Unprefixed enumerated external articles where "제" was dropped (e.g. `103조의19, 103조의34`)
        g = re.sub(
            r"(?<![가-힣\d])\d+조(?:의\s*\d+)?(?=$|[\s,ㆍ()\[\]의에부터까지및또는와과이나제])",
            "",
            g,
        )
    g = re.sub(r"제\d+(?:편|장|절|관|항|호)(?:의\s*\d+)?", "", g)
    g = re.sub(r"(?:[가-힣]목|\d+의\d+|\d+\))", "", g)
    g = re.sub(r"(?:각\s*호|계산식|외의|부분|이외의|본문|단서|전문)", "", g)
    return bool(
        re.fullmatch(
            r"[\s,ㆍ및또는와과이나부터까지에서각같은조항호목의규정전단후단본문단서()\[\]“”\"'중]*",
            g,
        )
    )


def _external_ignored_spans(text: str) -> list[tuple[int, int]]:
    """Return spans inside `「...」`/`『...』` titles or LHS of external `준용` substitutions."""
    spans: list[tuple[int, int]] = [
        (m.start(), m.end()) for m in _RE_QUOTED_LAW_TITLE.finditer(text)
    ]
    if _RE_EXTERNAL_JUNYONG.search(text):
        for m in _RE_JUNYONG_SUBSTITUTION.finditer(text):
            spans.append((m.start(1), m.end(1)))
        for m in _RE_JUNYONG_LHS_CLAUSE.finditer(text):
            spans.append((m.start(1), m.end(1)))
    return spans


def _inside_any_span(start: int, end: int, spans: list[tuple[int, int]]) -> bool:
    return any(s <= start and end <= e for s, e in spans)


def _is_external_citation(text: str, start: int) -> bool:
    prefix = text[:start]
    if re.search(
        r"(?<![가-힣])(?:이\s*(?:법|영|규칙)|본(?:법|영|규칙)|관계\s*(?:법|영|규칙)|다른\s*(?:법|영|규칙))\s*$",
        prefix,
    ):
        return False
    if _RE_MISSING_LAW_WORD_PREFIX.search(prefix):
        return True
    return bool(_RE_EXTERNAL_PREFIX.search(prefix))


def _scan_offset_for_article_text(location: str, article_key: str, text: str) -> int:
    """Skip leading `제N조(제목)` header on article-level text."""
    if location != article_key:
        return 0
    m = _RE_LEADING_ARTICLE_HEADER.match(text)
    return m.end() if m else 0


def _iter_internal_citations(
    text: str, start_offset: int = 0
) -> list[_Citation]:
    citations: list[_Citation] = []
    ignored_spans = _external_ignored_spans(text)
    prev_end = start_offset
    in_external_scope = False
    paren_stack: list[bool] = []

    for m in _RE_INTERNAL_REF.finditer(text, start_offset):
        if _inside_any_span(m.start(), m.end(), ignored_spans):
            continue

        gap = text[prev_end : m.start()]
        prev_end = m.end()

        if _RE_HISTORICAL_PREFIX.search(gap):
            in_external_scope = False
            continue

        gap_clean = re.sub(
            r"\([^)]{0,250}(?:이하[^)]{0,80}(?:한다|같다)|말한다|제외한다|포함한다|한정한다|해당한다)\)",
            "",
            gap,
        )
        # Walk `gap_clean` keeping track of actual open `(` so sub-item markers like `2)`
        # when `paren_stack` is empty remain intact in the chain segment.
        segments: list[str | tuple[str]] = []
        buf: list[str] = []
        for ch in gap_clean:
            if ch == "(":
                if buf:
                    segments.append("".join(buf))
                    buf.clear()
                segments.append(("(",))
            elif ch == ")" and (
                len(paren_stack)
                + sum(1 for s in segments if s == ("(",))
                - sum(1 for s in segments if s == (")",))
                > 0
            ):
                if buf:
                    segments.append("".join(buf))
                    buf.clear()
                segments.append((")",))
            else:
                buf.append(ch)
        if buf:
            segments.append("".join(buf))

        for seg in segments:
            if seg == ("(",):
                paren_stack.append(in_external_scope)
                continue
            if seg == (")",):
                if paren_stack:
                    in_external_scope = paren_stack.pop()
                continue
            assert isinstance(seg, str)

            this_matches = list(_RE_THIS_LAW_MARKER.finditer(seg))
            this_spans = [(tm.start(), tm.end()) for tm in this_matches]
            ext_matches = [
                em
                for em in _RE_EXTERNAL_MARKER.finditer(seg)
                if not _inside_any_span(em.start(), em.end(), this_spans)
            ]
            last_ext = ext_matches[-1].end() if ext_matches else -1
            last_this = this_matches[-1].end() if this_matches else -1

            if last_this > last_ext:
                in_external_scope = False
            elif last_ext >= 0:
                tail = seg[last_ext:]
                in_external_scope = _is_pure_chain_gap(tail, from_external=True) or bool(
                    re.fullmatch(r"[\s제\d편장절관의()“”\"'중,ㆍ및또는]*", tail)
                )
            elif in_external_scope:
                if not _is_pure_chain_gap(seg, from_external=True):
                    in_external_scope = False

        if in_external_scope or _is_external_citation(text, m.start()):
            in_external_scope = True
            continue

        art_key, para_no, sub_no, full_ref = _format_citation_parts(m)
        citations.append(
            _Citation(
                article_key=art_key,
                para_no=para_no,
                sub_no=sub_no,
                full_ref=full_ref,
                start=m.start(),
                end=m.end(),
            )
        )
    return citations


def _junyong_ref_spans(text: str, start_offset: int = 0) -> set[tuple[int, int]]:
    internal_spans = {
        (c.start, c.end) for c in _iter_internal_citations(text, start_offset)
    }
    spans: set[tuple[int, int]] = set()
    for m in _RE_JUNYONG_REF.finditer(text, start_offset):
        span = (m.start(1), m.end(1))
        if span in internal_spans:
            spans.add(span)
    return spans


def _check_target_exists(
    cit: _Citation,
    active_articles: dict[str, Article],
    repealed_keys: set[str],
    sub_index: dict[str, dict[str, tuple[bool, dict[str, bool]]]],
) -> tuple[bool, str, str]:
    """Return `(is_dead, target_ref, reason)`."""
    if cit.article_key in repealed_keys:
        return True, cit.article_key, "repealed_article"
    if cit.article_key not in active_articles:
        return True, cit.article_key, "missing_article"

    if cit.para_no is not None:
        para_map = sub_index.get(cit.article_key, {})
        if cit.para_no not in para_map:
            return True, cit.full_ref, "missing_paragraph"
        para_active, sub_map = para_map[cit.para_no]
        if not para_active:
            return True, cit.full_ref, "repealed_paragraph"
        if cit.sub_no is not None:
            if cit.sub_no not in sub_map:
                return True, cit.full_ref, "missing_subparagraph"
            if not sub_map[cit.sub_no]:
                return True, cit.full_ref, "repealed_subparagraph"

    return False, cit.full_ref, ""


def extract_junyong_substitutions(text: str) -> list[tuple[str, str]]:
    """Extract mutatis mutandis substitution pairs like `("A", "B")` from `'A'는 'B'로 본다`."""
    return [(m.group(1), m.group(2)) for m in _RE_JUNYONG_SUBSTITUTION.finditer(text)]


def _strip_korean_subitem_markers(text: str) -> str:
    """Remove unambiguous Korean statutory sub-item markers (`1)`, `가)`, `가목1)`) before checking."""
    cleaned = _RE_LINE_SUBITEM.sub("", text)
    prev = None
    while prev != cleaned:
        prev = cleaned
        cleaned = _RE_INLINE_SUBITEM_BOUND.sub("", cleaned)
    return cleaned


def _is_unmatched_korean_subitem_paren(cleaned: str, idx: int) -> bool:
    """Return True if an unmatched `)` at `idx` is a Korean sub-item citation (`1)부터`, `가) 및`)."""
    before = cleaned[:idx]
    if re.search(r"(?:별표|서식)\s*\d+(?:의\d+)?$", before):
        return False
    if not _RE_UNMATCHED_SUBITEM_BEFORE.search(before):
        return False
    after = cleaned[idx + 1 :]
    return bool(_RE_UNMATCHED_SUBITEM_AFTER.match(after))


def find_unbalanced_paren_reason(text: str) -> str | None:
    """Return a short reason string if `text` has unclosed or mismatched delimiters, else None."""
    cleaned = _strip_korean_subitem_markers(text)
    stack: list[str] = []
    for idx, ch in enumerate(cleaned):
        if ch in _PAREN_OPEN_TO_CLOSE:
            stack.append(ch)
        elif ch in _PAREN_CLOSE:
            if ch == ")" and (not stack or stack[-1] != "("):
                if _is_unmatched_korean_subitem_paren(cleaned, idx):
                    continue
            if not stack:
                return f"unexpected closing delimiter '{ch}'"
            top = stack.pop()
            if _PAREN_OPEN_TO_CLOSE[top] != ch:
                return f"mismatched delimiter: expected '{_PAREN_OPEN_TO_CLOSE[top]}', got '{ch}'"
    if stack:
        unclosed = "".join(stack)
        return f"unclosed delimiter(s): '{unclosed}'"
    return None


def extract_sunset_dates(statute: Statute) -> dict[str, datetime.date]:
    """Extract latest sunset deadline (`YYYY년 MM월 DD일까지`) per active article."""
    deadlines: dict[str, datetime.date] = {}
    for art in statute.articles:
        if art.is_repealed:
            continue
        full = art.full_text()
        for m in _RE_SUNSET_DATE.finditer(full):
            before = full[max(0, m.start() - 32) : m.start()]
            after = full[m.end() : min(len(full), m.end() + 5)]
            if _RE_SUNSET_RANGE_START.search(before):
                continue
            if after.startswith("는") or after.startswith("의 기간"):
                continue
            try:
                dt = datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                continue
            prev = deadlines.get(art.key)
            if prev is None or dt > prev:
                deadlines[art.key] = dt
    return deadlines


def check_dead_references(statute: Statute) -> list[Finding]:
    """Check for internal citations pointing to missing or repealed articles/paragraphs/subparagraphs."""
    active_articles, repealed_keys, sub_index = _build_article_index(statute)
    findings: list[Finding] = []

    for art in statute.articles:
        if art.is_repealed:
            continue
        for loc, text in art.all_texts():
            offset = _scan_offset_for_article_text(loc, art.key, text)
            junyong_spans = _junyong_ref_spans(text, offset)
            for cit in _iter_internal_citations(text, offset):
                if (cit.start, cit.end) in junyong_spans:
                    continue
                is_dead, target_ref, reason = _check_target_exists(
                    cit, active_articles, repealed_keys, sub_index
                )
                if is_dead:
                    findings.append(
                        Finding(
                            code="DEAD_REFERENCE",
                            location=loc,
                            message=(
                                f"Internal citation '{cit.full_ref}' at {loc} "
                                f"refers to a {reason.replace('_', ' ')}."
                            ),
                            target_ref=target_ref,
                            detail={
                                "article_key": cit.article_key,
                                "sub_key": target_ref if cit.has_sub_unit else None,
                                "reason": reason,
                            },
                        )
                    )
    return findings


def check_unclosed_parens(statute: Statute) -> list[Finding]:
    """Check for unbalanced `( )`, `[ ]`, or `「 」` delimiters in statute text."""
    findings: list[Finding] = []
    for art in statute.articles:
        for loc, text in art.all_texts():
            reason = find_unbalanced_paren_reason(text)
            if reason is not None:
                findings.append(
                    Finding(
                        code="UNCLOSED_PAREN",
                        location=loc,
                        message=f"Unbalanced delimiter at {loc}: {reason}.",
                        target_ref=loc,
                        detail={"text": text, "reason": reason},
                    )
                )
    return findings


def check_duplicate_designations(statute: Statute) -> list[Finding]:
    """Check for duplicate article keys or duplicate paragraph/subparagraph numbers within a parent."""
    findings: list[Finding] = []
    seen_articles: set[str] = set()

    for idx, art in enumerate(statute.articles, start=1):
        if art.key in seen_articles:
            findings.append(
                Finding(
                    code="DUPLICATE_DESIGNATION",
                    location=f"{art.key} (entry #{idx})",
                    message=f"Duplicate article designation '{art.key}'.",
                    target_ref=art.key,
                    detail={"scope": "article", "key": art.key},
                )
            )
        else:
            seen_articles.add(art.key)

        seen_paras: set[str] = set()
        for p_idx, para in enumerate(art.paragraphs, start=1):
            p_key = f"{art.key}제{para.normalized_number}항"
            if para.normalized_number in seen_paras:
                findings.append(
                    Finding(
                        code="DUPLICATE_DESIGNATION",
                        location=f"{p_key} (paragraph #{p_idx})",
                        message=f"Duplicate paragraph designation '{p_key}'.",
                        target_ref=p_key,
                        detail={"scope": "child", "key": p_key},
                    )
                )
            else:
                seen_paras.add(para.normalized_number)

            seen_subs: set[str] = set()
            for s_idx, sub in enumerate(para.subparagraphs, start=1):
                s_key = f"{p_key}제{sub.normalized_number}호"
                if sub.normalized_number in seen_subs:
                    findings.append(
                        Finding(
                            code="DUPLICATE_DESIGNATION",
                            location=f"{s_key} (subparagraph #{s_idx})",
                            message=f"Duplicate subparagraph designation '{s_key}'.",
                            target_ref=s_key,
                            detail={"scope": "child", "key": s_key},
                        )
                    )
                else:
                    seen_subs.add(sub.normalized_number)

    return findings


def check_expired_sunset_refs(
    statute: Statute, reference_date: datetime.date | None = None
) -> list[Finding]:
    """Check for active provisions citing another provision whose sunset deadline precedes reference_date."""
    ref_date = reference_date or datetime.date.today()
    sunset_dates = extract_sunset_dates(statute)
    if not sunset_dates:
        return []

    findings: list[Finding] = []
    seen_pairs: set[tuple[str, str]] = set()

    for art in statute.articles:
        if art.is_repealed:
            continue
        for loc, text in art.all_texts():
            offset = _scan_offset_for_article_text(loc, art.key, text)
            for cit in _iter_internal_citations(text, offset):
                if cit.article_key == art.key:
                    continue
                deadline = sunset_dates.get(cit.article_key)
                if deadline is not None and deadline < ref_date:
                    pair = (loc, cit.article_key)
                    if pair in seen_pairs:
                        continue
                    seen_pairs.add(pair)
                    findings.append(
                        Finding(
                            code="EXPIRED_SUNSET_REF",
                            location=loc,
                            message=(
                                f"Provision at {loc} cites '{cit.full_ref}' whose sunset deadline "
                                f"{deadline.isoformat()} expired before {ref_date.isoformat()}."
                            ),
                            target_ref=cit.article_key,
                            detail={
                                "cited_ref": cit.full_ref,
                                "sunset_date": deadline.isoformat(),
                                "sunset_yyyymmdd": int(deadline.strftime("%Y%m%d")),
                                "ref_date": ref_date.isoformat(),
                                "ref_date_yyyymmdd": int(ref_date.strftime("%Y%m%d")),
                            },
                        )
                    )
    return findings


def check_broken_junyong(statute: Statute) -> list[Finding]:
    """Check for mutatis mutandis ('준용') citations pointing to missing or repealed provisions."""
    active_articles, repealed_keys, sub_index = _build_article_index(statute)
    findings: list[Finding] = []

    for art in statute.articles:
        if art.is_repealed:
            continue
        for loc, text in art.all_texts():
            offset = _scan_offset_for_article_text(loc, art.key, text)
            junyong_spans = _junyong_ref_spans(text, offset)
            for m in _RE_JUNYONG_REF.finditer(text, offset):
                if (m.start(1), m.end(1)) not in junyong_spans:
                    continue
                # Group 1 is the citation inside the junyong match; re-parse groups 2..6 via submatch
                cit_match = _RE_INTERNAL_REF.match(m.group(1))
                if cit_match is None:
                    continue
                art_key, para_no, sub_no, full_ref = _format_citation_parts(cit_match)
                cit = _Citation(
                    article_key=art_key,
                    para_no=para_no,
                    sub_no=sub_no,
                    full_ref=full_ref,
                    start=m.start(1),
                    end=m.end(1),
                )
                is_dead, target_ref, reason = _check_target_exists(
                    cit, active_articles, repealed_keys, sub_index
                )
                if is_dead:
                    subs = extract_junyong_substitutions(text)
                    findings.append(
                        Finding(
                            code="BROKEN_JUNYONG",
                            location=loc,
                            message=(
                                f"Mutatis mutandis ('준용') reference '{cit.full_ref}' at {loc} "
                                f"points to a {reason.replace('_', ' ')}."
                            ),
                            target_ref=target_ref,
                            detail={
                                "article_key": cit.article_key,
                                "sub_key": target_ref if cit.has_sub_unit else None,
                                "reason": reason,
                                "substitutions": subs,
                            },
                        )
                    )
    return findings


def check_drafting_typos(statute: Statute) -> list[Finding]:
    """Check for minor statutory drafting typos (missing '법' after '같은', or dropped '제' in article lists)."""
    findings: list[Finding] = []

    for art in statute.articles:
        if art.is_repealed:
            continue
        for loc, text in art.all_texts():
            offset = _scan_offset_for_article_text(loc, art.key, text)
            quoted_spans = [
                (m.start(), m.end()) for m in _RE_QUOTED_LAW_TITLE.finditer(text)
            ]

            for m in _RE_MISSING_LAW_WORD.finditer(text, offset):
                if _inside_any_span(m.start(), m.end(), quoted_spans):
                    continue
                cit_match = _RE_INTERNAL_REF.match(m.group(1))
                if cit_match is None:
                    continue
                _, _, _, full_ref = _format_citation_parts(cit_match)
                findings.append(
                    Finding(
                        code="DRAFTING_TYPO",
                        location=loc,
                        message=(
                            f"Drafting typo at {loc}: missing '법' in '{m.group(0)}' "
                            f"(intended '같은 법 {m.group(1)}')."
                        ),
                        target_ref=full_ref,
                        detail={
                            "pattern": "missing_law_word",
                            "matched": m.group(0),
                            "suggested": f"같은 법 {m.group(1)}",
                        },
                    )
                )

            in_enum = False
            prev_end = offset
            for m in _RE_ENUM_ARTICLE_ITEM.finditer(text, offset):
                if _inside_any_span(m.start(), m.end(), quoted_spans):
                    continue
                has_je = m.group(1) is not None
                if not has_je and m.start() > 0:
                    prev_ch = text[m.start() - 1]
                    if prev_ch.isdigit() or ("가" <= prev_ch <= "힣"):
                        continue
                gap = text[prev_end : m.start()]
                prev_end = m.end()
                if has_je:
                    in_enum = True
                    continue
                if (
                    in_enum
                    and _RE_ENUM_CONNECTOR.match(gap)
                    and any(conn in gap for conn in (",", "ㆍ", "및", "또는", "와", "과", "부터"))
                ):
                    raw_item = re.sub(r"\s+", "", m.group(2))
                    suggested = f"제{raw_item}"
                    findings.append(
                        Finding(
                            code="DRAFTING_TYPO",
                            location=loc,
                            message=(
                                f"Drafting typo at {loc}: missing '제' prefix on '{m.group(2)}' "
                                f"in enumerated article list (intended '{suggested}')."
                            ),
                            target_ref=suggested,
                            detail={
                                "pattern": "missing_article_prefix",
                                "matched": m.group(2),
                                "suggested": suggested,
                            },
                        )
                    )
                else:
                    in_enum = False

    return findings


def lint_statute(
    statute: Statute, reference_date: datetime.date | None = None
) -> list[Finding]:
    """Run all static lint checks on a parsed `Statute`."""
    ref_date = reference_date or datetime.date.today()
    findings: list[Finding] = []
    findings.extend(check_dead_references(statute))
    findings.extend(check_unclosed_parens(statute))
    findings.extend(check_duplicate_designations(statute))
    findings.extend(check_expired_sunset_refs(statute, reference_date=ref_date))
    findings.extend(check_broken_junyong(statute))
    findings.extend(check_drafting_typos(statute))
    return findings
