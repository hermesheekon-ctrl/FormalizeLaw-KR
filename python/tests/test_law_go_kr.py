"""Unit and cached integration tests for the official `law.go.kr` fetcher and HTML parser."""

from __future__ import annotations

import datetime
import json
from pathlib import Path

import pytest

from formalizelaw_kr.linter.checks import lint_statute
from formalizelaw_kr.linter.law_go_kr import (
    KOREAN_TAX_STATUTES,
    audit_law_go_kr,
    download_statute_html,
    extract_metadata_from_landing_html,
    main as law_go_kr_main,
    parse_law_go_kr_html,
)

_REPO_ROOT = Path(__file__).resolve().parents[2]
_LIVE_CACHE_DIR = _REPO_ROOT / ".cache" / "law-go-kr"
_CACHE_READY = (_LIVE_CACHE_DIR / "index.json").is_file()


_SAMPLE_LANDING_HTML = """<!DOCTYPE html>
<html lang="ko">
<body>
  <input type="hidden" id="frm_lsiSeq" name="lsiSeq" value="280405" />
  <input type="hidden" id="frm_efYd" name="efYd" value="20260701" />
  <input type="hidden" id="lsNm" value="소득세법" />
</body>
</html>
"""

_SAMPLE_LS_INFO_R_HTML = """<!DOCTYPE html>
<html lang="ko">
<body>
  <input type="hidden" id="lsNm" name="lsNm" value="테스트세법" />
  <input type="hidden" id="lsiSeq" name="lsiSeq" value="999001" />
  <input type="hidden" id="efYd" name="efYd" value="20261101" />
  <div id="conTop" class="cont_top conTop">
    <h2> 테스트세법 </h2>
    <div class="ct_sub">
      <span> [시행 2026. 11. 1.] [법률 제21500호, 2026. 10. 1., 일부개정] </span>
    </div>
  </div>
  <div class="pgroup">
    <p class="gtit"> 제1장 총칙 <span class="sfon">&lt;개정 2026. 1. 1.&gt;</span> </p>
    <div class="lawcon">
      <p class="pty1_p4">
        <span class="bl"><label> 제1조(목적) </label></span>
        이 법은 <a class="link">제21조</a> <a class="link">제1항</a> <a class="link">제27호</a> 및
        <a class="link">「관세법」</a> <a class="link">제38조의 3</a> <a class="link">제1항</a>에 관한 사항을 정한다.
        <span class="sfon">&lt;개정 2026. 1. 1.&gt;</span>
      </p>
      <p class="pty1_de2">
        <span class="sfon">[전문개정 2026. 1. 1.]</span>
      </p>
    </div>
  </div>
  <div class="pgroup">
    <div class="lawcon">
      <p class="pty1_p4">
        <span class="bl"><label> 제3조(세액표) </label></span> ① 세액은 다음 각 호와 같다.
        <br /><img alt="과세표준 세액
1. 1천만원 이하 10만원
2. 삭제 &lt;2025. 12. 31.&gt;
3 1천만원 초과 20만원" src="/LSW/flDownload.do?flSeq=12345" />
      </p>
      <p class="pty1_de2_1">② 제1항에도 불구하고 다음 표와 같다.</p>
      <table>
        <tr><th>구분</th><th>세율</th></tr>
        <tr><td>가. 일반</td><td>100분의 10</td></tr>
      </table>
    </div>
  </div>
  <div class="pgroup">
    <div class="lawcon">
      <p class="pty1_p4">
        <span class="bl"><label> 제10조의2 삭제 </label></span>
        <span class="sfon">&lt;2024. 12. 31.&gt;</span>
      </p>
    </div>
  </div>
  <div class="pgroup">
    <div class="lawcon">
      <p class="pty1_p4">
        <span class="bl"><label> 제21조(기타소득) </label></span> ① 기타소득은 다음 각 호와 같다.
      </p>
      <p class="pty1_de2h">1. 상금</p>
      <p class="pty1_de2h">27. 가상자산소득</p>
      <p class="pty1_de2h">28. 다음 각 목의 소득</p>
      <p class="pty1_de3">가. 첫째 목</p>
      <p class="pty1_de4_1">1) 세부 세목</p>
      <p class="pty1_de2"><span class="sfon">[시행일: 2027. 1. 1.] 제21조제1항제27호</span></p>
    </div>
  </div>
  <div class="pgroup babl">
    <p class="pty1_ye1">
      <span class="bl">제21조(기타소득)</span> ① 기타소득은 다음 각 호와 같다.
    </p>
    <p class="pty1_de2h">1. 상금</p>
    <p class="pty1_de2h">27. 가상자산소득</p>
    <p class="pty1_de2h">28. 다음 각 목의 소득</p>
    <p class="pty1_de3">가. 첫째 목</p>
    <p class="pty1_de4_1">1) 세부 세목</p>
  </div>
  <div id="arDivArea">
    <div class="pgroup">
      <p class="pty3">부칙 &lt;법률 제21500호, 2026. 10. 1.&gt;</p>
      <div class="lawcon">
        <p class="pty1_p4"><span class="bl"><label>제1조(시행일)</label></span> 이 법은 2026년 11월 1일부터 시행한다.</p>
      </div>
    </div>
  </div>
</body>
</html>
"""


