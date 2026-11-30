"""Unit and integration tests for the formalizelaw_kr.linter package."""

from __future__ import annotations

import datetime
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

from formalizelaw_kr.linter import (
    check_broken_junyong,
    check_dead_references,
    check_drafting_typos,
    check_duplicate_designations,
    check_expired_sunset_refs,
    check_unclosed_parens,
    extract_junyong_substitutions,
    fetch_statute_xml,
    generate_lean_certificate,
    lint_statute,
    normalize_article_key,
    parse_statute_file,
    parse_statute_xml,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = REPO_ROOT / "data" / "fixtures"
SAMPLE_XML = FIXTURES_DIR / "sample_tax_statute.xml"
CLEAN_XML = FIXTURES_DIR / "clean_tax_statute.xml"
LEAN_DIR = REPO_ROOT / "lean"
SAMPLE_CERT_LEAN = LEAN_DIR / "FormalizeLawKR" / "Linter" / "SampleCert.lean"


def _lean_env() -> dict[str, str]:
    env = dict(os.environ)
    elan_bin = Path.home() / ".elan" / "bin"
    if elan_bin.is_dir():
        env["PATH"] = f"{elan_bin}:{env.get('PATH', '')}"
    return env


def _wrap_xml(articles_xml: str, name: str = "테스트세법") -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<법령>"
        "<기본정보>"
        f"<법령명_한글>{name}</법령명_한글>"
        "<시행일자>20260101</시행일자>"
        "<법종구분>법률</법종구분>"
        "</기본정보>"
        f"<조문>{articles_xml}</조문>"
        "</법령>"
    )


def test_normalize_article_key() -> None:
    assert normalize_article_key("12") == "제12조"
    assert normalize_article_key("0012") == "제12조"
    assert normalize_article_key("12", "2") == "제12조의2"
    assert normalize_article_key("12", "0") == "제12조"
    assert normalize_article_key("제12조의3") == "제12조의3"


def test_parse_sample_and_clean_statutes() -> None:
    sample = parse_statute_file(SAMPLE_XML)
    assert sample.name == "조세특례제한법(샘플 발췌)"
    assert sample.effective_date == "20260101"
    assert sample.effective_date_yyyymmdd() == 20260101
    assert sample.law_type == "법률"
    assert len(sample.articles) == 11
    assert len(sample.addenda) == 1
    assert sample.addenda[0].promulgation_number == "제20100호"

    art2 = sample.articles[1]
    assert art2.key == "제2조"
    assert len(art2.paragraphs) == 2
    assert art2.paragraphs[0].normalized_number == "1"
    assert len(art2.paragraphs[0].subparagraphs) == 2
    assert art2.paragraphs[0].subparagraphs[0].normalized_number == "1"
    assert len(art2.paragraphs[0].subparagraphs[0].items) == 2
    assert art2.paragraphs[0].subparagraphs[0].items[0].normalized_number == "가"

    art4 = sample.articles[3]
    assert art4.key == "제4조"
    assert art4.is_repealed is True

    clean = parse_statute_file(CLEAN_XML)
    assert clean.name == "소득세법(정상 샘플 발췌)"
    assert clean.articles[2].key == "제2조의2"
    assert clean.articles[2].branch_number == "2"


def test_fetch_statute_xml_builds_expected_url() -> None:
    fake_xml = _wrap_xml("<조문단위><조문번호>1</조문번호><조문내용>제1조(목적) 목적.</조문내용></조문단위>")
    fake_resp = mock.MagicMock()
    fake_resp.read.return_value = fake_xml.encode("utf-8")
    fake_resp.__enter__.return_value = fake_resp
    fake_resp.__exit__.return_value = False

    with mock.patch("urllib.request.urlopen", return_value=fake_resp) as mocked:
        result = fetch_statute_xml(mst="261234", oc="test_oc")

    assert result == fake_xml
    called_url = mocked.call_args.args[0]
    assert "https://www.law.go.kr/DRF/lawService.do?" in called_url
    assert "OC=test_oc" in called_url
    assert "target=law" in called_url
    assert "MST=261234" in called_url
    assert "type=XML" in called_url

    with pytest.raises(ValueError):
        fetch_statute_xml(mst="", oc="test_oc")
    with pytest.raises(ValueError):
        fetch_statute_xml(mst="123", oc="")


def test_clean_statute_has_zero_findings() -> None:
    statute = parse_statute_file(CLEAN_XML)
    findings = lint_statute(statute, reference_date=datetime.date(2026, 11, 30))
    assert findings == []


