"""Differential testing harness comparing Python reference models vs Lean 4 evaluator."""

from __future__ import annotations

import argparse
import os
import random
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from formalizelaw_kr.diff_test import reference

MODULES = (
    "SETTLEMENT",
    "ART62",
    "CAPGAINS",
    "AMT",
    "MIXEDUSE",
    "INHERITANCE",
    "VAT_COMMON",
    "VAT_SIMPLE",
    "CIT",
    "CRET",
    "PENALTY",
    "THINCAP",
    "CAPMKTS_5PCT",
    "CAPMKTS_TENDER",
)


@dataclass(frozen=True)
class DiffCase:
    """Single differential test case for one formalized tax module."""

    module: str
    input_line: str
    args: tuple[Any, ...]


@dataclass(frozen=True)
class Mismatch:
    """Single mismatch between Python reference output and Lean 4 output."""

    case_index: int
    module: str
    input_line: str
    expected: str
    actual: str


@dataclass(frozen=True)
class DiffReport:
    """Summary report from running differential tests."""

    total: int
    matched: int
    mismatches: list[Mismatch]


def _default_repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _lean_env() -> dict[str, str]:
    env = dict(os.environ)
    elan_bin = Path.home() / ".elan" / "bin"
    if elan_bin.is_dir():
        env["PATH"] = f"{elan_bin}:{env.get('PATH', '')}"
    return env


def resolve_lean_command(lean_dir: Path | None = None) -> tuple[list[str], Path, dict[str, str]]:
    """Locate the compiled Lean binary, falling back to `lake exe`."""
    resolved_lean_dir = lean_dir or (_default_repo_root() / "lean")
    env = _lean_env()
    binary = resolved_lean_dir / ".lake" / "build" / "bin" / "formalizelaw-kr-eval"
    if binary.is_file() and os.access(binary, os.X_OK):
        return [str(binary), "--batch"], resolved_lean_dir, env

    lake_exe = shutil.which("lake", path=env.get("PATH"))
    if lake_exe is None:
        raise FileNotFoundError(
            f"Neither '{binary}' nor 'lake' executable was found in PATH."
        )
    return [lake_exe, "exe", "--quiet", "formalizelaw-kr-eval", "--batch"], resolved_lean_dir, env


def _settlement_case(
    gross: int,
    exemptions: int,
    social_ins: int,
    credit: int,
    debit: int,
    culture: int,
    market: int,
    transit: int,
    children: int,
) -> DiffCase:
    line = (
        f"SETTLEMENT {gross} {exemptions} {social_ins} "
        f"{credit} {debit} {culture} {market} {transit} {children}"
    )
    return DiffCase(
        module="SETTLEMENT",
        input_line=line,
        args=(gross, exemptions, social_ins, credit, debit, culture, market, transit, children),
    )


def _art62_case(financial: int, other: int, deductions: int) -> DiffCase:
    return DiffCase(
        module="ART62",
        input_line=f"ART62 {financial} {other} {deductions}",
        args=(financial, other, deductions),
    )


def _capgains_case(
    sale: int,
    acq: int,
    hold_yrs: int,
    res_yrs: int,
    one_house: bool,
    reg_multi: bool,
) -> DiffCase:
    one_h = 1 if one_house else 0
    reg_m = 1 if reg_multi else 0
    return DiffCase(
        module="CAPGAINS",
        input_line=f"CAPGAINS {sale} {acq} {hold_yrs} {res_yrs} {one_h} {reg_m}",
        args=(sale, acq, hold_yrs, res_yrs, one_house, reg_multi),
    )


def _amt_case(tax_before: int, amt_floor: int, credit: int) -> DiffCase:
    return DiffCase(
        module="AMT",
        input_line=f"AMT {tax_before} {amt_floor} {credit}",
        args=(tax_before, amt_floor, credit),
    )


def _mixeduse_case(
    sale: int,
    acq: int,
    res_area: int,
    comm_area: int,
    one_house: bool,
) -> DiffCase:
    one_h = 1 if one_house else 0
    return DiffCase(
        module="MIXEDUSE",
        input_line=f"MIXEDUSE {sale} {acq} {res_area} {comm_area} {one_h}",
        args=(sale, acq, res_area, comm_area, one_house),
    )


