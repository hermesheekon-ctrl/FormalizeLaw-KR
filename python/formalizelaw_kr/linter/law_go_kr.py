"""Official `www.law.go.kr` direct statute fetcher, HTML parser, and live audit runner."""

from __future__ import annotations

import argparse
import datetime
import html as html_lib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Sequence

from formalizelaw_kr.linter.checks import Finding, lint_statute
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

KOREAN_TAX_STATUTES: tuple[str, ...] = (
    "관세법",
    "국세징수법",
    "법인세법",
    "소득세법",
    "주세법",
    "지방세법",
    "상속세 및 증여세법",
    "인지세법",
    "조세범 처벌법",
    "조세범 처벌절차법",
    "국세와 지방세의 조정 등에 관한 법률",
    "세무사법",
    "증권에 의한 세입납부에 관한 법률",
    "지방교부세법",
    "자산재평가법",
    "조세특례제한법",
    "대한민국과 아메리카합중국 간의 상호방위조약 제4조에 의한 시설과 구역 및 대한민국에서의 합중국군대의 지위에 관한 협정의 실시에 따른 관세법 등의 임시특례에 관한 법률",
    "임시수입부가세법",
    "국세기본법",
    "수출용 원재료에 대한 관세 등 환급에 관한 특례법",
    "개별소비세법",
    "부가가치세법",
    "증권거래세법",
    "교육세법",
    "교통ㆍ에너지ㆍ환경세법",
    "농어촌특별세법",
    "관세사법",
    "국제조세조정에 관한 법률",
    "과세자료의 제출 및 관리에 관한 법률",
    "자유무역협정의 이행을 위한 관세법의 특례에 관한 법률",
    "종합부동산세법",
    "지방세기본법",
    "지방세특례제한법",
    "지방세징수법",
    "주타이베이 대한민국 대표부와 주한국 타이베이 대표부 간의 소득에 관한 조세의 이중과세 방지와 탈세 예방을 위한 약정의 이행에 관한 법률",
)

CORE_TAX_FAMILIES: tuple[str, ...] = (
    "소득세법",
    "법인세법",
    "부가가치세법",
    "조세특례제한법",
    "국세기본법",
    "상속세 및 증여세법",
    "지방세법",
    "지방세기본법",
    "지방세특례제한법",
)

CORE_TAX_3TIER_STATUTES: tuple[str, ...] = tuple(
    name
    for law in CORE_TAX_FAMILIES
    for name in (law, f"{law} 시행령", f"{law} 시행규칙")
)

EXTERNAL_MINISTRY_STATUTES: tuple[str, ...] = (
    "민법",
    "상법",
    "자본시장과 금융투자업에 관한 법률",
    "근로기준법",
    "건축법",
    "주택법",
    "국토의 계획 및 이용에 관한 법률",
    "도시 및 주거환경정비법",
    "은행법",
    "여신전문금융업법",
    "중소기업기본법",
    "국민건강보험법",
    "국민연금법",
    "행정기본법",
)

_DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (compatible; FormalizeLawKR/1.0; +https://github.com/heekonkim/legalize)"
)

_RE_LSI_SEQ = re.compile(
    r"""<input[^>]*\bid=["'](?:frm_)?lsiSeq["'][^>]*\bvalue=["'](\d+)["']""",
    re.IGNORECASE,
)
_RE_EF_YD = re.compile(
    r"""<input[^>]*\bid=["'](?:frm_)?efYd["'][^>]*\bvalue=["'](\d{8})["']""",
    re.IGNORECASE,
)
_RE_LS_NM = re.compile(
    r"""<input[^>]*\bid=["']lsNm["'][^>]*\bvalue=["']([^"']+)["']""",
    re.IGNORECASE,
)
_RE_H2_TITLE = re.compile(r"<h2[^>]*>(.*?)</h2>", re.DOTALL | re.IGNORECASE)
_RE_CT_SUB = re.compile(
    r"""<div[^>]*\bclass=["'][^"']*\bct_sub\b[^"']*["'][^>]*>(.*?)</div>""",
    re.DOTALL | re.IGNORECASE,
)
_RE_EFF_BRACKET = re.compile(r"\[시행\s*(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.")
_RE_LAW_TYPE_BRACKET = re.compile(
    r"\[(법률|대통령령|총리령|[가-힣]*부령|조례|규칙|훈령|예규|고시|헌법)\s*제"
)