def test_sample_statute_has_all_five_findings() -> None:
    statute = parse_statute_file(SAMPLE_XML)
    findings = lint_statute(statute, reference_date=datetime.date(2026, 11, 30))
    codes = [f.code for f in findings]
    assert codes == [
        "DEAD_REFERENCE",
        "UNCLOSED_PAREN",
        "DUPLICATE_DESIGNATION",
        "EXPIRED_SUNSET_REF",
        "BROKEN_JUNYONG",
    ]

    # Before the 2025-12-31 sunset deadline, EXPIRED_SUNSET_REF should not trigger.
    earlier_findings = lint_statute(statute, reference_date=datetime.date(2025, 12, 31))
    assert [f.code for f in earlier_findings] == [
        "DEAD_REFERENCE",
        "UNCLOSED_PAREN",
        "DUPLICATE_DESIGNATION",
        "BROKEN_JUNYONG",
    ]


def test_dead_reference_subunits_and_external_filtering() -> None:
    xml = _wrap_xml(
        """
        <조문단위>
          <조문번호>1</조문번호>
          <조문내용>제1조(정의) 다음 각 호와 같다.</조문내용>
          <항>
            <항번호>①</항번호>
            <항내용>정의는 다음과 같다.</항내용>
            <호><호번호>1.</호번호><호내용>거주자</호내용></호>
          </항>
        </조문단위>
        <조문단위>
          <조문번호>2</조문번호>
          <조문내용>제2조(적용) 「소득세법」 제99조 및 법인세법 제88조는 무시하고, 제1조제2항 및 제1조제1항제9호와 이 법 제77조를 적용한다.</조문내용>
        </조문단위>
        """
    )
    statute = parse_statute_xml(xml)
    findings = check_dead_references(statute)
    targets = [f.target_ref for f in findings]
    assert targets == ["제1조제2항", "제1조제1항제9호", "제77조"]


def test_unclosed_paren_variants() -> None:
    xml = _wrap_xml(
        """
        <조문단위>
          <조문번호>1</조문번호>
          <조문내용>제1조(정상) 「법률」 제1조[별표 1]는 정상이다.</조문내용>
        </조문단위>
        <조문단위>
          <조문번호>2</조문번호>
          <조문내용>제2조(오류1) 「소득세법 에 따른다.</조문내용>
        </조문단위>
        <조문단위>
          <조문번호>3</조문번호>
          <조문내용>제3조(오류2) [별표 1)에 따른다.</조문내용>
        </조문단위>
        <조문단위>
          <조문번호>4</조문번호>
          <조문내용>제4조(오류3) 과세표준)을 계산한다.</조문내용>
        </조문단위>
        """
    )
    statute = parse_statute_xml(xml)
    findings = check_unclosed_parens(statute)
    assert [f.location for f in findings] == ["제2조", "제3조", "제4조"]


def test_duplicate_paragraph_and_subparagraph_designations() -> None:
    xml = _wrap_xml(
        """
        <조문단위>
          <조문번호>1</조문번호>
          <조문내용>제1조(중복항호)</조문내용>
          <항>
            <항번호>①</항번호>
            <항내용>첫째 항</항내용>
            <호><호번호>1.</호번호><호내용>첫째 호</호내용></호>
            <호><호번호>1.</호번호><호내용>중복 호</호내용></호>
          </항>
          <항>
            <항번호>①</항번호>
            <항내용>중복 항</항내용>
          </항>
        </조문단위>
        """
    )
    statute = parse_statute_xml(xml)
    findings = check_duplicate_designations(statute)
    assert [f.target_ref for f in findings] == ["제1조제1항제1호", "제1조제1항"]


def test_expired_sunset_boundary() -> None:
    xml = _wrap_xml(
        """
        <조문단위>
          <조문번호>1</조문번호>
          <조문내용>제1조(특례) 2026년 6월 30일까지 적용한다.</조문내용>
        </조문단위>
        <조문단위>
          <조문번호>2</조문번호>
          <조문내용>제2조(적용) 제1조에 따라 감면한다.</조문내용>
        </조문단위>
        """
    )
    statute = parse_statute_xml(xml)
    assert check_expired_sunset_refs(statute, datetime.date(2026, 6, 30)) == []
    expired = check_expired_sunset_refs(statute, datetime.date(2026, 7, 1))
    assert len(expired) == 1
    assert expired[0].target_ref == "제1조"


def test_extract_junyong_substitutions_and_broken_junyong() -> None:
    text = (
        '제12조의2를 준용한다. 이 경우 "거주자"는 "내국법인"으로, '
        '"사업연도"는 "과세기간"으로 본다.'
    )
    subs = extract_junyong_substitutions(text)
    assert subs == [("거주자", "내국법인"), ("사업연도", "과세기간")]

    single = extract_junyong_substitutions('“갑”은 “을”로 본다.')
    assert single == [("갑", "을")]

    xml = _wrap_xml(
        """
        <조문단위>
          <조문번호>1</조문번호>
          <조문내용>제1조(준용) 제99조의2를 준용한다. 이 경우 "갑"은 "을"로 본다.</조문내용>
        </조문단위>
        """
    )
    statute = parse_statute_xml(xml)
    findings = check_broken_junyong(statute)
    assert len(findings) == 1
    assert findings[0].target_ref == "제99조의2"
    assert findings[0].detail["substitutions"] == [("갑", "을")]