def _inheritance_case(
    net_estate: int,
    prior_gift: int,
    prior_tax: int,
    deductions: int,
) -> DiffCase:
    return DiffCase(
        module="INHERITANCE",
        input_line=f"INHERITANCE {net_estate} {prior_gift} {prior_tax} {deductions}",
        args=(net_estate, prior_gift, prior_tax, deductions),
    )


def _vat_common_case(
    common_input_tax: int,
    taxable_supply: int,
    exempt_supply: int,
) -> DiffCase:
    return DiffCase(
        module="VAT_COMMON",
        input_line=f"VAT_COMMON {common_input_tax} {taxable_supply} {exempt_supply}",
        args=(common_input_tax, taxable_supply, exempt_supply),
    )


def _vat_simple_case(annual_supply: int, va_rate_pct: int) -> DiffCase:
    return DiffCase(
        module="VAT_SIMPLE",
        input_line=f"VAT_SIMPLE {annual_supply} {va_rate_pct}",
        args=(annual_supply, va_rate_pct),
    )


def _cit_case(income: int, loss_carryforward: int, is_sme: bool) -> DiffCase:
    sme = 1 if is_sme else 0
    return DiffCase(
        module="CIT",
        input_line=f"CIT {income} {loss_carryforward} {sme}",
        args=(income, loss_carryforward, is_sme),
    )


def _cret_case(
    official_price: int,
    is_single_home: bool,
    fmv_ratio_pct: int,
    is_3_or_more: bool,
    age: int,
    hold_yrs: int,
    prior_tax: int,
) -> DiffCase:
    single = 1 if is_single_home else 0
    three_plus = 1 if is_3_or_more else 0
    return DiffCase(
        module="CRET",
        input_line=(
            f"CRET {official_price} {single} {fmv_ratio_pct} "
            f"{three_plus} {age} {hold_yrs} {prior_tax}"
        ),
        args=(
            official_price,
            is_single_home,
            fmv_ratio_pct,
            is_3_or_more,
            age,
            hold_yrs,
            prior_tax,
        ),
    )


def _penalty_case(
    unreported_tax: int,
    is_non_filing: bool,
    is_fraud: bool,
    months_late: int,
) -> DiffCase:
    nf = 1 if is_non_filing else 0
    fr = 1 if is_fraud else 0
    return DiffCase(
        module="PENALTY",
        input_line=f"PENALTY {unreported_tax} {nf} {fr} {months_late}",
        args=(unreported_tax, is_non_filing, is_fraud, months_late),
    )


def _thincap_case(
    total_interest: int,
    debt: int,
    equity: int,
    is_financial: bool,
) -> DiffCase:
    fin = 1 if is_financial else 0
    return DiffCase(
        module="THINCAP",
        input_line=f"THINCAP {total_interest} {debt} {equity} {fin}",
        args=(total_interest, debt, equity, is_financial),
    )


def _capmkts_5pct_case(holding_bps: int) -> DiffCase:
    return DiffCase(
        module="CAPMKTS_5PCT",
        input_line=f"CAPMKTS_5PCT {holding_bps}",
        args=(holding_bps,),
    )


def _capmkts_tender_case(
    off_market: bool,
    months: int,
    counterparties: int,
    bps: int,
) -> DiffCase:
    om = 1 if off_market else 0
    return DiffCase(
        module="CAPMKTS_TENDER",
        input_line=f"CAPMKTS_TENDER {om} {months} {counterparties} {bps}",
        args=(off_market, months, counterparties, bps),
    )


