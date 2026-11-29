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


def test_differential_1000_cases_match_lean_evaluator() -> None:
    """Run 1,000 deterministic cases (250 per module) against the Lean 4 evaluator."""
    cases = generate_cases(total_cases=1000, seed=20261130)
    assert len(cases) == 1000

    counts = Counter(c.module for c in cases)
    assert dict(counts) == {mod: 250 for mod in MODULES}

    report: DiffReport = run_diff_test(cases=cases)
    assert report.total == 1000
    assert report.matched == 1000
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
