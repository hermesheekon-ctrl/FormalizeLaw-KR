"""Offline unit tests and cached live-statute tests for `cross_statute.py`."""

from __future__ import annotations

import datetime
import json
from pathlib import Path

import pytest

from formalizelaw_kr.linter import cross_statute
from formalizelaw_kr.linter.checks import check_dead_references
from formalizelaw_kr.linter.cross_statute import (
    MultiStatuteIndex,
    check_cross_statute_references,
    run_cross_statute_audit,
)
from formalizelaw_kr.linter.law_go_kr import (
    CORE_TAX_3TIER_STATUTES,
    CORE_TAX_FAMILIES,
)
from formalizelaw_kr.linter.xml_parser import Article, Paragraph, Statute, Subparagraph

_REPO_ROOT = Path(__file__).resolve().parents[2]
_LIVE_CACHE_DIR = _REPO_ROOT / ".cache" / "law-go-kr"
_CACHE_READY = (_LIVE_CACHE_DIR / "index.json").is_file() and (
    len(json.loads((_LIVE_CACHE_DIR / "index.json").read_text(encoding="utf-8"))) >= 53
)


def _art(
    key: str,
    title: str,
    content: str = "",
    paragraphs: tuple[Paragraph, ...] = (),
    is_repealed: bool = False,
) -> Article:
    return Article(
        key=key,
        number=key.replace("제", "").split("조")[0],
        branch_number=None,
        title=title,
        content=content or f"{key}({title})",
        paragraphs=paragraphs,
        is_repealed=is_repealed,
    )


def _build_fixture_statutes() -> tuple[Statute, Statute, Statute, Statute]:
    parent_law = Statute(
        name="모세법",
        effective_date="20260101",
        law_type="법률",
        articles=(
            _art("제1조", "목적", "제1조(목적) 목적 규정이다."),
            _art(
                "제2조",
                "과세",
                paragraphs=(
                    Paragraph(
                        number="①",
                        normalized_number="1",
                        content="① 세율은 다음 각 호와 같다.",
                        subparagraphs=(
                            Subparagraph(number="1.", normalized_number="1", content="1. 기본"),
                            Subparagraph(
                                number="2.",
                                normalized_number="2",
                                content="2. 삭제",
                                is_repealed=True,
                            ),
                        ),
                    ),
                ),
            ),
            _art("제3조", "삭제", "제3조 삭제", is_repealed=True),
            _art(
                "제10조",
                "특례",
                content="제10조(특례) 「타세법」 제1조(「타세법」 제2조에 해당하는 경우는 제외한다) 및 제2조와 제99조를 준용하지 않는다.",
            ),
        ),
    )
    decree = Statute(
        name="모세법 시행령",
        effective_date="20260101",
        law_type="대통령령",
        articles=(
            _art("제1조", "목적", "제1조(목적) 이 영은 법 제1조에서 위임된 사항을 정한다."),
            _art(
                "제2조",
                "세율",
                "제2조(세율) 법 제2조제1항제1호, 법 제2조제1항제2호, 법 제3조 및 법 제99조를 적용하며, 이 영 제1조를 따른다.",
            ),
            _art(
                "제3조",
                "경과규정",
                "제3조(경과규정) 종전의 법 제3조, 개정되기 전의 「타세법」 제5조 및 같은 법 제6조, 「타세법」 부칙 제8조, 「민법」 제999조는 제외한다.",
            ),
            _art("제4조", "삭제", "제4조 삭제", is_repealed=True),
        ),
    )
    rule = Statute(
        name="모세법 시행규칙",
        effective_date="20260101",
        law_type="재정경제부령",
        articles=(
            _art(
                "제1조",
                "서식",
                "제1조(서식) 영 제1조, 영 제4조, 법 제3조 및 이 규칙 제77조에 따른다.",
            ),
        ),
    )
    other_law = Statute(
        name="타세법",
        effective_date="20260101",
        law_type="법률",
        articles=(
            _art("제1조", "목적", "제1조(목적) 타세법 목적."),
            _art("제2조", "범위", "제2조(범위) 타세법 범위."),
            _art("제5조", "삭제", "제5조 삭제", is_repealed=True),
            _art("제6조", "삭제", "제6조 삭제", is_repealed=True),
        ),
    )
    return parent_law, decree, rule, other_law