def _curated_settlement_cases() -> list[DiffCase]:
    return [
        # Worked examples from Settlement.lean
        _settlement_case(24_000_000, 1, 2_160_000, 4_000_000, 2_000_000, 0, 0, 0, 0),
        _settlement_case(60_000_000, 3, 5_400_000, 15_000_000, 8_000_000, 1_000_000, 0, 0, 1),
        _settlement_case(150_000_000, 4, 10_000_000, 50_000_000, 10_000_000, 5_000_000, 2_000_000, 1_000_000, 2),
        _settlement_case(50_000_000, 5, 4_500_020, 22_500_000, 5_000_000, 5_000_000, 5_000_000, 2_500_000, 3),
        # Boundary / cliff cases
        _settlement_case(0, 1, 0, 0, 0, 0, 0, 0, 0),
        _settlement_case(5_000_000, 1, 450_000, 1_250_000, 0, 0, 0, 0, 0),
        _settlement_case(15_000_000, 2, 1_000_000, 3_750_000, 1, 0, 0, 0, 1),
        _settlement_case(33_000_000, 1, 3_000_000, 8_250_000, 3_000_000, 1_500_000, 500_000, 500_000, 0),
        _settlement_case(70_000_000, 2, 6_000_000, 10_000_000, 10_000_000, 5_000_000, 3_000_000, 2_000_000, 2),
        _settlement_case(70_000_001, 2, 6_000_000, 10_000_000, 10_000_000, 5_000_000, 3_000_000, 2_000_000, 2),
        _settlement_case(100_000_000, 1, 8_000_000, 40_000_000, 0, 2_000_000, 1_000_000, 1_000_000, 4),
        _settlement_case(120_000_000, 1, 9_000_000, 30_000_000, 5_000_000, 0, 2_000_000, 2_000_000, 0),
        _settlement_case(1_200_000_000, 2, 20_000_000, 100_000_000, 50_000_000, 10_000_000, 10_000_000, 10_000_000, 3),
        # Saturating deductions & credits (tax = 0)
        _settlement_case(10_000_000, 10, 5_000_000, 0, 0, 0, 0, 0, 5),
        _settlement_case(30_000_000, 1, 2_000_000, 0, 0, 0, 0, 0, 10),
    ]


def _curated_art62_cases() -> list[DiffCase]:
    return [
        # Worked examples from Art62.lean
        _art62_case(15_000_000, 30_000_000, 3_000_000),
        _art62_case(21_000_000, 0, 1_500_000),
        _art62_case(100_000_000, 50_000_000, 5_000_000),
        # Threshold and saturation boundaries
        _art62_case(0, 0, 0),
        _art62_case(20_000_000, 0, 0),
        _art62_case(20_000_001, 0, 0),
        _art62_case(20_000_000, 50_000_000, 10_000_000),
        _art62_case(20_000_001, 50_000_000, 10_000_000),
        _art62_case(25_000_000, 10_000_000, 30_000_000),
        _art62_case(1_500_000_000, 200_000_000, 20_000_000),
    ]


def _curated_capgains_cases() -> list[DiffCase]:
    return [
        # Residence 2-year cliff witness from HighValueHome.lean
        _capgains_case(2_000_000_000, 1_000_000_000, 10, 1, True, False),
        _capgains_case(2_000_000_000, 1_000_000_000, 10, 2, True, False),
        # 12억 threshold cliff
        _capgains_case(1_200_000_000, 500_000_000, 5, 5, True, False),
        _capgains_case(1_200_000_001, 500_000_000, 5, 5, True, False),
        # Loss / break-even / basic deduction edge cases
        _capgains_case(800_000_000, 900_000_000, 5, 5, False, False),
        _capgains_case(500_000_000, 497_500_000, 0, 0, False, False),
        _capgains_case(500_000_000, 497_499_990, 0, 0, False, False),
        # Holding/residence caps & regulated multi-home 0% LTCD
        _capgains_case(3_000_000_000, 1_000_000_000, 20, 20, True, False),
        _capgains_case(1_500_000_000, 800_000_000, 15, 0, False, True),
        _capgains_case(1_500_000_000, 800_000_000, 15, 0, False, False),
        _capgains_case(1_500_000_000, 800_000_000, 2, 2, True, False),
    ]


def _curated_amt_cases() -> list[DiffCase]:
    return [
        # Worked example from MinimumTax.lean
        _amt_case(100_000_000, 70_000_000, 10_000_000),
        # Boundary cases
        _amt_case(0, 0, 0),
        _amt_case(50_000_000, 50_000_000, 10_000_000),
        _amt_case(40_000_000, 50_000_000, 10_000_000),
        _amt_case(100_000_000, 70_000_000, 30_000_000),
        _amt_case(100_000_000, 70_000_000, 30_000_001),
        _amt_case(100_000_000, 0, 150_000_000),
        _amt_case(500_000_000, 350_000_000, 0),
    ]