def test_korean_tax_statutes_list_complete_and_unique() -> None:
    assert len(KOREAN_TAX_STATUTES) == 35
    assert len(set(KOREAN_TAX_STATUTES)) == 35
    assert "소득세법" in KOREAN_TAX_STATUTES
    assert "조세특례제한법" in KOREAN_TAX_STATUTES
    assert "지방세특례제한법" in KOREAN_TAX_STATUTES


def test_extract_metadata_from_landing_html() -> None:
    meta = extract_metadata_from_landing_html("소득세법", _SAMPLE_LANDING_HTML)
    assert meta.name == "소득세법"
    assert meta.lsi_seq == "280405"
    assert meta.ef_yd == "20260701"
    assert "lsInfoR.do" in meta.info_url
    assert "lsiSeq=280405" in meta.info_url
    assert "efYd=20260701" in meta.info_url


def test_parse_law_go_kr_html_hierarchy_tables_deferred_and_addenda() -> None:
    statute = parse_law_go_kr_html(_SAMPLE_LS_INFO_R_HTML)
    assert statute.name == "테스트세법"
    assert statute.effective_date == "20261101"
    assert statute.law_type == "법률"

    # Chapter header skipped, arDivArea addenda separated, babl box deduplicated
    assert [a.key for a in statute.articles] == ["제1조", "제3조", "제10조의2", "제21조"]

    # <a> tag spacing artifacts cleanly repaired
    art1 = statute.articles[0]
    assert "제21조제1항제27호" in art1.content
    assert "「관세법」 제38조의3제1항" in art1.content

    # Inline flDownload image table + HTML <table> preserved
    art3 = statute.articles[1]
    assert len(art3.paragraphs) == 2
    p1 = art3.paragraphs[0]
    assert p1.normalized_number == "1"
    assert [s.normalized_number for s in p1.subparagraphs] == ["1", "2", "3"]
    assert p1.subparagraphs[1].is_repealed is True
    assert "1천만원 초과 20만원" in p1.subparagraphs[2].content
    p2 = art3.paragraphs[1]
    assert "구분 | 세율" in p2.content
    assert "가. 일반 | 100분의 10" in p2.content

    # Repealed branch article
    art10_2 = statute.articles[2]
    assert art10_2.is_repealed is True

    # Deferred 27호 preserved with nested item and sub-item
    art21 = statute.articles[3]
    assert len(art21.paragraphs) == 1
    assert [s.normalized_number for s in art21.paragraphs[0].subparagraphs] == ["1", "27", "28"]
    sub28 = art21.paragraphs[0].subparagraphs[2]
    assert len(sub28.items) == 1
    assert sub28.items[0].normalized_number == "가"
    assert "1) 세부 세목" in sub28.items[0].content

    # Addenda separated from main body so 부칙 제1조 does not collide with main body 제1조
    assert len(statute.addenda) == 1
    assert statute.addenda[0].promulgation_date == "20261001"
    assert statute.addenda[0].promulgation_number == "제21500호"
    assert "제1조(시행일)" in statute.addenda[0].content

    # Linting produces zero findings (no false dead ref on 제21조제1항제27호, no duplicate 제1조)
    findings = lint_statute(statute, reference_date=datetime.date(2026, 11, 30))
    assert findings == []