def test_core_3tier_statutes_list_is_complete() -> None:
    assert len(CORE_TAX_FAMILIES) == 9
    assert len(CORE_TAX_3TIER_STATUTES) == 27
    assert len(set(CORE_TAX_3TIER_STATUTES)) == 27
    for fam in CORE_TAX_FAMILIES:
        assert fam in CORE_TAX_3TIER_STATUTES
        assert f"{fam} 시행령" in CORE_TAX_3TIER_STATUTES
        assert f"{fam} 시행규칙" in CORE_TAX_3TIER_STATUTES


def test_decree_and_rule_hierarchy_resolution() -> None:
    parent_law, decree, rule, other_law = _build_fixture_statutes()
    index = MultiStatuteIndex([parent_law, decree, rule, other_law])

    decree_findings = check_cross_statute_references(decree, index)
    decree_targets = [(f.location, f.target_ref, f.detail["pattern"], f.detail["reason"]) for f in decree_findings]
    assert decree_targets == [
        ("제2조", "모세법 제2조제1항제2호", "decree_to_law", "repealed_subparagraph"),
        ("제2조", "모세법 제3조", "decree_to_law", "repealed_article"),
        ("제2조", "모세법 제99조", "decree_to_law", "missing_article"),
    ]
    # `이 영 제1조` inside decree must stay intra-statute (0 intra dead refs here)
    assert check_dead_references(decree) == []

    rule_findings = check_cross_statute_references(rule, index)
    rule_targets = [(f.location, f.target_ref, f.detail["pattern"], f.detail["reason"]) for f in rule_findings]
    assert rule_targets == [
        ("제1조", "모세법 시행령 제4조", "rule_to_decree", "repealed_article"),
        ("제1조", "모세법 제3조", "rule_to_law", "repealed_article"),
    ]
    # `이 규칙 제77조` must be caught as intra-statute DEAD_REFERENCE, not cross-statute
    intra_rule = check_dead_references(rule)
    assert [(f.location, f.target_ref) for f in intra_rule] == [("제1조", "제77조")]


def test_explicit_quoted_same_law_and_paren_scope_restoration() -> None:
    parent_law, decree, rule, other_law = _build_fixture_statutes()
    st_quote = Statute(
        name="모세법",
        effective_date="20260101",
        law_type="법률",
        articles=(
            _art("제1조", "목적", "제1조(목적)"),
            _art(
                "제2조",
                "인용",
                "제2조(인용) 「타세법」 제1조 및 같은 법 제5조와 「소득세법」 제89조제1항제3호의1세대 1주택을 적용한다.",
            ),
            _art(
                "제10조",
                "괄호",
                "제10조(괄호) 제1조(「타세법」 제1조에 해당하는 경우는 제외한다) 및 제99조에 따른다.",
            ),
        ),
    )
    index = MultiStatuteIndex([st_quote, other_law])

    cross = check_cross_statute_references(st_quote, index)
    # `같은 법 제5조` -> 타세법 제5조 (repealed); `제3호의1세대` must NOT trigger `제3의1호`;
    # `제99조` after closing `)` must revert to SELF (`모세법`), not `타세법`.
    assert [(f.location, f.target_ref, f.detail["pattern"]) for f in cross] == [
        ("제2조", "타세법 제5조", "same_law"),
    ]
    intra = check_dead_references(st_quote)
    assert [(f.location, f.target_ref) for f in intra] == [("제10조", "제99조")]


def test_local_alias_overrides_parent_law() -> None:
    parent_law, decree, rule, other_law = _build_fixture_statutes()
    aliased_decree = Statute(
        name="모세법 시행령",
        effective_date="20260101",
        law_type="대통령령",
        articles=(
            _art(
                "제5조",
                "별칭",
                '제5조(별칭) 「타세법」(이하 "법"이라 한다) 제1조 및 법 제5조에 따른다.',
            ),
        ),
    )
    index = MultiStatuteIndex([parent_law, aliased_decree, other_law])
    cross = check_cross_statute_references(aliased_decree, index)
    assert [(f.location, f.target_ref) for f in cross] == [("제5조", "타세법 제5조")]