def _curated_mixeduse_cases() -> list[DiffCase]:
    return [
        # Cliff witnesses from MultiHomeAndMixedUse.lean
        _mixeduse_case(1_200_000_000, 600_000_000, 60, 40, True),
        _mixeduse_case(1_210_000_000, 600_000_000, 60, 40, True),
        # Equal / commercial-majority areas below 12억 (only commercial taxed)
        _mixeduse_case(1_000_000_000, 500_000_000, 50, 50, True),
        _mixeduse_case(1_000_000_000, 500_000_000, 40, 60, True),
        # High-value residential portion exceeding 12억 + commercial taxed
        _mixeduse_case(2_500_000_000, 1_000_000_000, 70, 30, True),
        # Not one-house exempt / zero area / loss
        _mixeduse_case(1_000_000_000, 600_000_000, 70, 30, False),
        _mixeduse_case(1_000_000_000, 500_000_000, 0, 0, True),
        _mixeduse_case(800_000_000, 900_000_000, 60, 40, False),
    ]


def _curated_inheritance_cases() -> list[DiffCase]:
    return [
        # Worked examples from GiftAggregation.lean
        _inheritance_case(800_000_000, 0, 0, 500_000_000),
        _inheritance_case(800_000_000, 300_000_000, 40_000_000, 500_000_000),
        # Bracket cliffs & saturation boundaries
        _inheritance_case(0, 0, 0, 0),
        _inheritance_case(100_000_000, 0, 0, 0),
        _inheritance_case(500_000_000, 0, 0, 0),
        _inheritance_case(1_000_000_000, 0, 0, 0),
        _inheritance_case(3_000_000_000, 0, 0, 0),
        _inheritance_case(500_000_000, 500_000_000, 500_000_000, 500_000_000),
        _inheritance_case(300_000_000, 100_000_000, 10_000_000, 500_000_000),
    ]


def _curated_vat_common_cases() -> list[DiffCase]:
    return [
        # 5% cliff witnesses from MixedSupplyAndSimplified.lean
        _vat_common_case(4_000_000, 950_000_001, 49_999_999),
        _vat_common_case(4_000_000, 950_000_000, 50_000_000),
        # 5,000,000 KRW threshold & 50,000 KRW de minimis boundaries
        _vat_common_case(4_999_999, 960_000_000, 40_000_000),
        _vat_common_case(5_000_000, 960_000_000, 40_000_000),
        _vat_common_case(49_999, 500_000_000, 500_000_000),
        _vat_common_case(50_000, 500_000_000, 500_000_000),
        # Zero total supply & 100% exempt supply
        _vat_common_case(1_000_000, 0, 0),
        _vat_common_case(1_000_000, 0, 100_000_000),
    ]


def _curated_vat_simple_cases() -> list[DiffCase]:
    return [
        # 48M cliff witnesses from MixedSupplyAndSimplified.lean
        _vat_simple_case(47_999_999, 30),
        _vat_simple_case(48_000_000, 30),
        _vat_simple_case(0, 15),
        _vat_simple_case(48_000_005, 15),
        _vat_simple_case(80_000_000, 20),
        _vat_simple_case(104_000_000, 40),
    ]


def _curated_cit_cases() -> list[DiffCase]:
    return [
        # SME vs non-SME witness from RatesAndLossCarryforward.lean
        _cit_case(1_000_000_000, 1_000_000_000, True),
        _cit_case(1_000_000_000, 1_000_000_000, False),
        # Zero & all 4 bracket boundaries (2억 / 200억 / 3,000억)
        _cit_case(0, 0, True),
        _cit_case(200_000_000, 0, False),
        _cit_case(200_000_001, 0, False),
        _cit_case(20_000_000_000, 0, False),
        _cit_case(20_000_000_001, 0, False),
        _cit_case(300_000_000_000, 0, False),
        _cit_case(300_000_000_001, 0, False),
    ]


def _curated_cret_cases() -> list[DiffCase]:
    return [
        # 15억 single vs general witness from ComprehensiveRealEstate.lean
        _cret_case(1_500_000_000, True, 60, False, 40, 3, 0),
        _cret_case(1_500_000_000, False, 60, False, 40, 3, 0),
        # Basic deduction boundaries
        _cret_case(1_200_000_000, True, 60, False, 65, 10, 0),
        _cret_case(900_000_000, False, 60, False, 65, 10, 0),
        # 80% combined credit cap (40% + 50% = 90% -> 80%)
        _cret_case(3_000_000_000, True, 60, False, 70, 15, 0),
        # 3+ homes vs 2 or less & 150% burden cap
        _cret_case(5_000_000_000, False, 60, True, 50, 5, 0),
        _cret_case(5_000_000_000, False, 60, True, 50, 5, 1_000_000),
        _cret_case(20_000_000_000, False, 100, True, 50, 5, 0),
    ]