_RE_ARTICLE_HEADER = re.compile(
    r"^(제\s*(\d+)\s*조(?:\s*의\s*(\d+))?)"
    r"(?:\s*\(([^)]*)\))?"
    r"(?:\s*(.*))?$",
    re.DOTALL,
)
_RE_SUB_LINE = re.compile(r"^\s*(\d+(?:\s*의\s*\d+)?)\.(?!\d)")
_RE_IMG_TABLE_SUB_LINE = re.compile(r"^\s*(\d+(?:\s*의\s*\d+)?)(?:\.(?!\d)|\s+(?=\S))")
_RE_ITEM_LINE = re.compile(r"^\s*([가-힣])\.(?!\d)")
_RE_CITATION_GAP = re.compile(
    r"(제\d+(?:조(?:\s*의\s*\d+)?|항|호(?:\s*의\s*\d+)?))\s+(?=제\d+(?:항|호)|[가-힣]목)"
)
_RE_BRANCH_SPACE = re.compile(r"(제\d+(?:조|호))\s*의\s*(\d+)")
_RE_AR_DIV = re.compile(r"""<div[^>]*\bid=["']arDivArea["'][^>]*>""", re.IGNORECASE)
_RE_ADDENDUM_HEADER = re.compile(
    r"부칙\s*<\s*([^,>]+?)\s*,\s*(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.\s*>"
)
_RE_PROM_NO = re.compile(r"(제\s*\d+\s*호)")
_RE_LATEX_WRAPPER = re.compile(r"@@/?LATEX@@")
_RE_IMG_PLACEHOLDER_ALT = re.compile(r"^img\d+$", re.IGNORECASE)


@dataclass(frozen=True)
class LawGoKrMetadata:
    """Resolved metadata for a statute on `www.law.go.kr`."""

    name: str
    lsi_seq: str
    ef_yd: str
    landing_url: str
    info_url: str


@dataclass(frozen=True)
class LiveAuditResult:
    """Live audit result for one statute downloaded from `www.law.go.kr`."""

    metadata: LawGoKrMetadata
    statute: Statute
    html_path: Path
    findings: tuple[Finding, ...]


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


@dataclass
class _MutableArticle:
    key: str
    number: str
    branch_number: str | None
    title: str
    content_lines: list[str]
    paragraphs: list[_MutablePara]


def build_landing_url(law_name: str) -> str:
    """Return the official `law.go.kr` URL for a statute name."""
    encoded = urllib.parse.quote(law_name.strip())
    return f"https://www.law.go.kr/%EB%B2%95%EB%A0%B9/{encoded}"


def build_info_r_url(lsi_seq: str, ef_yd: str) -> str:
    """Return the `lsInfoR.do` full-text HTML endpoint URL."""
    query = urllib.parse.urlencode(
        {
            "lsiSeq": lsi_seq.strip(),
            "efYd": ef_yd.strip(),
            "chrClsCd": "010202",
            "urlMode": "lsInfoR",
            "viewCls": "lsInfoR",
        }
    )
    return f"https://www.law.go.kr/LSW/lsInfoR.do?{query}"


def _http_get_text(
    url: str,
    timeout: float = 30.0,
    retries: int = 3,
    retry_backoff: float = 1.0,
    user_agent: str = _DEFAULT_USER_AGENT,
) -> str:
    """Perform a polite HTTP GET with retry on transient errors."""
    last_err: Exception | None = None
    for attempt in range(retries):
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.5",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw: bytes = resp.read()
            return raw.decode("utf-8", errors="replace")
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = exc
            if attempt + 1 < retries:
                time.sleep(retry_backoff * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url} after {retries} attempts: {last_err}") from last_err


def extract_metadata_from_landing_html(law_name: str, html_text: str) -> LawGoKrMetadata:
    """Extract `lsiSeq`, `efYd`, and canonical statute name from landing HTML."""
    seq_m = _RE_LSI_SEQ.search(html_text)
    ef_m = _RE_EF_YD.search(html_text)
    if seq_m is None or ef_m is None:
        raise ValueError(f"Could not extract lsiSeq/efYd from law.go.kr landing page for {law_name!r}")
    nm_m = _RE_LS_NM.search(html_text)
    resolved_name = nm_m.group(1).strip() if nm_m else law_name.strip()
    lsi_seq = seq_m.group(1)
    ef_yd = ef_m.group(1)
    return LawGoKrMetadata(
        name=resolved_name,
        lsi_seq=lsi_seq,
        ef_yd=ef_yd,
        landing_url=build_landing_url(law_name),
        info_url=build_info_r_url(lsi_seq, ef_yd),
    )


def fetch_law_metadata(
    law_name: str, timeout: float = 20.0, retries: int = 3
) -> LawGoKrMetadata:
    """Fetch `lsiSeq` and `efYd` metadata from `https://www.law.go.kr/법령/<name>`."""
    landing_url = build_landing_url(law_name)
    html_text = _http_get_text(landing_url, timeout=timeout, retries=retries)
    return extract_metadata_from_landing_html(law_name, html_text)


def fetch_law_html(
    lsi_seq: str, ef_yd: str, timeout: float = 30.0, retries: int = 3
) -> str:
    """Fetch full statute HTML from `https://www.law.go.kr/LSW/lsInfoR.do`."""
    url = build_info_r_url(lsi_seq, ef_yd)
    return _http_get_text(url, timeout=timeout, retries=retries)


