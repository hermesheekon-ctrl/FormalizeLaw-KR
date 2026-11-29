"""Unit and live integration tests for external Korean tax calculator differential auditing."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from formalizelaw_kr.diff_test.external_audit import (
    MismatchCategory,
    classify_amt_mismatch,
    classify_art62_mismatch,
    classify_capgains_pchuri_mismatch,
    classify_capgains_upstage_mismatch,
    classify_settlement_mismatch,
    main as external_audit_main,
    normalize_local_tax,
    run_external_audit,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
UPSTAGE_DIR = REPO_ROOT / ".cache" / "upstage-tax-calc"
PCHURI_DIR = REPO_ROOT / ".cache" / "pchuri-capgains"
HAS_UPSTAGE = UPSTAGE_DIR.is_dir()
HAS_PCHURI = (PCHURI_DIR / "dist" / "calculators" / "base-calculator.js").is_file()


# ---------------------------------------------------------------------------
# Self-contained unit tests (no .cache/ dependency)
# ---------------------------------------------------------------------------


def test_normalize_local_tax() -> None:
    assert normalize_local_tax(110_000) == 100_000
    assert normalize_local_tax(1_100_000) == 1_000_000


def test_classify_settlement_mismatch() -> None:
    cat, _ = classify_settlement_mismatch(992_490, 992_490)
    assert cat == MismatchCategory.EXACT_MATCH

    cat, _ = classify_settlement_mismatch(992_490, 992_497)
    assert cat == MismatchCategory.ROUNDING_DIFFERENCE

    cat, _ = classify_settlement_mismatch(992_490, 1_122_490)
    assert cat == MismatchCategory.GENUINE_BUG


def test_classify_art62_mismatch() -> None:
    cat, _ = classify_art62_mismatch(15_000_000, 30_000_000, 3_000_000, 4_890_000, 4_890_000)
    assert cat == MismatchCategory.EXACT_MATCH

    cat, _ = classify_art62_mismatch(
        21_000_000, 0, 1_500_000, 2_940_000, None, error_msg="other_base < 0"
    )
    assert cat == MismatchCategory.SCOPE_DIFFERENCE

    cat, _ = classify_art62_mismatch(
        30_000_000, 50_000_000, 5_000_000, 10_000_000, None, error_msg="crash"
    )
    assert cat == MismatchCategory.GENUINE_BUG

    cat, _ = classify_art62_mismatch(30_000_000, 50_000_000, 5_000_000, 10_000_000, 9_000_000)
    assert cat == MismatchCategory.GENUINE_BUG


def test_classify_capgains_upstage_mismatch() -> None:
    # Exact match
    cat, _ = classify_capgains_upstage_mismatch(
        1_200_000_000, 500_000_000, 5, 5, True, False, "2025-06-01", 0, 0
    )
    assert cat == MismatchCategory.EXACT_MATCH

    # 1-won vs 10-won truncation
    cat, _ = classify_capgains_upstage_mismatch(
        2_000_000_000, 1_000_000_000, 5, 2, True, False, "2025-06-01", 10_000_000, 10_000_007
    )
    assert cat == MismatchCategory.ROUNDING_DIFFERENCE

    # Single-floor vs double-floor proration rounding
    cat, _ = classify_capgains_upstage_mismatch(
        2_092_931_814, 763_291_334, 7, 7, True, False, "2025-06-01", 73_959_210, 73_959_209
    )
    assert cat == MismatchCategory.ROUNDING_DIFFERENCE

    # Short-term <2yr rate (even when truncate10(7) == 0 == lean_tax)
    cat, _ = classify_capgains_upstage_mismatch(
        500_000_000, 497_499_990, 0, 0, False, False, "2025-06-01", 0, 7
    )
    assert cat == MismatchCategory.SCOPE_DIFFERENCE

    # 1-house <2yr validation error
    cat, _ = classify_capgains_upstage_mismatch(
        1_500_000_000, 800_000_000, 1, 1, True, False, "2025-06-01", 35_793_910, None, error_msg="2년 미만"
    )
    assert cat == MismatchCategory.SCOPE_DIFFERENCE

    # Regulated multi-home (2025 temporary suspension vs 2026 surcharge)
    cat, _ = classify_capgains_upstage_mismatch(
        1_500_000_000, 800_000_000, 15, 0, False, True, "2025-06-01", 257_010_000, 169_060_000
    )
    assert cat == MismatchCategory.SCOPE_DIFFERENCE

    cat, _ = classify_capgains_upstage_mismatch(
        1_500_000_000, 800_000_000, 15, 0, False, True, "2026-06-01", 257_010_000, 396_510_000
    )
    assert cat == MismatchCategory.SCOPE_DIFFERENCE


def test_classify_capgains_pchuri_mismatch() -> None:
    # Wrong Table 1
    cat, _ = classify_capgains_pchuri_mismatch(
        2_000_000_000, 1_000_000_000, 10, 1, True, False, "2025-06-01", 101_060_000, 76_390_000
    )
    assert cat == MismatchCategory.GENUINE_BUG

    # Wrong Table 2 (ignores residenceYears > 2 and caps at 52%)
    cat, _ = classify_capgains_pchuri_mismatch(
        3_000_000_000, 1_000_000_000, 20, 20, True, False, "2025-06-01", 70_310_000, 204_930_000
    )
    assert cat == MismatchCategory.GENUINE_BUG

    # Multi-home flat surcharge bug (post-2026-05-09)
    cat, _ = classify_capgains_pchuri_mismatch(
        1_500_000_000, 800_000_000, 15, 0, False, True, "2026-06-01", 257_010_000, 432_450_000
    )
    assert cat == MismatchCategory.GENUINE_BUG

    # Outdated short-term rate (50%/40% vs 70%/60%)
    cat, _ = classify_capgains_pchuri_mismatch(
        500_000_000, 497_499_990, 0, 0, False, False, "2025-06-01", 0, 5
    )
    assert cat == MismatchCategory.OUTDATED_PARAMETER

    # 1-won truncation only
    cat, _ = classify_capgains_pchuri_mismatch(
        1_795_588_771, 136_751_201, 2, 1, True, False, "2025-06-01", 194_106_180, 194_106_183
    )
    assert cat == MismatchCategory.ROUNDING_DIFFERENCE


def test_classify_amt_mismatch() -> None:
    cat, _ = classify_amt_mismatch("70000000,10000000,0", "70000000,10000000,0")
    assert cat == MismatchCategory.EXACT_MATCH

    cat, _ = classify_amt_mismatch("74143288,46728960,58885391", "74143289,46728959,58885392")
    assert cat == MismatchCategory.GENUINE_BUG


def test_cli_validation_errors(tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as exc:
        external_audit_main([])
    assert exc.value.code == 2

    missing = tmp_path / "does-not-exist"
    with pytest.raises(SystemExit) as exc:
        external_audit_main(["--upstage", str(missing)])
    assert exc.value.code == 2


# ---------------------------------------------------------------------------
# Live integration tests (run when .cache/ external repos are present)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not HAS_UPSTAGE, reason="UpstageAI cache repo not cloned under .cache/")
def test_live_upstage_audit_all_domains() -> None:
    report = run_external_audit(upstage_dir=UPSTAGE_DIR, cases_per_domain=150)
    assert report.upstage_commit is not None
    by_domain = {s.domain: s for s in report.summaries}
    assert set(by_domain) == {
        "SETTLEMENT",
        "ART62",
        "CAPGAINS (2025-06-01)",
        "CAPGAINS (2026-06-01)",
        "AMT",
    }

    s_settle = by_domain["SETTLEMENT"]
    assert s_settle.total == 150
    assert s_settle.normalized_matches == 150
    assert s_settle.counts_by_category[MismatchCategory.GENUINE_BUG] == 0

    s_art62 = by_domain["ART62"]
    assert s_art62.total == 150
    assert s_art62.counts_by_category[MismatchCategory.GENUINE_BUG] == 0
    assert s_art62.counts_by_category[MismatchCategory.SCOPE_DIFFERENCE] > 0

    for cg_dom in ("CAPGAINS (2025-06-01)", "CAPGAINS (2026-06-01)"):
        s_cg = by_domain[cg_dom]
        assert s_cg.total == 150
        assert s_cg.counts_by_category[MismatchCategory.GENUINE_BUG] == 0
        assert s_cg.counts_by_category[MismatchCategory.ROUNDING_DIFFERENCE] > 0
        assert s_cg.counts_by_category[MismatchCategory.SCOPE_DIFFERENCE] > 0

    s_amt = by_domain["AMT"]
    assert s_amt.total == 150
    assert s_amt.counts_by_category[MismatchCategory.GENUINE_BUG] > 0


@pytest.mark.skipif(not HAS_PCHURI, reason="pchuri cache repo not cloned/built under .cache/")
def test_live_pchuri_audit_capgains() -> None:
    report = run_external_audit(pchuri_dir=PCHURI_DIR, cases_per_domain=150)
    assert report.pchuri_commit is not None
    by_domain = {s.domain: s for s in report.summaries}
    assert set(by_domain) == {"CAPGAINS (2025-06-01)", "CAPGAINS (2026-06-01)"}

    for cg_dom in ("CAPGAINS (2025-06-01)", "CAPGAINS (2026-06-01)"):
        s_cg = by_domain[cg_dom]
        assert s_cg.total == 150
        assert s_cg.counts_by_category[MismatchCategory.GENUINE_BUG] >= 50
        assert s_cg.counts_by_category[MismatchCategory.OUTDATED_PARAMETER] > 0
        assert s_cg.counts_by_category[MismatchCategory.ROUNDING_DIFFERENCE] > 0


@pytest.mark.skipif(
    not (HAS_UPSTAGE and HAS_PCHURI),
    reason="External cache repos not cloned/built under .cache/",
)
def test_live_external_audit_cli_json(capsys: pytest.CaptureFixture[str]) -> None:
    rc = external_audit_main(
        [
            "--upstage",
            str(UPSTAGE_DIR),
            "--pchuri",
            str(PCHURI_DIR),
            "--cases",
            "120",
            "--json",
        ]
    )
    assert rc == 0
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert len(data["summaries"]) == 7
    assert all(s["total"] == 120 for s in data["summaries"])