def _curated_penalty_cases() -> list[DiffCase]:
    return [
        # Witness from Penalties.lean
        _penalty_case(10_000_000, False, False, 1),
        _penalty_case(10_000_000, False, True, 1),
        _penalty_case(10_000_000, True, True, 1),
        # Amended return step boundaries
        _penalty_case(10_000_000, False, False, 3),
        _penalty_case(10_000_000, False, False, 6),
        _penalty_case(10_000_000, False, False, 12),
        _penalty_case(10_000_000, False, False, 18),
        _penalty_case(10_000_000, False, False, 24),
        _penalty_case(10_000_000, False, False, 25),
        # Late filing step boundaries
        _penalty_case(10_000_000, True, False, 1),
        _penalty_case(10_000_000, True, False, 3),
        _penalty_case(10_000_000, True, False, 6),
        _penalty_case(10_000_000, True, False, 7),
        _penalty_case(0, True, False, 2),
    ]


def _curated_thincap_cases() -> list[DiffCase]:
    return [
        # Witness from ThinCap.lean
        _thincap_case(200_000_000, 4_000_000_000, 1_000_000_000, False),
        _thincap_case(200_000_000, 4_000_000_000, 1_000_000_000, True),
        # 2x / 6x cliffs and edge zeros
        _thincap_case(100_000_000, 2_000_000_000, 1_000_000_000, False),
        _thincap_case(100_000_000, 2_000_000_001, 1_000_000_000, False),
        _thincap_case(100_000_000, 6_000_000_000, 1_000_000_000, True),
        _thincap_case(100_000_000, 6_000_000_001, 1_000_000_000, True),
        _thincap_case(100_000_000, 0, 1_000_000_000, False),
        _thincap_case(100_000_000, 1_000_000_000, 0, False),
    ]


def _curated_capmkts_5pct_cases() -> list[DiffCase]:
    return [
        # Cliff witness from DisclosureAndTenderOffer.lean
        _capmkts_5pct_case(499),
        _capmkts_5pct_case(500),
        _capmkts_5pct_case(0),
        _capmkts_5pct_case(100),
        _capmkts_5pct_case(501),
        _capmkts_5pct_case(10_000),
    ]


def _curated_capmkts_tender_cases() -> list[DiffCase]:
    return [
        # Cliff witnesses from DisclosureAndTenderOffer.lean
        _capmkts_tender_case(True, 6, 9, 500),
        _capmkts_tender_case(True, 6, 10, 500),
        # On-exchange / >6 months / <500 bps exclusions
        _capmkts_tender_case(False, 6, 10, 500),
        _capmkts_tender_case(True, 7, 10, 500),
        _capmkts_tender_case(True, 6, 10, 499),
        _capmkts_tender_case(True, 0, 10, 500),
        _capmkts_tender_case(True, 6, 0, 500),
    ]