def test_cached_download_and_cli_offline(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    html_file = tmp_path / "999001_20261101.html"
    html_file.write_text(_SAMPLE_LS_INFO_R_HTML, encoding="utf-8")
    index = {
        "테스트세법": {
            "name": "테스트세법",
            "lsi_seq": "999001",
            "ef_yd": "20261101",
            "html_file": html_file.name,
        }
    }
    (tmp_path / "index.json").write_text(
        json.dumps(index, ensure_ascii=False), encoding="utf-8"
    )

    meta, loaded_path = download_statute_html("테스트세법", cache_dir=tmp_path, refresh=False)
    assert meta.lsi_seq == "999001"
    assert loaded_path == html_file

    rc = law_go_kr_main(
        ["--laws", "테스트세법", "--cache-dir", str(tmp_path), "--ref-date", "2026-11-30", "--json"]
    )
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["statutes_scanned"] == 1
    assert payload["articles_scanned"] == 4
    assert payload["total_findings"] == 0


@pytest.mark.skipif(not _CACHE_READY, reason="Cached official law.go.kr HTML not present under .cache/law-go-kr")
def test_live_cached_35_tax_statutes_audit() -> None:
    results = audit_law_go_kr(
        law_names=KOREAN_TAX_STATUTES,
        cache_dir=_LIVE_CACHE_DIR,
        reference_date=datetime.date(2026, 11, 30),
        refresh=False,
    )
    assert len(results) == 35
    total_articles = sum(len(r.statute.articles) for r in results)
    assert total_articles == 3348

    by_name = {r.statute.name: r for r in results}

    # Previously problematic 16 corpus artifacts must all be 0 DEAD_REFERENCE on official law.go.kr
    for clean_name in ("소득세법", "인지세법", "농어촌특별세법"):
        dead = [f for f in by_name[clean_name].findings if f.code == "DEAD_REFERENCE"]
        assert dead == [], f"Expected 0 DEAD_REFERENCE for {clean_name}, got {dead}"

    # 소득세법 includes deferred 제21조제1항제27호 and 제164조의4
    income_keys = {a.key for a in by_name["소득세법"].statute.articles}
    assert "제164조의4" in income_keys
    assert len(income_keys) == 326

    # Real defects remain exact
    stcl_dead = [f for f in by_name["조세특례제한법"].findings if f.code == "DEAD_REFERENCE"]
    assert [(f.location, f.target_ref) for f in stcl_dead] == [("제72조제2항", "제63조의3")]

    local_stcl_dead = [f for f in by_name["지방세특례제한법"].findings if f.code == "DEAD_REFERENCE"]
    assert [(f.location, f.target_ref) for f in local_stcl_dead] == [
        ("제171조제1항", "제103조제2항제3호"),
        ("제171조제2항", "제103조제2항제3호"),
    ]

    all_findings = [f for r in results for f in r.findings]
    assert sum(1 for f in all_findings if f.code == "DEAD_REFERENCE") == 3
    assert sum(1 for f in all_findings if f.code == "DRAFTING_TYPO") == 5
    assert sum(1 for f in all_findings if f.code == "DUPLICATE_DESIGNATION") == 0
    assert sum(1 for f in all_findings if f.code == "BROKEN_JUNYONG") == 0
