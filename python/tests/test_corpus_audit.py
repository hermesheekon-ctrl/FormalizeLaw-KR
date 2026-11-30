"""Unit tests for the `lexifina/south-korea-law` corpus adapter and audit runner."""

from __future__ import annotations

import datetime
import json
from pathlib import Path

from formalizelaw_kr.linter.checks import lint_statute
from formalizelaw_kr.linter.corpus_audit import (
    audit_corpus,
    find_all_statute_dirs,
    find_tax_statute_dirs,
    generate_corpus_audit_certificate,
    is_tax_statute_title,
    main as corpus_audit_main,
    parse_corpus_article_file,
    parse_corpus_statute_dir,
)


def _create_sample_corpus_statute(
    root: Path,
    category: str = "법률",
    year: str = "1949",
    folder_name: str = "소득세법",
    title: str = "소득세법",
    effective_row: str = "| 2026-07-01 | 법률 제21221호, 2025. 12. 23. | 일부개정 | [law.go.kr](https://example.invalid) |",
    articles: dict[str, str] | None = None,
    addenda: dict[str, str] | None = None,
) -> Path:
    statute_dir = root / category / year / folder_name
    statute_dir.mkdir(parents=True, exist_ok=True)
    (statute_dir / "README.md").write_text(
        f"# {title}\n\n"
        "| 시행일 (In-force) | 공포 | 구분 | 원문 |\n"
        "| --- | --- | --- | --- |\n"
        f"{effective_row}\n",
        encoding="utf-8",
    )
    for filename, content in (articles or {}).items():
        (statute_dir / filename).write_text(content, encoding="utf-8")
    for filename, content in (addenda or {}).items():
        (statute_dir / filename).write_text(content, encoding="utf-8")
    return statute_dir


def test_parse_corpus_article_hierarchy_and_repealed(tmp_path: Path) -> None:
    art_file = tmp_path / "art-0014.md"
    art_file.write_text(
        "제14조(과세표준의 계산)\n"
        "① 거주자의 종합소득 과세표준은 다음 각 호와 같다.\n"
        "1. 종합소득\n"
        "가. 이자소득\n"
        "1) 금융회사등의 이자\n"
        "나. 배당소득\n"
        "2. 삭제\n"
        "② 제1항에도 불구하고 예외를 둔다.\n",
        encoding="utf-8",
    )
    art = parse_corpus_article_file(art_file)
    assert art.key == "제14조"
    assert art.title == "과세표준의 계산"
    assert art.is_repealed is False
    assert len(art.paragraphs) == 2
    assert art.paragraphs[0].normalized_number == "1"
    assert len(art.paragraphs[0].subparagraphs) == 2
    assert art.paragraphs[0].subparagraphs[0].normalized_number == "1"
    assert len(art.paragraphs[0].subparagraphs[0].items) == 2
    assert "1) 금융회사등의 이자" in art.paragraphs[0].subparagraphs[0].items[0].content
    assert art.paragraphs[0].subparagraphs[1].is_repealed is True

    repealed_file = tmp_path / "art-0063-03.md"
    repealed_file.write_text("제63조의3 삭제\n", encoding="utf-8")
    repealed = parse_corpus_article_file(repealed_file)
    assert repealed.key == "제63조의3"
    assert repealed.is_repealed is True


def test_parse_corpus_statute_dir_ordering_and_metadata(tmp_path: Path) -> None:
    statute_dir = _create_sample_corpus_statute(
        tmp_path,
        articles={
            "art-0010-02.md": "제10조의2(특례) 제10조에 따른다.\n",
            "art-0010.md": "제10조(기본) 제99조를 적용한다.\n",
            "art-0001.md": "제1조(목적) 목적 규정.\n",
        },
        addenda={
            "buchik-20251223-21221.md": "부칙 <법률 제21221호, 2025. 12. 23.>\n제1조(시행일) 2026년 7월 1일부터 시행한다.\n"
        },
    )
    statute = parse_corpus_statute_dir(statute_dir)
    assert statute.name == "소득세법"
    assert statute.effective_date == "20260701"
    assert statute.law_type == "법률"
    assert [a.key for a in statute.articles] == ["제1조", "제10조", "제10조의2"]
    assert len(statute.addenda) == 1
    assert statute.addenda[0].promulgation_date == "20251223"
    assert statute.addenda[0].promulgation_number == "제21221호"

    findings = lint_statute(statute, reference_date=datetime.date(2026, 11, 30))
    assert len(findings) == 1
    assert findings[0].code == "DEAD_REFERENCE"
    assert findings[0].target_ref == "제99조"