def _random_settlement_case(rng: random.Random) -> DiffCase:
    gross = rng.choice([0, rng.randint(1_000_000, 250_000_000), rng.randint(250_000_000, 1_500_000_000)])
    exemptions = rng.randint(1, 6)
    children = rng.randint(0, 4)
    social_ins = rng.randint(0, max(1, gross // 8))
    credit = rng.randint(0, max(1, gross))
    debit = rng.randint(0, max(1, gross // 2))
    culture = rng.randint(0, 8_000_000)
    market = rng.randint(0, 8_000_000)
    transit = rng.randint(0, 6_000_000)
    return _settlement_case(gross, exemptions, social_ins, credit, debit, culture, market, transit, children)


def _random_art62_case(rng: random.Random) -> DiffCase:
    financial = rng.choice([
        rng.randint(0, 20_000_000),
        rng.randint(20_000_001, 100_000_000),
        rng.randint(100_000_000, 1_200_000_000),
    ])
    other = rng.randint(0, 400_000_000)
    deductions = rng.randint(0, 30_000_000)
    return _art62_case(financial, other, deductions)


def _random_capgains_case(rng: random.Random) -> DiffCase:
    sale = rng.choice([
        rng.randint(100_000_000, 1_200_000_000),
        rng.randint(1_200_000_001, 4_000_000_000),
    ])
    acq = rng.randint(50_000_000, sale + 200_000_000)
    hold_yrs = rng.randint(0, 22)
    res_yrs = rng.randint(0, hold_yrs)
    one_house = rng.choice([True, False])
    reg_multi = False if one_house else rng.choice([True, False])
    return _capgains_case(sale, acq, hold_yrs, res_yrs, one_house, reg_multi)


def _random_amt_case(rng: random.Random) -> DiffCase:
    tax_before = rng.randint(0, 1_000_000_000)
    amt_floor = rng.randint(0, tax_before + 100_000_000)
    credit = rng.randint(0, tax_before + 100_000_000)
    return _amt_case(tax_before, amt_floor, credit)


def _random_mixeduse_case(rng: random.Random) -> DiffCase:
    sale = rng.choice([
        rng.randint(200_000_000, 1_200_000_000),
        rng.randint(1_200_000_001, 4_000_000_000),
    ])
    acq = rng.randint(100_000_000, sale + 200_000_000)
    res_area = rng.randint(0, 150)
    comm_area = rng.randint(0, 150)
    one_house = rng.choice([True, False])
    return _mixeduse_case(sale, acq, res_area, comm_area, one_house)


def _random_inheritance_case(rng: random.Random) -> DiffCase:
    net_estate = rng.choice([
        rng.randint(0, 500_000_000),
        rng.randint(500_000_001, 2_000_000_000),
        rng.randint(2_000_000_001, 6_000_000_000),
    ])
    prior_gift = rng.randint(0, 2_000_000_000)
    prior_tax = rng.randint(0, 500_000_000)
    deductions = rng.choice([0, 500_000_000, rng.randint(0, 1_500_000_000)])
    return _inheritance_case(net_estate, prior_gift, prior_tax, deductions)


def _random_vat_common_case(rng: random.Random) -> DiffCase:
    common_input = rng.choice([
        rng.randint(0, 49_999),
        rng.randint(50_000, 4_999_999),
        rng.randint(5_000_000, 100_000_000),
    ])
    taxable = rng.choice([0, rng.randint(1_000_000, 1_000_000_000)])
    exempt = rng.choice([
        0,
        rng.randint(1, max(1, taxable // 20)),
        rng.randint(max(1, taxable // 20), 500_000_000),
    ])
    return _vat_common_case(common_input, taxable, exempt)


def _random_vat_simple_case(rng: random.Random) -> DiffCase:
    annual_supply = rng.choice([
        rng.randint(0, 47_999_999),
        rng.randint(48_000_000, 200_000_000),
    ])
    va_rate_pct = rng.choice([10, 15, 20, 25, 30, 35, 40])
    return _vat_simple_case(annual_supply, va_rate_pct)


def _random_cit_case(rng: random.Random) -> DiffCase:
    income = rng.choice([
        rng.randint(0, 200_000_000),
        rng.randint(200_000_001, 20_000_000_000),
        rng.randint(20_000_000_001, 350_000_000_000),
    ])
    loss = rng.randint(0, income + 100_000_000)
    is_sme = rng.choice([True, False])
    return _cit_case(income, loss, is_sme)


def _random_cret_case(rng: random.Random) -> DiffCase:
    official_price = rng.choice([
        rng.randint(500_000_000, 1_500_000_000),
        rng.randint(1_500_000_001, 5_000_000_000),
        rng.randint(5_000_000_001, 20_000_000_000),
    ])
    is_single_home = rng.choice([True, False])
    fmv_ratio_pct = rng.choice([60, 80, 100])
    is_3_or_more = False if is_single_home else rng.choice([True, False])
    age = rng.randint(30, 85)
    hold_yrs = rng.randint(0, 25)
    prior_tax = rng.choice([0, rng.randint(100_000, 100_000_000)])
    return _cret_case(
        official_price,
        is_single_home,
        fmv_ratio_pct,
        is_3_or_more,
        age,
        hold_yrs,
        prior_tax,
    )


def _random_penalty_case(rng: random.Random) -> DiffCase:
    unreported_tax = rng.choice([0, rng.randint(100_000, 500_000_000)])
    is_non_filing = rng.choice([True, False])
    is_fraud = rng.choice([True, False])
    months_late = rng.randint(0, 30)
    return _penalty_case(unreported_tax, is_non_filing, is_fraud, months_late)


def _random_thincap_case(rng: random.Random) -> DiffCase:
    total_interest = rng.randint(0, 500_000_000)
    equity = rng.choice([0, rng.randint(100_000_000, 3_000_000_000)])
    debt = rng.choice([0, rng.randint(100_000_000, 10_000_000_000)])
    is_financial = rng.choice([True, False])
    return _thincap_case(total_interest, debt, equity, is_financial)


def _random_capmkts_5pct_case(rng: random.Random) -> DiffCase:
    holding_bps = rng.choice([
        rng.randint(0, 499),
        rng.randint(480, 520),
        rng.randint(500, 10_000),
    ])
    return _capmkts_5pct_case(holding_bps)


def _random_capmkts_tender_case(rng: random.Random) -> DiffCase:
    off_market = rng.choice([True, False])
    months = rng.randint(0, 12)
    counterparties = rng.randint(0, 20)
    bps = rng.choice([rng.randint(0, 499), rng.randint(480, 520), rng.randint(500, 2000)])
    return _capmkts_tender_case(off_market, months, counterparties, bps)


def generate_cases(total_cases: int = 2000, seed: int = 20261130) -> list[DiffCase]:
    """Generate deterministic boundary + randomized test cases across all 14 modules."""
    if total_cases < 0:
        raise ValueError(f"total_cases must be non-negative, got {total_cases}")

    rng = random.Random(seed)
    base, rem = divmod(total_cases, len(MODULES))
    quotas = {
        mod: base + (1 if idx < rem else 0)
        for idx, mod in enumerate(MODULES)
    }

    curated_builders: dict[str, Callable[[], list[DiffCase]]] = {
        "SETTLEMENT": _curated_settlement_cases,
        "ART62": _curated_art62_cases,
        "CAPGAINS": _curated_capgains_cases,
        "AMT": _curated_amt_cases,
        "MIXEDUSE": _curated_mixeduse_cases,
        "INHERITANCE": _curated_inheritance_cases,
        "VAT_COMMON": _curated_vat_common_cases,
        "VAT_SIMPLE": _curated_vat_simple_cases,
        "CIT": _curated_cit_cases,
        "CRET": _curated_cret_cases,
        "PENALTY": _curated_penalty_cases,
        "THINCAP": _curated_thincap_cases,
        "CAPMKTS_5PCT": _curated_capmkts_5pct_cases,
        "CAPMKTS_TENDER": _curated_capmkts_tender_cases,
    }
    random_builders: dict[str, Callable[[random.Random], DiffCase]] = {
        "SETTLEMENT": _random_settlement_case,
        "ART62": _random_art62_case,
        "CAPGAINS": _random_capgains_case,
        "AMT": _random_amt_case,
        "MIXEDUSE": _random_mixeduse_case,
        "INHERITANCE": _random_inheritance_case,
        "VAT_COMMON": _random_vat_common_case,
        "VAT_SIMPLE": _random_vat_simple_case,
        "CIT": _random_cit_case,
        "CRET": _random_cret_case,
        "PENALTY": _random_penalty_case,
        "THINCAP": _random_thincap_case,
        "CAPMKTS_5PCT": _random_capmkts_5pct_case,
        "CAPMKTS_TENDER": _random_capmkts_tender_case,
    }

    cases: list[DiffCase] = []
    for mod in MODULES:
        quota = quotas[mod]
        curated = curated_builders[mod]()[:quota]
        cases.extend(curated)
        for _ in range(quota - len(curated)):
            cases.append(random_builders[mod](rng))
    return cases


_REFERENCE_SPECS: dict[str, tuple[str, Callable[[Any], str]]] = {
    "SETTLEMENT": ("compute_year_end_settlement", str),
    "ART62": ("art62_tax", str),
    "CAPGAINS": ("compute_capital_gains_tax", str),
    "AMT": ("apply_minimum_tax", lambda res: f"{res[0]},{res[1]},{res[2]}"),
    "MIXEDUSE": ("mixed_use_taxable_gain", str),
    "INHERITANCE": ("compute_inheritance_tax", lambda res: f"{res[0]},{res[1]}"),
    "VAT_COMMON": ("non_deductible_input_tax", str),
    "VAT_SIMPLE": ("simplified_vat_payable", str),
    "CIT": ("compute_cit", lambda res: f"{res[0]},{res[1]}"),
    "CRET": ("compute_cret_tax", str),
    "PENALTY": ("compute_net_penalty", str),
    "THINCAP": ("non_deductible_interest", str),
    "CAPMKTS_5PCT": ("requires_initial_5pct_report", str),
    "CAPMKTS_TENDER": ("requires_mandatory_tender_offer", str),
}


def evaluate_python_case(
    case: DiffCase,
    reference_overrides: Mapping[str, Callable[..., Any]] | None = None,
) -> str:
    """Evaluate a single `DiffCase` using the Python reference implementation."""
    spec = _REFERENCE_SPECS.get(case.module)
    if spec is None:
        raise ValueError(f"Unsupported module: {case.module}")
    attr_name, formatter = spec
    overrides = reference_overrides or {}
    fn = overrides.get(case.module, getattr(reference, attr_name))
    return formatter(fn(*case.args))


def evaluate_lean_batch(
    cases: Sequence[DiffCase],
    lean_dir: Path | None = None,
) -> list[str]:
    """Run all `cases` through the Lean 4 `--batch` evaluator in one subprocess."""
    if not cases:
        return []

    cmd, cwd, env = resolve_lean_command(lean_dir=lean_dir)
    stdin_payload = "\n".join(c.input_line for c in cases) + "\n"
    proc = subprocess.run(
        cmd,
        input=stdin_payload,
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Lean evaluator failed (exit {proc.returncode}):\n"
            f"CMD: {' '.join(cmd)}\n"
            f"STDERR: {proc.stderr.strip()}\n"
            f"STDOUT: {proc.stdout.strip()}"
        )

    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    if len(lines) != len(cases):
        raise RuntimeError(
            f"Lean evaluator line count mismatch: expected {len(cases)}, got {len(lines)}"
        )
    return lines


def run_diff_test(
    total_cases: int = 2000,
    seed: int = 20261130,
    lean_dir: Path | None = None,
    cases: Sequence[DiffCase] | None = None,
    reference_overrides: Mapping[str, Callable[..., Any]] | None = None,
) -> DiffReport:
    """Execute differential testing between Python reference and Lean 4 evaluator."""
    selected_cases = list(cases) if cases is not None else generate_cases(total_cases, seed)
    lean_outputs = evaluate_lean_batch(selected_cases, lean_dir=lean_dir)

    mismatches: list[Mismatch] = []
    matched = 0
    for idx, (case, actual) in enumerate(zip(selected_cases, lean_outputs)):
        expected = evaluate_python_case(case, reference_overrides=reference_overrides)
        if expected == actual:
            matched += 1
        else:
            mismatches.append(
                Mismatch(
                    case_index=idx,
                    module=case.module,
                    input_line=case.input_line,
                    expected=expected,
                    actual=actual,
                )
            )
    return DiffReport(total=len(selected_cases), matched=matched, mismatches=mismatches)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="formalizelaw_kr.diff_test.harness",
        description="Run differential testing between Python tax reference formulas and Lean 4 evaluator.",
    )
    parser.add_argument(
        "--cases",
        type=int,
        default=2000,
        help=f"Total number of test cases across all {len(MODULES)} modules (default: 2000).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=20261130,
        help="Deterministic PRNG seed (default: 20261130).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = run_diff_test(total_cases=args.cases, seed=args.seed)
    print(
        f"Differential test complete: total={report.total}, "
        f"matched={report.matched}, mismatches={len(report.mismatches)}"
    )
    for m in report.mismatches[:10]:
        print(
            f"  [#{m.case_index} {m.module}] input='{m.input_line}' "
            f"expected={m.expected} actual={m.actual}",
            file=sys.stderr,
        )
    return 0 if not report.mismatches else 1


if __name__ == "__main__":
    raise SystemExit(main())