def test_cli_json_and_emit_lean(tmp_path: Path) -> None:
    emitted_lean = tmp_path / "GeneratedCert.lean"
    env = _lean_env()
    env["PYTHONPATH"] = str(REPO_ROOT / "python")

    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "formalizelaw_kr.linter.cli",
            "--xml",
            str(SAMPLE_XML),
            "--ref-date",
            "2026-11-30",
            "--emit-lean",
            str(emitted_lean),
            "--module-name",
            "FormalizeLawKR.Linter.TestCert",
            "--json",
        ],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(proc.stdout)
    assert payload["finding_count"] == 5
    assert payload["reference_date"] == "2026-11-30"
    assert len(payload["findings"]) == 5
    assert emitted_lean.is_file()

    lean_text = emitted_lean.read_text(encoding="utf-8")
    assert "sorry" not in lean_text
    assert "admit" not in lean_text
    assert "axiom" not in lean_text
    assert "theorem cert_0" in lean_text
    assert "theorem cert_4" in lean_text

    # Also verify Lean compiles the emitted certificate via lake env lean if installed.
    lean_exe = shutil.which("lean", path=env.get("PATH"))
    lake_exe = shutil.which("lake", path=env.get("PATH"))
    if lean_exe and lake_exe:
        compile_proc = subprocess.run(
            [lake_exe, "env", "lean", str(emitted_lean)],
            cwd=str(LEAN_DIR),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert compile_proc.returncode == 0, (
            f"Lean check failed:\n{compile_proc.stdout}\n{compile_proc.stderr}"
        )


def test_clean_certificate_generation_compiles() -> None:
    statute = parse_statute_file(CLEAN_XML)
    findings = lint_statute(statute, reference_date=datetime.date(2026, 11, 30))
    assert findings == []

    cert_text = generate_lean_certificate(
        statute=statute,
        findings=findings,
        reference_date=datetime.date(2026, 11, 30),
        module_name="FormalizeLawKR.Linter.CleanCert",
    )
    assert "theorem clean_no_duplicate_articles" in cert_text
    assert "sorry" not in cert_text

    sample_cert_text = SAMPLE_CERT_LEAN.read_text(encoding="utf-8")
    assert "sorry" not in sample_cert_text
    assert "theorem cert_0" in sample_cert_text
    assert "theorem cert_4" in sample_cert_text

    env = _lean_env()
    lake_exe = shutil.which("lake", path=env.get("PATH"))
    if lake_exe:
        compile_proc = subprocess.run(
            [lake_exe, "env", "lean", "--stdin"],
            input=cert_text,
            cwd=str(LEAN_DIR),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert compile_proc.returncode == 0, (
            f"Lean check failed:\n{compile_proc.stdout}\n{compile_proc.stderr}"
        )


def test_drafting_typo_patterns_and_zero_false_dead_ref() -> None:
    xml = _wrap_xml(
        """
        <조문단위>
          <조문번호>1</조문번호>
          <조문내용>제1조(목적) 목적.</조문내용>
        </조문단위>
        <조문단위>
          <조문번호>9</조문번호>
          <조문내용>제9조(사후적용) 「관세법」 제87조에 따라 품목분류가 변경되어 같은 제38조의3제1항 전단에 따라 수정신고한다.</조문내용>
        </조문단위>
        <조문단위>
          <조문번호>96</조문번호>
          <조문내용>제96조(결정) 「지방세법」 제91조, 제103조, 103조의19, 103조의34, 103조의41 및 제103조의47에 따른 과세표준과 제1조부터 1조까지가 아닌 1조합원입주권과 제1조를 본다.</조문내용>
        </조문단위>
        """
    )
    statute = parse_statute_xml(xml)
    dead = check_dead_references(statute)
    assert dead == []

    typos = check_drafting_typos(statute)
    assert [(t.code, t.location, t.target_ref, t.detail["pattern"]) for t in typos] == [
        ("DRAFTING_TYPO", "제9조", "제38조의3제1항", "missing_law_word"),
        ("DRAFTING_TYPO", "제96조", "제103조의19", "missing_article_prefix"),
        ("DRAFTING_TYPO", "제96조", "제103조의34", "missing_article_prefix"),
        ("DRAFTING_TYPO", "제96조", "제103조의41", "missing_article_prefix"),
        ("DRAFTING_TYPO", "제96조", "제1조", "missing_article_prefix"),
    ]
    assert typos[0].detail["suggested"] == "같은 법 제38조의3제1항"

    # Lean certificate generation skips stylistic DRAFTING_TYPO warnings without raising.
    cert_text = generate_lean_certificate(
        statute=statute,
        findings=lint_statute(statute, reference_date=datetime.date(2026, 11, 30)),
        reference_date=datetime.date(2026, 11, 30),
        module_name="FormalizeLawKR.Linter.DraftingTypoTestCert",
    )
    assert "theorem clean_no_duplicate_articles" in cert_text
    assert "sorry" not in cert_text