def test_tax_statute_discovery_and_audit_corpus(tmp_path: Path) -> None:
    _create_sample_corpus_statute(
        tmp_path,
        year="1965",
        folder_name="조세특례제한법",
        title="조세특례제한법",
        articles={
            "art-0001.md": "제1조(목적) 목적.\n",
            "art-0063-03.md": "제63조의3 삭제\n",
            "art-0072.md": "제72조(특례)\n① 본문.\n② 제63조의3을 적용하지 아니한다.\n",
        },
    )
    _create_sample_corpus_statute(
        tmp_path,
        year="1958",
        folder_name="민법",
        title="민법",
        articles={"art-0001.md": "제1조(법원) 민사에 관하여 법률에 규정이 없으면 관습법에 의한다.\n"},
    )

    assert is_tax_statute_title("조세특례제한법") is True
    assert is_tax_statute_title("민법") is False
    assert len(find_all_statute_dirs(tmp_path)) == 2
    tax_dirs = find_tax_statute_dirs(tmp_path)
    assert len(tax_dirs) == 1
    assert tax_dirs[0].name == "조세특례제한법"

    results = audit_corpus(tmp_path, reference_date=datetime.date(2026, 11, 30), tax_only=True)
    assert len(results) == 1
    assert len(results[0].findings) == 1
    assert results[0].findings[0].code == "DEAD_REFERENCE"
    assert results[0].findings[0].target_ref == "제63조의3"

    cert = generate_corpus_audit_certificate(
        [("STCL", results[0].statute, results[0].findings)],
        reference_date=datetime.date(2026, 11, 30),
        corpus_commit="deadbeef",
    )
    assert "namespace FormalizeLawKR.Linter.RealStatuteAuditCert" in cert
    assert 'isDeadRef statuteIndex "제63조의3" = true' in cert
    assert "sorry" not in cert


def test_refined_korean_prose_patterns_avoid_false_positives(tmp_path: Path) -> None:
    statute_dir = _create_sample_corpus_statute(
        tmp_path,
        year="1949",
        folder_name="관세법",
        title="관세법",
        articles={
            "art-0010.md": (
                "제10조(신고)\n"
                "① 「국세기본법」 제47조의2부터 제47조의5까지 및 제65조의2를 준용한다. "
                "이 경우 “제47조의4제1항제1호” 및 “납부기한”은 각각 “가산세” 및 “기한”으로 본다.\n"
                "② 「소득세법」 제98조의 5 또는 제98조의6과 법률 제12345호 부칙 제99조는 제외한다.\n"
                "③ 다음의 구분에 따른 비율\n"
                "1. 가목 비율\n"
                "가. 기본 비율(제1호의 경우 100분의 20)\n"
                "1) 중소기업: 100분의 30\n"
                "2) 그 밖의 경우[1)에 해당하는 경우는 제외한다]: 100분의 10\n"
            ),
            "art-0020.md": (
                "제20조(한시특례)\n"
                "① 2021년 1월 1일부터 2022년 12월 31일까지는 1만분의 43으로 하고, "
                "2028년 12월 31일까지 감면한다.\n"
            ),
            "art-0021.md": "제21조(적용) 제20조에 따라 적용한다.\n",
        },
    )
    statute = parse_corpus_statute_dir(statute_dir)
    findings = lint_statute(statute, reference_date=datetime.date(2026, 11, 30))
    assert findings == []


def test_corpus_audit_cli_json(tmp_path: Path, capsys: object) -> None:
    _create_sample_corpus_statute(
        tmp_path,
        year="1974",
        folder_name="국세기본법",
        title="국세기본법",
        articles={
            "art-0001.md": "제1조(목적) 목적.\n",
            "art-0002.md": "제2조(정의) 제88조를 준용한다.\n",
        },
    )
    rc = corpus_audit_main(
        ["--corpus", str(tmp_path), "--ref-date", "2026-11-30", "--json"]
    )
    assert rc == 0
    captured = capsys.readouterr()  # type: ignore[attr-defined]
    payload = json.loads(captured.out)
    assert payload["statutes_scanned"] == 1
    assert payload["articles_scanned"] == 2
    assert payload["total_findings"] == 1
    assert payload["findings_by_code"] == {"BROKEN_JUNYONG": 1}


def test_corpus_audit_drafting_typos_without_false_dead_refs(tmp_path: Path) -> None:
    _create_sample_corpus_statute(
        tmp_path,
        year="2005",
        folder_name="자유무역협정관세법",
        title="자유무역협정(FTA)관세법",
        articles={
            "art-0001.md": "제1조(목적) 목적.\n",
            "art-0009.md": (
                "제9조(협정관세 사후적용의 신청)\n"
                "② 다음 각 호와 같다.\n"
                "1. 수입자가 「관세법」 제87조에 따라 품목분류가 변경되어 "
                "같은 제38조의3제1항 전단에 따라 수정신고를 하는 경우\n"
            ),
        },
    )
    _create_sample_corpus_statute(
        tmp_path,
        year="2010",
        folder_name="지방세기본법",
        title="지방세기본법",
        articles={
            "art-0001.md": "제1조(목적) 목적.\n",
            "art-0096.md": (
                "제96조(결정 등)\n"
                "⑧ 이의신청의 대상이 되는 처분이 「지방세법」 제91조, 제103조, "
                "103조의19, 103조의34, 103조의41 및 제103조의47에 따른 지방소득세의 "
                "과세표준 산정에 관한 사항인 경우에는 의견을 조회할 수 있다.\n"
            ),
        },
    )

    results = audit_corpus(tmp_path, reference_date=datetime.date(2026, 11, 30), tax_only=True)
    by_name = {r.statute.name: r.findings for r in results}

    fta_findings = by_name["자유무역협정(FTA)관세법"]
    assert all(f.code == "DRAFTING_TYPO" for f in fta_findings)
    assert len(fta_findings) == 1
    assert fta_findings[0].location == "제9조제2항제1호"
    assert fta_findings[0].target_ref == "제38조의3제1항"

    ltb_findings = by_name["지방세기본법"]
    assert all(f.code == "DRAFTING_TYPO" for f in ltb_findings)
    assert [f.target_ref for f in ltb_findings] == [
        "제103조의19",
        "제103조의34",
        "제103조의41",
    ]
