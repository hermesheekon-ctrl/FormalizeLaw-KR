"""Tests for Python <-> Lean 4 differential testing harness."""

from __future__ import annotations

import subprocess
from collections import Counter
from pathlib import Path

import pytest

from formalizelaw_kr.diff_test import (
    DiffReport,
    generate_cases,
    reference,
    resolve_lean_command,
    run_diff_test,
)
from formalizelaw_kr.diff_test.harness import MODULES, main as harness_main


def test_differential_2000_cases_match_lean_evaluator() -> None:
    """Run 2,000 deterministic cases evenly across all 14 modules against Lean 4."""
    cases = generate_cases(total_cases=2000, seed=20261130)
    assert len(cases) == 2000

    counts = Counter(c.module for c in cases)
    assert set(counts.keys()) == set(MODULES)
    base, rem = divmod(2000, len(MODULES))
    expected_counts = {
        mod: base + (1 if idx < rem else 0)
        for idx, mod in enumerate(MODULES)
    }
    assert dict(counts) == expected_counts

    report: DiffReport = run_diff_test(cases=cases)
    assert report.total == 2000
    assert report.matched == 2000
    assert report.mismatches == []


def test_bug_injection_omitting_card_deduction_is_caught(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Deliberately omitting credit card deduction in Python must be caught by Lean."""
    orig_settlement = reference.compute_year_end_settlement

    def bugged_settlement(
        gross_salary: int,
        num_personal_exemptions: int,
        social_insurance_deduction: int,
        credit_card: int,
        debit_and_cash: int,
        culture_sports: int,
        traditional_market: int,
        public_transit: int,
        num_children: int,
    ) -> int:
        # Bug: ignore all card spending deductions
        return orig_settlement(
            gross_salary=gross_salary,
            num_personal_exemptions=num_personal_exemptions,
            social_insurance_deduction=social_insurance_deduction,
            credit_card=0,
            debit_and_cash=0,
            culture_sports=0,
            traditional_market=0,
            public_transit=0,
            num_children=num_children,
        )

    monkeypatch.setattr(reference, "compute_year_end_settlement", bugged_settlement)
    report = run_diff_test(total_cases=100, seed=20261130)

    assert report.total == 100
    assert len(report.mismatches) > 0
    assert report.matched + len(report.mismatches) == report.total
    assert all(m.module == "SETTLEMENT" for m in report.mismatches)
    assert harness_main(["--cases", "40"]) == 1


def test_bug_injection_dropping_12eok_threshold_is_caught(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Deliberately dropping the 12억 threshold in CapGains must be caught by Lean."""
    orig_capgains = reference.compute_capital_gains_tax

    def bugged_capgains(
        sale_price: int,
        acquisition_and_expenses: int,
        holding_years: int,
        residence_years: int,
        is_one_house_exempt: bool,
        is_regulated_multi_home: bool,
    ) -> int:
        # Bug: drop 1세대 1주택 12억 비과세·안분 분기
        return orig_capgains(
            sale_price=sale_price,
            acquisition_and_expenses=acquisition_and_expenses,
            holding_years=holding_years,
            residence_years=residence_years,
            is_one_house_exempt=False,
            is_regulated_multi_home=is_regulated_multi_home,
        )

    monkeypatch.setattr(reference, "compute_capital_gains_tax", bugged_capgains)
    report = run_diff_test(total_cases=100, seed=20261130)

    assert report.total == 100
    assert len(report.mismatches) > 0
    assert any(m.module == "CAPGAINS" for m in report.mismatches)


def test_bug_injection_new_modules_are_caught(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Deliberate bugs in newly formalized modules (CIT, CRET, PENALTY, CAPMKTS) are caught."""
    orig_cit = reference.compute_cit
    orig_cret = reference.compute_cret_tax
    orig_penalty = reference.compute_net_penalty
    orig_tender = reference.requires_mandatory_tender_offer

    def bugged_cit(income: int, loss_carryforward: int, is_sme: bool) -> reference.CitResult:
        # Bug: treat all corporations as SMEs (100% loss carryforward limit)
        return orig_cit(income=income, loss_carryforward=loss_carryforward, is_sme=True)

    def bugged_cret(
        official_price: int,
        is_single_home: bool,
        fmv_ratio_pct: int,
        is_3_or_more: bool,
        age: int,
        hold_yrs: int,
        prior_tax: int,
    ) -> int:
        # Bug: omit 150% burden cap
        return orig_cret(
            official_price=official_price,
            is_single_home=is_single_home,
            fmv_ratio_pct=fmv_ratio_pct,
            is_3_or_more=is_3_or_more,
            age=age,
            hold_yrs=hold_yrs,
            prior_tax=0,
        )

    def bugged_penalty(
        unreported_tax: int,
        is_non_filing: bool,
        is_fraud: bool,
        months_late: int,
    ) -> int:
        # Bug: treat fraudulent filings as non-fraudulent
        return orig_penalty(
            unreported_tax=unreported_tax,
            is_non_filing=is_non_filing,
            is_fraud=False,
            months_late=months_late,
        )

    def bugged_tender(off_market: bool, months: int, counterparties: int, bps: int) -> int:
        # Bug: omit on-market exemption
        return orig_tender(off_market=True, months=months, counterparties=counterparties, bps=bps)

    monkeypatch.setattr(reference, "compute_cit", bugged_cit)
    monkeypatch.setattr(reference, "compute_cret_tax", bugged_cret)
    monkeypatch.setattr(reference, "compute_net_penalty", bugged_penalty)
    monkeypatch.setattr(reference, "requires_mandatory_tender_offer", bugged_tender)

    report = run_diff_test(total_cases=280, seed=20261130)
    mismatched_modules = {m.module for m in report.mismatches}
    assert {"CIT", "CRET", "PENALTY", "CAPMKTS_TENDER"}.issubset(mismatched_modules)


def test_lean_batch_rejects_malformed_input() -> None:
    """Lean --batch evaluator must exit non-zero with a stderr error on malformed lines."""
    cmd, cwd, env = resolve_lean_command()
    proc = subprocess.run(
        cmd,
        input="CAPGAINS 1000 500 3 2 invalid_bool 0\n",
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0
    assert "Error on line 1" in proc.stderr
    assert Path(cmd[0]).name in {"formalizelaw-kr-eval", "lake"}
