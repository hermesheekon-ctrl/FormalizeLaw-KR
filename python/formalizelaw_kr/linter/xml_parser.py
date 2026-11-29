"""Parser for Korean statute XML following the open.law.go.kr schema."""

from __future__ import annotations

import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

_CIRCLED_MAP: dict[str, str] = {}
# ①..⑳ (1..20): U+2460..U+2473
for _i in range(20):
    _CIRCLED_MAP[chr(0x2460 + _i)] = str(_i + 1)
# ㉑..㉟ (21..35): U+3251..U+325F
for _i in range(15):
    _CIRCLED_MAP[chr(0x3251 + _i)] = str(21 + _i)
# ㊱..㊿ (36..50): U+32B1..U+32BF
for _i in range(15):
    _CIRCLED_MAP[chr(0x32B1 + _i)] = str(36 + _i)

_RE_ARTICLE_KEY = re.compile(r"^제\s*(\d+)\s*조(?:\s*의\s*(\d+))?$")
_RE_PARA_NO = re.compile(r"^(?:제\s*)?(\d+)\s*항?$")
_RE_SUB_NO = re.compile(r"^(?:제\s*)?(\d+(?:\s*의\s*\d+)?)\s*호?\.?$")
_RE_REPEALED_ARTICLE = re.compile(
    r"^\s*(?:제\s*\d+\s*조(?:\s*의\s*\d+)?\s*)?(?:\([^)]*\)\s*)?삭제(?:\s*<[^>]*>|\s*$)"
)
_RE_REPEALED_CHILD = re.compile(
    r"^\s*(?:[①-⑳㉑-㉟㊱-㊿]|\(\d+\)|[가-힣]\.?|\d+(?:의\d+)?\.?)\s*삭제(?:\s*<[^>]*>|\s*$)"
)


@dataclass(frozen=True)
class Item:
    """목 (item) within a subparagraph."""

    number: str
    normalized_number: str
    content: str


@dataclass(frozen=True)
class Subparagraph:
    """호 (subparagraph) within a paragraph."""

    number: str
    normalized_number: str
    content: str
    items: tuple[Item, ...] = field(default_factory=tuple)
    is_repealed: bool = False


@dataclass(frozen=True)
class Paragraph:
    """항 (paragraph) within an article."""

    number: str
    normalized_number: str
    content: str
    subparagraphs: tuple[Subparagraph, ...] = field(default_factory=tuple)
    is_repealed: bool = False


@dataclass(frozen=True)
class Article:
    """조문 (article) within a statute."""

    key: str
    number: str
    branch_number: str | None
    title: str
    content: str
    paragraphs: tuple[Paragraph, ...] = field(default_factory=tuple)
    is_repealed: bool = False

    def all_texts(self) -> list[tuple[str, str]]:
        """Return `(location, text)` pairs for this article and all descendants."""
        out: list[tuple[str, str]] = []
        if self.content:
            out.append((self.key, self.content))
        for para in self.paragraphs:
            p_loc = f"{self.key}제{para.normalized_number}항"
            if para.content:
                out.append((p_loc, para.content))
            for sub in para.subparagraphs:
                s_loc = f"{p_loc}제{sub.normalized_number}호"
                if sub.content:
                    out.append((s_loc, sub.content))
                for item in sub.items:
                    i_loc = f"{s_loc}{item.normalized_number}목"
                    if item.content:
                        out.append((i_loc, item.content))
        return out

    def full_text(self) -> str:
        """Return concatenated text across article content and descendants."""
        return "\n".join(text for _, text in self.all_texts())


@dataclass(frozen=True)
class Addendum:
    """부칙 (addendum) section of a statute."""

    promulgation_date: str
    promulgation_number: str
    content: str


@dataclass(frozen=True)
class Statute:
    """Parsed Korean statute from open.law.go.kr XML."""

    name: str
    effective_date: str
    law_type: str
    articles: tuple[Article, ...] = field(default_factory=tuple)
    addenda: tuple[Addendum, ...] = field(default_factory=tuple)

    def effective_date_yyyymmdd(self) -> int:
        """Return effective date as an integer YYYYMMDD, or 0 if unavailable."""
        digits = re.sub(r"\D", "", self.effective_date)
        if len(digits) == 8:
            return int(digits)
        return 0


def _elem_text(parent: ET.Element | None, tag: str) -> str:
    if parent is None:
        return ""
    child = parent.find(tag)
    if child is None:
        return ""
    return "".join(child.itertext()).strip()


def normalize_article_key(article_no: str, branch_no: str | None = None) -> str:
    """Normalize article number and optional branch number into e.g. '제12조' or '제12조의2'."""
    raw = article_no.strip()
    m = _RE_ARTICLE_KEY.match(raw)
    if m:
        base = str(int(m.group(1)))
        extracted_branch = m.group(2)
    elif raw.isdigit():
        base = str(int(raw))
        extracted_branch = None
    else:
        base = raw
        extracted_branch = None

    branch = branch_no.strip() if branch_no else extracted_branch
    if branch and branch != "0":
        branch_norm = str(int(branch)) if branch.isdigit() else branch
        return f"제{base}조의{branch_norm}"
    return f"제{base}조"


def normalize_paragraph_number(raw: str) -> str:
    """Normalize paragraph numbers like '①', '(1)', or '1' into '1'."""
    s = raw.strip()
    if s in _CIRCLED_MAP:
        return _CIRCLED_MAP[s]
    if s.startswith("(") and s.endswith(")") and s[1:-1].strip().isdigit():
        return str(int(s[1:-1].strip()))
    m = _RE_PARA_NO.match(s)
    if m:
        return str(int(m.group(1)))
    return s


