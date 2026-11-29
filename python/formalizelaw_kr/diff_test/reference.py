"""Independent Python reference implementations of Korean tax law formulas.

These functions mirror the statutory specifications formalized in Lean 4 under
``FormalizeLawKR.Tax.*`` using non-negative integer arithmetic (``max(0, a - b)``
to match Lean ``Nat`` saturating subtraction and ``//`` for floor division).
"""

from __future__ import annotations

from typing import NamedTuple


def _nat_sub(a: int, b: int) -> int:
    return a - b if a >= b else 0


def truncate10(amount: int) -> int:
    """Truncate amounts below 10 KRW (국세기본법 제86조)."""
    if amount <= 0:
        return 0
    return (amount // 10) * 10


def basic_tax_progressive(base: int) -> int:
    """Income Tax Act Art. 55(1) progressive tax rate schedule (소득세법 제55조 제1항)."""
    if base <= 0:
        return 0
    if base <= 14_000_000:
        return base * 6 // 100
    if base <= 50_000_000:
        return 840_000 + (base - 14_000_000) * 15 // 100
    if base <= 88_000_000:
        return 6_240_000 + (base - 50_000_000) * 24 // 100
    if base <= 150_000_000:
        return 15_360_000 + (base - 88_000_000) * 35 // 100
    if base <= 300_000_000:
        return 37_060_000 + (base - 150_000_000) * 38 // 100
    if base <= 500_000_000:
        return 94_060_000 + (base - 300_000_000) * 40 // 100
    if base <= 1_000_000_000:
        return 174_060_000 + (base - 500_000_000) * 42 // 100
    return 384_060_000 + (base - 1_000_000_000) * 45 // 100


def earned_income_deduction(gross_salary: int) -> int:
    """Income Tax Act Art. 47 earned income deduction (근로소득공제)."""
    if gross_salary <= 5_000_000:
        return gross_salary * 70 // 100
    if gross_salary <= 15_000_000:
        return 3_500_000 + (gross_salary - 5_000_000) * 40 // 100
    if gross_salary <= 45_000_000:
        return 7_500_000 + (gross_salary - 15_000_000) * 15 // 100
    if gross_salary <= 100_000_000:
        return 12_000_000 + (gross_salary - 45_000_000) * 5 // 100
    return min(20_000_000, 14_750_000 + (gross_salary - 100_000_000) * 2 // 100)


def card_deduction(
    gross_salary: int,
    credit_card: int,
    debit_and_cash: int,
    culture_sports: int,
    traditional_market: int,
    public_transit: int,
) -> int:
    """STCL Art. 126-2 credit/debit/culture/market/transit income deduction."""
    threshold = gross_salary * 25 // 100
    culture_bucket = culture_sports if gross_salary <= 70_000_000 else 0
    bucket40 = traditional_market + public_transit

    credit_consumed = min(credit_card, threshold)
    credit_excess = credit_card - credit_consumed
    rem1 = threshold - credit_consumed

    debit_consumed = min(debit_and_cash, rem1)
    debit_excess = debit_and_cash - debit_consumed
    rem2 = rem1 - debit_consumed

    culture_consumed = min(culture_bucket, rem2)
    culture_excess = culture_bucket - culture_consumed
    rem3 = rem2 - culture_consumed

    bucket40_consumed = min(bucket40, rem3)
    bucket40_excess = bucket40 - bucket40_consumed

    credit_ded = credit_excess * 15 // 100
    debit_ded = debit_excess * 30 // 100
    culture_ded = culture_excess * 30 // 100
    bucket40_ded = bucket40_excess * 40 // 100

    raw_total = credit_ded + debit_ded + culture_ded + bucket40_ded
    basic_cap = 3_000_000 if gross_salary <= 70_000_000 else 2_500_000
    basic_ded = min(raw_total, basic_cap)
    overflow = raw_total - basic_ded
    add_eligible = culture_ded + bucket40_ded
    add_cap = 3_000_000 if gross_salary <= 70_000_000 else 2_000_000
    add_ded = min(overflow, min(add_eligible, add_cap))
    return basic_ded + add_ded


def earned_income_tax_credit(gross_salary: int, calc_tax: int) -> int:
    """Income Tax Act Art. 59 earned income tax credit (근로소득세액공제)."""
    if calc_tax <= 1_300_000:
        raw = calc_tax * 55 // 100
    else:
        raw = 715_000 + (calc_tax - 1_300_000) * 30 // 100

    if gross_salary <= 33_000_000:
        cap = 740_000
    elif gross_salary <= 70_000_000:
        cap = max(660_000, _nat_sub(740_000, (gross_salary - 33_000_000) * 8 // 1000))
    elif gross_salary <= 120_000_000:
        cap = max(500_000, _nat_sub(660_000, (gross_salary - 70_000_000) // 2))
    else:
        cap = max(200_000, _nat_sub(500_000, (gross_salary - 120_000_000) // 2))

    return min(raw, cap)


def child_tax_credit(num_children: int) -> int:
    """Income Tax Act Art. 59-2 child tax credit (2025 statutory rates)."""
    if num_children <= 0:
        return 0
    if num_children == 1:
        return 250_000
    if num_children == 2:
        return 550_000
    return 550_000 + (num_children - 2) * 400_000


def compute_year_end_settlement(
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
    """Compute determined tax for wage-earner year-end settlement (연말정산 결정세액)."""
    eid = earned_income_deduction(gross_salary)
    earned_income = _nat_sub(gross_salary, eid)
    personal_ded = 1_500_000 * num_personal_exemptions
    card_ded = card_deduction(
        gross_salary=gross_salary,
        credit_card=credit_card,
        debit_and_cash=debit_and_cash,
        culture_sports=culture_sports,
        traditional_market=traditional_market,
        public_transit=public_transit,
    )
    total_ded = personal_ded + social_insurance_deduction + card_ded
    taxable_base = _nat_sub(earned_income, total_ded)
    calc_tax = basic_tax_progressive(taxable_base)
    eitc = earned_income_tax_credit(gross_salary, calc_tax)
    ctc = child_tax_credit(num_children)
    total_credit = eitc + ctc
    return truncate10(_nat_sub(calc_tax, total_credit))


def art62_tax(
    financial_income: int,
    other_comprehensive_income: int,
    deductions: int,
) -> int:
    """Income Tax Act Art. 62 financial income comparative taxation (금융소득 비교과세)."""
    threshold = 20_000_000
    withholding_rate_pct = 14

    comp_base = _nat_sub(other_comprehensive_income, deductions)
    comparative = (
        financial_income * withholding_rate_pct // 100
        + basic_tax_progressive(comp_base)
    )
    if financial_income <= threshold:
        return comparative

    gen_base = _nat_sub(
        (financial_income - threshold) + other_comprehensive_income,
        deductions,
    )
    general = (
        threshold * withholding_rate_pct // 100
        + basic_tax_progressive(gen_base)
    )
    return max(general, comparative)


def compute_capital_gains_tax(
    sale_price: int,
    acquisition_and_expenses: int,
    holding_years: int,
    residence_years: int,
    is_one_house_exempt: bool,
    is_regulated_multi_home: bool,
) -> int:
    """Income Tax Act Art. 89/95/103 real-estate capital gains determined tax."""
    high_value_threshold = 1_200_000_000
    basic_deduction = 2_500_000

    total_gain = _nat_sub(sale_price, acquisition_and_expenses)
    if is_one_house_exempt:
        if sale_price <= high_value_threshold:
            tg = 0
        else:
            tg = total_gain * (sale_price - high_value_threshold) // sale_price
    else:
        tg = total_gain

    table1_rate = 0 if holding_years < 3 else min(30, holding_years * 2)
    table2_rate = (
        0
        if holding_years < 3
        else min(40, holding_years * 4)
        + (0 if residence_years < 2 else min(40, residence_years * 4))
    )

    if is_one_house_exempt:
        ltcd_rate = table2_rate if residence_years >= 2 else table1_rate
    elif is_regulated_multi_home:
        ltcd_rate = 0
    else:
        ltcd_rate = table1_rate

    ltcd_amount = tg * ltcd_rate // 100
    income_amount = _nat_sub(tg, ltcd_amount)
    tax_base = _nat_sub(income_amount, basic_deduction)
    calc_tax = basic_tax_progressive(tax_base)
    return truncate10(calc_tax)


class AmtResult(NamedTuple):
    """STCL Art. 132 minimum tax result tuple."""

    tax_after_amt: int
    applied_credit: int
    disallowed_carryforward: int


def apply_minimum_tax(
    tax_before_stcl: int,
    amt_floor: int,
    amt_subject_credit: int,
) -> AmtResult:
    """STCL Art. 132 minimum tax cap and credit carryforward calculation."""
    max_allowed = _nat_sub(tax_before_stcl, amt_floor)
    applied_credit = min(amt_subject_credit, max_allowed)
    disallowed_carryforward = amt_subject_credit - applied_credit
    tax_after_amt = _nat_sub(tax_before_stcl, applied_credit)
    return AmtResult(
        tax_after_amt=tax_after_amt,
        applied_credit=applied_credit,
        disallowed_carryforward=disallowed_carryforward,
    )