def _load_cache_index(cache_dir: Path) -> dict[str, dict[str, str]]:
    index_path = cache_dir / "index.json"
    if not index_path.is_file():
        return {}
    try:
        data = json.loads(index_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def _save_cache_index(cache_dir: Path, index: dict[str, dict[str, str]]) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    index_path = cache_dir / "index.json"
    index_path.write_text(
        json.dumps(index, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _load_missing_cache(cache_dir: Path) -> set[str]:
    missing_path = cache_dir / "missing.json"
    if not missing_path.is_file():
        return set()
    try:
        data = json.loads(missing_path.read_text(encoding="utf-8"))
        return set(data) if isinstance(data, list) else set()
    except (json.JSONDecodeError, OSError):
        return set()


def _save_missing_cache(cache_dir: Path, missing: set[str]) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    missing_path = cache_dir / "missing.json"
    missing_path.write_text(
        json.dumps(sorted(missing), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _lookup_cached_entry(
    law_name: str, cache_dir: Path, index: dict[str, dict[str, str]]
) -> tuple[LawGoKrMetadata, Path] | None:
    cached = index.get(law_name)
    if not cached:
        target_norm = re.sub(r"\s+", "", law_name)
        for key, entry in index.items():
            if (
                re.sub(r"\s+", "", key) == target_norm
                or re.sub(r"\s+", "", entry.get("name", "")) == target_norm
            ):
                cached = entry
                break
    if not cached:
        return None
    html_file = cache_dir / cached["html_file"]
    if not html_file.is_file():
        return None
    meta = LawGoKrMetadata(
        name=cached.get("name", law_name),
        lsi_seq=cached["lsi_seq"],
        ef_yd=cached["ef_yd"],
        landing_url=cached.get("landing_url", build_landing_url(law_name)),
        info_url=cached.get(
            "info_url", build_info_r_url(cached["lsi_seq"], cached["ef_yd"])
        ),
    )
    return meta, html_file


def _fetch_and_cache_statute(
    meta: LawGoKrMetadata,
    law_name: str,
    cache_dir: Path,
    index: dict[str, dict[str, str]],
    delay: float,
    timeout: float,
) -> tuple[LawGoKrMetadata, Path]:
    if delay > 0:
        time.sleep(delay)
    html_text = fetch_law_html(meta.lsi_seq, meta.ef_yd, timeout=timeout)
    if delay > 0:
        time.sleep(delay)

    filename = f"{meta.lsi_seq}_{meta.ef_yd}.html"
    html_path = cache_dir / filename
    html_path.write_text(html_text, encoding="utf-8")

    index[law_name] = {
        "name": meta.name,
        "lsi_seq": meta.lsi_seq,
        "ef_yd": meta.ef_yd,
        "html_file": filename,
        "landing_url": meta.landing_url,
        "info_url": meta.info_url,
        "fetched_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    _save_cache_index(cache_dir, index)
    return meta, html_path


def download_statute_html(
    law_name: str,
    cache_dir: Path,
    refresh: bool = False,
    delay: float = 0.25,
    timeout: float = 30.0,
) -> tuple[LawGoKrMetadata, Path]:
    """Return `(metadata, html_path)` from cache or download directly from `law.go.kr`."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    index = _load_cache_index(cache_dir)
    if not refresh:
        hit = _lookup_cached_entry(law_name, cache_dir, index)
        if hit is not None:
            return hit

    meta = fetch_law_metadata(law_name, timeout=timeout)
    return _fetch_and_cache_statute(meta, law_name, cache_dir, index, delay, timeout)


def download_statute_html_optional(
    law_name: str,
    cache_dir: Path,
    refresh: bool = False,
    delay: float = 0.25,
    timeout: float = 30.0,
) -> tuple[LawGoKrMetadata, Path] | None:
    """Download a statute if it exists on `law.go.kr`, returning `None` if absent."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    index = _load_cache_index(cache_dir)
    missing = _load_missing_cache(cache_dir)
    if not refresh:
        hit = _lookup_cached_entry(law_name, cache_dir, index)
        if hit is not None:
            return hit
        if law_name in missing:
            return None

    try:
        meta = fetch_law_metadata(law_name, timeout=timeout)
    except ValueError:
        missing.add(law_name)
        _save_missing_cache(cache_dir, missing)
        return None

    if re.sub(r"\s+", "", meta.name) != re.sub(r"\s+", "", law_name):
        missing.add(law_name)
        _save_missing_cache(cache_dir, missing)
        return None

    if law_name in missing:
        missing.discard(law_name)
        _save_missing_cache(cache_dir, missing)
    return _fetch_and_cache_statute(meta, law_name, cache_dir, index, delay, timeout)


def resolve_full_3tier_statutes(
    tax_laws: Sequence[str] = KOREAN_TAX_STATUTES,
    external_laws: Sequence[str] = EXTERNAL_MINISTRY_STATUTES,
    cache_dir: Path = Path(".cache/law-go-kr"),
    refresh: bool = False,
    delay: float = 0.25,
    include_external: bool = True,
) -> list[tuple[LawGoKrMetadata, Path]]:
    """Fetch/load all tax laws, their existing decrees/rules, and optional external ministry statutes."""
    resolved: list[tuple[LawGoKrMetadata, Path]] = []
    seen_names: set[str] = set()
    for law in tax_laws:
        meta, path = download_statute_html(
            law, cache_dir=cache_dir, refresh=refresh, delay=delay
        )
        if meta.name not in seen_names:
            seen_names.add(meta.name)
            resolved.append((meta, path))
        for tier in ("시행령", "시행규칙"):
            cand = f"{law} {tier}"
            opt = download_statute_html_optional(
                cand, cache_dir=cache_dir, refresh=refresh, delay=delay
            )
            if opt is not None and opt[0].name not in seen_names:
                seen_names.add(opt[0].name)
                resolved.append(opt)
    if include_external:
        for ext in external_laws:
            meta, path = download_statute_html(
                ext, cache_dir=cache_dir, refresh=refresh, delay=delay
            )
            if meta.name not in seen_names:
                seen_names.add(meta.name)
                resolved.append((meta, path))
    return resolved


def _clean_inline_text(raw: str) -> str:
    """Normalize whitespace and repair `<a>` tag citation spacing artifacts."""
    text = raw.replace("\xa0", " ").replace("\u3000", " ")
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    # Strip spaces around newlines
    lines = [ln.strip() for ln in text.splitlines()]
    text = "\n".join(ln for ln in lines if ln)
    # Repair `<a>` tag spacing artifacts: `제103조 제2항 제3호` -> `제103조제2항제3호`,
    # `제38조의 3` -> `제38조의3`
    prev = None
    while prev != text:
        prev = text
        text = _RE_CITATION_GAP.sub(r"\1", text)
    text = _RE_BRANCH_SPACE.sub(r"\1의\2", text)
    return text.strip()


def _split_img_alt_lines(alt_text: str) -> list[str]:
    """Extract clean lines from `<img src='/LSW/flDownload.do...' alt='...'>`."""
    alt = alt_text.strip()
    if not alt or _RE_IMG_PLACEHOLDER_ALT.match(alt):
        return []
    alt = _RE_LATEX_WRAPPER.sub("", alt)
    out: list[str] = []
    for raw_line in alt.splitlines():
        cleaned = _clean_inline_text(raw_line)
        if cleaned:
            out.append(cleaned)
    return out


class _BlockEvent:
    """Normalized structural block extracted from `law.go.kr` body HTML."""

    __slots__ = ("kind", "p_class", "lines", "img_lines", "table_rows")

    def __init__(
        self,
        kind: str,
        p_class: str = "",
        lines: list[str] | None = None,
        img_lines: list[str] | None = None,
        table_rows: list[str] | None = None,
    ) -> None:
        self.kind = kind  # "p" or "table"
        self.p_class = p_class
        self.lines = lines or []
        self.img_lines = img_lines or []
        self.table_rows = table_rows or []


class _LawBodyHTMLParser(HTMLParser):
    """Stream `law.go.kr` `lsInfoR.do` body HTML into `<p>` and `<table>` events."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.events: list[_BlockEvent] = []
        self._in_lawcon: int = 0
        self._in_pgroup_babl: int = 0
        self._in_p: bool = False
        self._p_class: str = ""
        self._p_chunks: list[str] = []
        self._p_img_lines: list[str] = []
        self._skip_sfon_depth: int = 0
        self._skip_hidden_depth: int = 0
        self._in_table_depth: int = 0
        self._table_rows: list[str] = []
        self._cur_row_cells: list[str] = []
        self._in_cell: bool = False
        self._cell_chunks: list[str] = []
        self._div_stack: list[str] = []

    def _active_container(self) -> bool:
        return self._in_lawcon > 0 or self._in_pgroup_babl > 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        t = tag.lower()

        if t == "div":
            cls = attr_map.get("class", "")
            cls_tokens = set(cls.split())
            self._div_stack.append(cls)
            if "lawcon" in cls_tokens:
                self._in_lawcon += 1
            elif "pgroup" in cls_tokens and "babl" in cls_tokens:
                self._in_pgroup_babl += 1
            return

        if not self._active_container():
            return

        if t in ("script", "style"):
            self._skip_hidden_depth += 1
            return

        if t == "table":
            self._in_table_depth += 1
            if self._in_table_depth == 1:
                self._table_rows = []
            return

        if self._in_table_depth > 0:
            if t == "tr":
                self._cur_row_cells = []
            elif t in ("td", "th"):
                self._in_cell = True
                self._cell_chunks = []
            elif t == "br" and self._in_cell:
                self._cell_chunks.append(" ")
            return

        if t == "p":
            self._in_p = True
            self._p_class = attr_map.get("class", "")
            self._p_chunks = []
            self._p_img_lines = []
            return

        if self._in_p:
            if t == "span" and "sfon" in attr_map.get("class", "").split():
                self._skip_sfon_depth += 1
                return
            if self._skip_sfon_depth > 0:
                self._skip_sfon_depth += 1
                return
            if t == "br":
                self._p_chunks.append("\n")
            elif t == "img":
                src = attr_map.get("src", "")
                alt = attr_map.get("alt", "")
                if "flDownload" in src and alt:
                    self._p_img_lines.extend(_split_img_alt_lines(alt))

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()

        if t == "div":
            if self._div_stack:
                cls = self._div_stack.pop()
                cls_tokens = set(cls.split())
                if "lawcon" in cls_tokens and self._in_lawcon > 0:
                    self._in_lawcon -= 1
                elif "pgroup" in cls_tokens and "babl" in cls_tokens and self._in_pgroup_babl > 0:
                    self._in_pgroup_babl -= 1
            return

        if not self._active_container():
            return

        if t in ("script", "style") and self._skip_hidden_depth > 0:
            self._skip_hidden_depth -= 1
            return

        if self._in_table_depth > 0:
            if t in ("td", "th") and self._in_cell:
                cell_text = _clean_inline_text("".join(self._cell_chunks))
                if cell_text:
                    self._cur_row_cells.append(cell_text)
                self._in_cell = False
                self._cell_chunks = []
            elif t == "tr":
                if self._cur_row_cells:
                    self._table_rows.append(" | ".join(self._cur_row_cells))
                self._cur_row_cells = []
            elif t == "table":
                self._in_table_depth -= 1
                if self._in_table_depth == 0 and self._table_rows:
                    self.events.append(
                        _BlockEvent(kind="table", table_rows=list(self._table_rows))
                    )
                    self._table_rows = []
            return

        if self._in_p:
            if self._skip_sfon_depth > 0:
                self._skip_sfon_depth -= 1
                return
            if t == "p":
                raw_text = "".join(self._p_chunks)
                lines = [
                    _clean_inline_text(ln)
                    for ln in raw_text.splitlines()
                    if _clean_inline_text(ln)
                ]
                if lines or self._p_img_lines:
                    self.events.append(
                        _BlockEvent(
                            kind="p",
                            p_class=self._p_class,
                            lines=lines,
                            img_lines=list(self._p_img_lines),
                        )
                    )
                self._in_p = False
                self._p_class = ""
                self._p_chunks = []
                self._p_img_lines = []

    def handle_data(self, data: str) -> None:
        if not self._active_container() or self._skip_hidden_depth > 0:
            return
        if self._in_table_depth > 0:
            if self._in_cell:
                self._cell_chunks.append(data)
            return
        if self._in_p and self._skip_sfon_depth == 0:
            self._p_chunks.append(data)


def _extract_statute_metadata(
    html_text: str,
    law_name: str = "",
    effective_date: str = "",
    law_type: str = "",
) -> tuple[str, str, str]:
    """Extract `(name, effective_date, law_type)` from `lsInfoR.do` HTML."""
    resolved_name = law_name.strip()
    if not resolved_name:
        nm_m = _RE_LS_NM.search(html_text)
        if nm_m:
            resolved_name = nm_m.group(1).strip()
        else:
            h2_m = _RE_H2_TITLE.search(html_text)
            if h2_m:
                resolved_name = re.sub(r"<[^>]+>", "", h2_m.group(1)).strip()

    resolved_eff = effective_date.strip()
    if not resolved_eff:
        ef_m = _RE_EF_YD.search(html_text)
        if ef_m:
            resolved_eff = ef_m.group(1)

    resolved_type = law_type.strip()
    ct_m = _RE_CT_SUB.search(html_text)
    if ct_m:
        ct_text = re.sub(r"<[^>]+>", " ", ct_m.group(1))
        if not resolved_eff:
            eff_m = _RE_EFF_BRACKET.search(ct_text)
            if eff_m:
                resolved_eff = (
                    f"{int(eff_m.group(1)):04d}"
                    f"{int(eff_m.group(2)):02d}"
                    f"{int(eff_m.group(3)):02d}"
                )
        if not resolved_type:
            lt_m = _RE_LAW_TYPE_BRACKET.search(ct_text)
            if lt_m:
                resolved_type = lt_m.group(1)

    return resolved_name, resolved_eff, resolved_type or "법률"


def _parse_addenda_html(addenda_html: str) -> tuple[Addendum, ...]:
    """Parse `<div id='arDivArea'>` addenda section into `Addendum` dataclasses."""
    if not addenda_html.strip():
        return ()

    # Split by `<div class="pgroup">` blocks in arDivArea
    blocks = re.split(r"""<div[^>]*\bclass=["']pgroup["'][^>]*>""", addenda_html)
    addenda: list[Addendum] = []
    for block in blocks[1:]:
        plain = re.sub(r"<br\s*/?>", "\n", block, flags=re.IGNORECASE)
        plain = re.sub(r"</p>", "\n", plain, flags=re.IGNORECASE)
        plain = re.sub(r"<[^>]+>", " ", plain)
        plain = html_lib.unescape(plain)
        lines = [_clean_inline_text(ln) for ln in plain.splitlines() if _clean_inline_text(ln)]
        content = "\n".join(lines).strip()
        if not content:
            continue
        hdr_m = _RE_ADDENDUM_HEADER.search(content)
        prom_date = ""
        prom_no = ""
        if hdr_m:
            prom_date = (
                f"{int(hdr_m.group(2)):04d}"
                f"{int(hdr_m.group(3)):02d}"
                f"{int(hdr_m.group(4)):02d}"
            )
            no_m = _RE_PROM_NO.search(hdr_m.group(1))
            prom_no = re.sub(r"\s+", "", no_m.group(1)) if no_m else hdr_m.group(1).strip()
        addenda.append(
            Addendum(
                promulgation_date=prom_date,
                promulgation_number=prom_no,
                content=content,
            )
        )
    return tuple(addenda)


def _freeze_article(art: _MutableArticle) -> Article:
    frozen_paras: list[Paragraph] = []
    for p in art.paragraphs:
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

    article_content = "\n".join(art.content_lines).strip()
    repealed = is_repealed_article(article_content, art.title) and not frozen_paras
    return Article(
        key=art.key,
        number=art.number,
        branch_number=art.branch_number,
        title=art.title,
        content=article_content,
        paragraphs=tuple(frozen_paras),
        is_repealed=repealed,
    )


def _append_continuation_line(
    line: str,
    cur_art: _MutableArticle,
    cur_para: _MutablePara | None,
    cur_sub: _MutableSub | None,
    cur_item: _MutableItem | None,
) -> None:
    """Attach a plain continuation line (e.g., table row or nested figure) to the active unit."""
    if not line:
        return
    if cur_item is not None:
        cur_item.content = f"{cur_item.content}\n{line}"
    elif cur_sub is not None:
        cur_sub.content = f"{cur_sub.content}\n{line}"
    elif cur_para is not None:
        cur_para.content = f"{cur_para.content}\n{line}" if cur_para.content else line
    else:
        cur_art.content_lines.append(line)


def _append_unit_line(
    line: str,
    cur_art: _MutableArticle,
    cur_para: _MutablePara | None,
    cur_sub: _MutableSub | None,
    cur_item: _MutableItem | None,
    *,
    allow_unpunctuated_sub: bool = False,
) -> tuple[_MutablePara | None, _MutableSub | None, _MutableItem | None]:
    """Attach a single parsed text line to the active article/paragraph/subparagraph/item."""
    if not line:
        return cur_para, cur_sub, cur_item

    first_ch = line[0]
    if first_ch in _CIRCLED_MAP:
        cur_para = _MutablePara(
            number=first_ch,
            normalized_number=normalize_paragraph_number(first_ch),
            content=line,
            subparagraphs=[],
        )
        cur_art.paragraphs.append(cur_para)
        return cur_para, None, None

    sub_pat = _RE_IMG_TABLE_SUB_LINE if allow_unpunctuated_sub else _RE_SUB_LINE
    sub_m = sub_pat.match(line)
    if sub_m is not None:
        if cur_para is None:
            cur_para = _MutablePara(
                number="",
                normalized_number="",
                content="",
                subparagraphs=[],
            )
            cur_art.paragraphs.append(cur_para)
        raw_sub = f"{re.sub(r'\\s+', '', sub_m.group(1))}."
        cur_sub = _MutableSub(
            number=raw_sub,
            normalized_number=normalize_subparagraph_number(raw_sub),
            content=line,
            items=[],
        )
        cur_para.subparagraphs.append(cur_sub)
        return cur_para, cur_sub, None

    item_m = _RE_ITEM_LINE.match(line)
    if item_m is not None and cur_sub is not None:
        raw_item = f"{item_m.group(1)}."
        cur_item = _MutableItem(
            number=raw_item,
            normalized_number=normalize_item_number(raw_item),
            content=line,
        )
        cur_sub.items.append(cur_item)
        return cur_para, cur_sub, cur_item

    if cur_item is not None:
        cur_item.content = f"{cur_item.content}\n{line}"
    elif cur_sub is not None:
        cur_sub.content = f"{cur_sub.content}\n{line}"
    elif cur_para is not None:
        cur_para.content = f"{cur_para.content}\n{line}" if cur_para.content else line
    else:
        cur_art.content_lines.append(line)
    return cur_para, cur_sub, cur_item


def parse_law_go_kr_html(
    html_text: str,
    law_name: str = "",
    effective_date: str = "",
    law_type: str = "",
) -> Statute:
    """Parse `www.law.go.kr/LSW/lsInfoR.do` HTML into a `Statute` dataclass."""
    name, eff_date, resolved_type = _extract_statute_metadata(
        html_text, law_name=law_name, effective_date=effective_date, law_type=law_type
    )

    ar_match = _RE_AR_DIV.search(html_text)
    if ar_match is not None:
        body_html = html_text[: ar_match.start()]
        addenda_html = html_text[ar_match.start() :]
    else:
        body_html = html_text
        addenda_html = ""

    parser = _LawBodyHTMLParser()
    parser.feed(body_html)
    parser.close()

    articles_by_key: dict[str, _MutableArticle] = {}
    ordered_keys: list[str] = []
    cur_art: _MutableArticle | None = None
    cur_para: _MutablePara | None = None
    cur_sub: _MutableSub | None = None
    cur_item: _MutableItem | None = None

    for ev in parser.events:
        if ev.kind == "table":
            if cur_art is not None:
                for row in ev.table_rows:
                    _append_continuation_line(row, cur_art, cur_para, cur_sub, cur_item)
            continue

        p_cls_tokens = set(ev.p_class.split())
        if "gtit" in p_cls_tokens:
            continue

        is_art_start = "pty1_p4" in p_cls_tokens or "pty1_ye1" in p_cls_tokens
        lines = ev.lines

        if is_art_start and lines:
            first_line = lines[0]
            hdr_m = _RE_ARTICLE_HEADER.match(first_line)
            if hdr_m:
                base_no = str(int(hdr_m.group(2)))
                branch_no = str(int(hdr_m.group(3))) if hdr_m.group(3) else None
                key = normalize_article_key(base_no, branch_no)
                title = (hdr_m.group(4) or "").strip()
                rest = (hdr_m.group(5) or "").strip()

                if not title and rest.startswith("삭제"):
                    title = "삭제"

                # If a deferred `pty1_ye1` box appears after an already-seen article key,
                # preserve the latest enacted definition cleanly without duplicating keys.
                new_art = _MutableArticle(
                    key=key,
                    number=base_no,
                    branch_number=branch_no,
                    title=title,
                    content_lines=[],
                    paragraphs=[],
                )
                header_only = (
                    f"{key}({title})" if title and title != "삭제" else key
                )
                if rest:
                    if rest[0] in _CIRCLED_MAP:
                        new_art.content_lines.append(header_only)
                        cur_art = new_art
                        cur_para = None
                        cur_sub = None
                        cur_item = None
                        cur_para, cur_sub, cur_item = _append_unit_line(
                            rest, cur_art, cur_para, cur_sub, cur_item
                        )
                    else:
                        new_art.content_lines.append(first_line)
                        cur_art = new_art
                        cur_para = None
                        cur_sub = None
                        cur_item = None
                else:
                    new_art.content_lines.append(first_line)
                    cur_art = new_art
                    cur_para = None
                    cur_sub = None
                    cur_item = None

                if "pty1_ye1" in p_cls_tokens and key in articles_by_key:
                    articles_by_key[key] = cur_art
                else:
                    if key not in articles_by_key:
                        ordered_keys.append(key)
                    else:
                        # Genuine duplicate in main body: preserve separately via suffix list?
                        # Actually keep list of articles so duplicate check still fires on main body!
                        ordered_keys.append(f"{key}#{len(ordered_keys)}")
                    articles_by_key[ordered_keys[-1]] = cur_art

                for extra in lines[1:]:
                    cur_para, cur_sub, cur_item = _append_unit_line(
                        extra, cur_art, cur_para, cur_sub, cur_item
                    )
                for img_ln in ev.img_lines:
                    cur_para, cur_sub, cur_item = _append_unit_line(
                        img_ln,
                        cur_art,
                        cur_para,
                        cur_sub,
                        cur_item,
                        allow_unpunctuated_sub=True,
                    )
                continue

        if cur_art is None:
            continue

        # Skip pure legislative history / `[본조신설 ...]` blocks in `pty1_de2`
        if "pty1_de2" in p_cls_tokens and not lines and not ev.img_lines:
            continue

        for ln in lines:
            cur_para, cur_sub, cur_item = _append_unit_line(
                ln, cur_art, cur_para, cur_sub, cur_item
            )
        nested_img = (
            cur_sub is not None
            and any(tok.startswith(("pty1_de3", "pty1_de4")) for tok in p_cls_tokens)
        )
        for img_ln in ev.img_lines:
            if nested_img:
                _append_continuation_line(
                    img_ln, cur_art, cur_para, cur_sub, cur_item
                )
            else:
                cur_para, cur_sub, cur_item = _append_unit_line(
                    img_ln,
                    cur_art,
                    cur_para,
                    cur_sub,
                    cur_item,
                    allow_unpunctuated_sub=True,
                )

    frozen_articles = tuple(_freeze_article(articles_by_key[k]) for k in ordered_keys)
    addenda = _parse_addenda_html(addenda_html)
    return Statute(
        name=name,
        effective_date=eff_date,
        law_type=resolved_type,
        articles=frozen_articles,
        addenda=addenda,
    )


def parse_law_go_kr_file(
    path: str | Path,
    law_name: str = "",
    effective_date: str = "",
    law_type: str = "",
) -> Statute:
    """Read and parse a cached `law.go.kr` HTML file into a `Statute`."""
    html_text = Path(path).read_text(encoding="utf-8")
    return parse_law_go_kr_html(
        html_text,
        law_name=law_name,
        effective_date=effective_date,
        law_type=law_type,
    )


def audit_law_go_kr(
    law_names: Sequence[str] = KOREAN_TAX_STATUTES,
    cache_dir: Path = Path(".cache/law-go-kr"),
    reference_date: datetime.date | None = None,
    refresh: bool = False,
    delay: float = 0.25,
) -> list[LiveAuditResult]:
    """Download (or load cached) official `law.go.kr` HTML and run all lint checks."""
    ref_date = reference_date or datetime.date.today()
    results: list[LiveAuditResult] = []
    for name in law_names:
        meta, html_path = download_statute_html(
            name, cache_dir=cache_dir, refresh=refresh, delay=delay
        )
        statute = parse_law_go_kr_file(
            html_path, law_name=meta.name, effective_date=meta.ef_yd
        )
        findings = tuple(lint_statute(statute, reference_date=ref_date))
        results.append(
            LiveAuditResult(
                metadata=meta,
                statute=statute,
                html_path=html_path,
                findings=findings,
            )
        )
    return results


def _build_cli() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="formalizelaw_kr.linter.law_go_kr",
        description="Fetch and lint official statutes directly from www.law.go.kr.",
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--all-tax-laws",
        action="store_true",
        help="Audit all 35 major Korean tax/customs statutes.",
    )
    group.add_argument(
        "--core-3tier",
        action="store_true",
        help="Audit all 27 statutes (법률, 시행령, 시행규칙) for the 9 core Korean tax laws.",
    )
    group.add_argument(
        "--full-3tier",
        action="store_true",
        help="Audit all 35 tax laws' existing 3-tier statutes plus 14 external ministry statutes.",
    )
    group.add_argument(
        "--laws",
        nargs="+",
        metavar="LAW_NAME",
        help="Specific statute names to fetch and audit.",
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
        help="Directory for caching official law.go.kr HTML responses.",
    )
    parser.add_argument(
        "--ref-date",
        type=datetime.date.fromisoformat,
        default=datetime.date(2026, 11, 30),
        help="Reference date (YYYY-MM-DD) for sunset checks.",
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
        "--json",
        action="store_true",
        help="Output machine-readable JSON summary and findings.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_cli().parse_args(argv)
    if args.full_3tier:
        resolved = resolve_full_3tier_statutes(
            cache_dir=args.cache_dir,
            refresh=args.refresh,
            delay=args.delay,
            include_external=not args.no_external,
        )
        law_names = tuple(meta.name for meta, _ in resolved)
    elif args.all_tax_laws:
        law_names = KOREAN_TAX_STATUTES
    elif args.core_3tier:
        law_names = CORE_TAX_3TIER_STATUTES
    else:
        law_names = tuple(args.laws)
    results = audit_law_go_kr(
        law_names=law_names,
        cache_dir=args.cache_dir,
        reference_date=args.ref_date,
        refresh=args.refresh,
        delay=args.delay,
    )

    by_code: dict[str, int] = {}
    total_articles = 0
    total_repealed = 0
    for r in results:
        total_articles += len(r.statute.articles)
        total_repealed += sum(1 for a in r.statute.articles if a.is_repealed)
        for f in r.findings:
            by_code[f.code] = by_code.get(f.code, 0) + 1

    if args.json:
        payload = {
            "source": "https://www.law.go.kr",
            "reference_date": args.ref_date.isoformat(),
            "statutes_scanned": len(results),
            "articles_scanned": total_articles,
            "repealed_articles": total_repealed,
            "active_articles": total_articles - total_repealed,
            "total_findings": sum(by_code.values()),
            "findings_by_code": by_code,
            "statutes": [
                {
                    "name": r.statute.name,
                    "lsi_seq": r.metadata.lsi_seq,
                    "ef_yd": r.metadata.ef_yd,
                    "effective_date": r.statute.effective_date,
                    "articles": len(r.statute.articles),
                    "repealed_articles": sum(1 for a in r.statute.articles if a.is_repealed),
                    "finding_count": len(r.findings),
                    "findings": [f.to_dict() for f in r.findings],
                }
                for r in results
            ],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("Source: https://www.law.go.kr (LSW/lsInfoR.do)")
        print(f"Reference Date: {args.ref_date.isoformat()}")
        print(f"Statutes Scanned: {len(results)}")
        print(
            f"Articles Scanned: {total_articles} "
            f"(active {total_articles - total_repealed}, repealed {total_repealed})"
        )
        print(f"Total Findings: {sum(by_code.values())} ({by_code})")
        for r in results:
            rep_cnt = sum(1 for a in r.statute.articles if a.is_repealed)
            print(
                f"  - {r.statute.name} (lsiSeq={r.metadata.lsi_seq}, efYd={r.metadata.ef_yd}, "
                f"arts={len(r.statute.articles)} [{rep_cnt} repealed], findings={len(r.findings)})"
            )
        for r in results:
            if r.findings:
                print(
                    f"\n=== {r.statute.name} (lsiSeq={r.metadata.lsi_seq}, efYd={r.metadata.ef_yd}, "
                    f"{len(r.statute.articles)} arts, {len(r.findings)} findings) ==="
                )
                for f in r.findings:
                    print(f"  [{f.code}] {f.location} -> {f.target_ref}: {f.message}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