def test_cross_statute_audit_and_cli_offline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    html_law = """<!DOCTYPE html><html lang="ko"><body>
      <input type="hidden" id="lsNm" value="테스트법" />
      <input type="hidden" id="lsiSeq" value="1001" />
      <input type="hidden" id="efYd" value="20260101" />
      <div class="ct_sub"><span>[시행 2026. 1. 1.] [법률 제1호]</span></div>
      <div class="pgroup"><div class="lawcon">
        <p class="pty1_p4"><span class="bl"><label>제1조(목적)</label></span> 목적.</p>
      </div></div>
      <div class="pgroup"><div class="lawcon">
        <p class="pty1_p4"><span class="bl"><label>제2조 삭제</label></span></p>
      </div></div>
    </body></html>"""
    html_decree = """<!DOCTYPE html><html lang="ko"><body>
      <input type="hidden" id="lsNm" value="테스트법 시행령" />
      <input type="hidden" id="lsiSeq" value="1002" />
      <input type="hidden" id="efYd" value="20260101" />
      <div class="ct_sub"><span>[시행 2026. 1. 1.] [대통령령 제1호]</span></div>
      <div class="pgroup"><div class="lawcon">
        <p class="pty1_p4"><span class="bl"><label>제1조(시행)</label></span> 법 제2조에 따른다.</p>
      </div></div>
    </body></html>"""

    (tmp_path / "1001_20260101.html").write_text(html_law, encoding="utf-8")
    (tmp_path / "1002_20260101.html").write_text(html_decree, encoding="utf-8")
    (tmp_path / "index.json").write_text(
        json.dumps(
            {
                "테스트법": {"name": "테스트법", "lsi_seq": "1001", "ef_yd": "20260101", "html_file": "1001_20260101.html"},
                "테스트법 시행령": {"name": "테스트법 시행령", "lsi_seq": "1002", "ef_yd": "20260101", "html_file": "1002_20260101.html"},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(cross_statute, "CORE_TAX_3TIER_STATUTES", ("테스트법", "테스트법 시행령"))
    monkeypatch.setattr(cross_statute, "CORE_TAX_FAMILIES", ("테스트법",))
    rc = cross_statute.main(["--cache-dir", str(tmp_path), "--ref-date", "2026-11-30", "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["statutes_scanned"] == 2
    assert payload["cross_dead_refs"] == 1
    assert payload["statutes"][1]["cross_dead_refs"][0]["target_ref"] == "테스트법 제2조"


@pytest.mark.skipif(not _CACHE_READY, reason="Cached 27-statute law.go.kr HTML not present under .cache/law-go-kr")
def test_live_cached_27_statutes_cross_audit() -> None:
    loaded = cross_statute.load_cached_statutes(CORE_TAX_3TIER_STATUTES, _LIVE_CACHE_DIR)
    report = run_cross_statute_audit(loaded, reference_date=datetime.date(2026, 11, 30))
    assert len(report.entries) == 27

    by_name = {e.statute.name: e for e in report.entries}
    assert by_name["소득세법 시행령"].statute.law_type == "대통령령"
    assert by_name["소득세법 시행규칙"].statute.law_type.endswith("부령")

    # Confirmed genuine defects certified in CrossStatuteCert.lean
    local_stcl_rule_cross = {(f.location, f.target_ref) for f in by_name["지방세특례제한법 시행규칙"].cross_dead_refs}
    assert ("제8조의2제5항", "지방세특례제한법 제80조의3") in local_stcl_rule_cross

    stcl_decree_intra = {(f.location, f.target_ref) for f in by_name["조세특례제한법 시행령"].intra_dead_refs}
    assert ("제104조의7제8항제4호", "제144조") in stcl_decree_intra
    assert ("제7조제1항제1호", "제4조") in stcl_decree_intra

    stcl_decree_cross = {(f.location, f.target_ref) for f in by_name["조세특례제한법 시행령"].cross_dead_refs}
    assert ("제27조의4제5항제5호", "조세특례제한법 제6조제3항제20호") in stcl_decree_cross
    assert ("제104조의2제1항", "조세특례제한법 제104조의5") in stcl_decree_cross

    local_stcl_cross = {(f.location, f.target_ref) for f in by_name["지방세특례제한법"].cross_dead_refs}
    assert ("제97조제1항", "소득세법 제57조제1항제1호") in local_stcl_cross
    assert ("제97조제1항", "소득세법 제57조제1항제2호") in local_stcl_cross

    income_rule_cross = {(f.location, f.target_ref) for f in by_name["소득세법 시행규칙"].cross_dead_refs}
    assert ("제45조", "소득세법 제35조제1항제2호") in income_rule_cross
    assert ("제103조제8항", "소득세법 시행령 제175조의2") in income_rule_cross

    corp_rule_intra = {(f.location, f.target_ref) for f in by_name["법인세법 시행규칙"].intra_dead_refs}
    assert ("제82조제7항제3의13호", "제50조의3제10항") in corp_rule_intra

    stcl_cross = {(f.location, f.target_ref) for f in by_name["조세특례제한법"].cross_dead_refs}
    assert ("제104조의8제2항", "부가가치세법 제65조") in stcl_cross