def normalize_subparagraph_number(raw: str) -> str:
    """Normalize subparagraph numbers like '1.', '1의2.' into '1', '1의2'."""
    s = raw.strip().rstrip(".")
    m = _RE_SUB_NO.match(s)
    if m:
        inner = re.sub(r"\s+", "", m.group(1))
        if "의" in inner:
            a, b = inner.split("의", 1)
            return f"{int(a)}의{int(b)}"
        return str(int(inner))
    return s


def normalize_item_number(raw: str) -> str:
    """Normalize item numbers like '가.' into '가'."""
    return raw.strip().rstrip(".")


def is_repealed_article(content: str, title: str = "") -> bool:
    """Return True if an article represents a repealed ('삭제') provision."""
    t = title.strip()
    c = content.strip()
    if t == "삭제" and (not c or "삭제" in c):
        return True
    return bool(_RE_REPEALED_ARTICLE.match(c))


def is_repealed_child(content: str) -> bool:
    """Return True if a paragraph or subparagraph represents a repealed ('삭제') unit."""
    return bool(_RE_REPEALED_CHILD.match(content.strip()))


def _parse_item(elem: ET.Element) -> Item:
    num = _elem_text(elem, "목번호")
    content = _elem_text(elem, "목내용")
    return Item(
        number=num,
        normalized_number=normalize_item_number(num),
        content=content,
    )


def _parse_subparagraph(elem: ET.Element) -> Subparagraph:
    num = _elem_text(elem, "호번호")
    content = _elem_text(elem, "호내용")
    items = tuple(_parse_item(item_el) for item_el in elem.findall("목"))
    return Subparagraph(
        number=num,
        normalized_number=normalize_subparagraph_number(num),
        content=content,
        items=items,
        is_repealed=is_repealed_child(content),
    )


def _parse_paragraph(elem: ET.Element) -> Paragraph:
    num = _elem_text(elem, "항번호")
    content = _elem_text(elem, "항내용")
    subs = tuple(_parse_subparagraph(sub_el) for sub_el in elem.findall("호"))
    return Paragraph(
        number=num,
        normalized_number=normalize_paragraph_number(num),
        content=content,
        subparagraphs=subs,
        is_repealed=is_repealed_child(content) and not subs,
    )


def _parse_article(elem: ET.Element) -> Article | None:
    unit_type = _elem_text(elem, "조문여부")
    if unit_type == "전문":
        return None

    raw_no = _elem_text(elem, "조문번호")
    raw_branch = _elem_text(elem, "조문가지번호")
    branch = raw_branch if raw_branch and raw_branch != "0" else None
    title = _elem_text(elem, "조문제목")
    content = _elem_text(elem, "조문내용")
    paragraphs = tuple(_parse_paragraph(p_el) for p_el in elem.findall("항"))
    key = normalize_article_key(raw_no, branch)
    repealed = is_repealed_article(content, title) and not paragraphs

    return Article(
        key=key,
        number=raw_no,
        branch_number=branch,
        title=title,
        content=content,
        paragraphs=paragraphs,
        is_repealed=repealed,
    )


def _parse_addenda(root: ET.Element) -> tuple[Addendum, ...]:
    addenda: list[Addendum] = []
    for add_section in root.findall("부칙"):
        units = add_section.findall("부칙단위")
        if units:
            for unit in units:
                addenda.append(
                    Addendum(
                        promulgation_date=_elem_text(unit, "부칙공포일자"),
                        promulgation_number=_elem_text(unit, "부칙공포번호"),
                        content=_elem_text(unit, "부칙내용"),
                    )
                )
        else:
            content = _elem_text(add_section, "부칙내용")
            if not content:
                content = "".join(add_section.itertext()).strip()
            if content:
                addenda.append(
                    Addendum(
                        promulgation_date=_elem_text(add_section, "부칙공포일자"),
                        promulgation_number=_elem_text(add_section, "부칙공포번호"),
                        content=content,
                    )
                )
    return tuple(addenda)


def parse_statute_xml(xml_text: str) -> Statute:
    """Parse an open.law.go.kr XML string into a `Statute` dataclass."""
    root = ET.fromstring(xml_text)
    if root.tag != "법령":
        found = root.find(".//법령")
        if found is None:
            raise ValueError(f"Expected root tag <법령>, got <{root.tag}>")
        root = found

    basic = root.find("기본정보")
    name = _elem_text(basic, "법령명_한글")
    effective_date = _elem_text(basic, "시행일자")
    law_type = _elem_text(basic, "법종구분")

    articles: list[Article] = []
    articles_section = root.find("조문")
    if articles_section is not None:
        for unit in articles_section.findall("조문단위"):
            parsed = _parse_article(unit)
            if parsed is not None:
                articles.append(parsed)

    addenda = _parse_addenda(root)
    return Statute(
        name=name,
        effective_date=effective_date,
        law_type=law_type,
        articles=tuple(articles),
        addenda=addenda,
    )


def parse_statute_file(path: str | Path) -> Statute:
    """Read and parse an open.law.go.kr XML file from disk."""
    xml_text = Path(path).read_text(encoding="utf-8")
    return parse_statute_xml(xml_text)


def fetch_statute_xml(mst: str, oc: str, timeout: float = 30.0) -> str:
    """Fetch statute XML from the open.law.go.kr DRF API."""
    if not mst.strip():
        raise ValueError("mst must be non-empty")
    if not oc.strip():
        raise ValueError("oc must be non-empty")

    query = urllib.parse.urlencode(
        {"OC": oc.strip(), "target": "law", "MST": mst.strip(), "type": "XML"}
    )
    url = f"https://www.law.go.kr/DRF/lawService.do?{query}"
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        raw_bytes: bytes = resp.read()
    return raw_bytes.decode("utf-8")
