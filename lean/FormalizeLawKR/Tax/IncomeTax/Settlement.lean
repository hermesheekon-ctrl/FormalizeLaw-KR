import FormalizeLawKR.Types
import FormalizeLawKR.Tax.IncomeTax.Rates
import FormalizeLawKR.Tax.IncomeTax.EarnedIncome
import FormalizeLawKR.Tax.STCL.Art126_2

namespace FormalizeLawKR.Tax.IncomeTax

open FormalizeLawKR.Tax.STCL

/-- 소득세법 제50조 기본공제 (본인 및 공제대상 부양가족 1명당 연 150만원). -/
def basicPersonalDeduction (numPersonalExemptions : Nat) : KRW :=
  1_500_000 * numPersonalExemptions

/-- 근로소득 연말정산 입력 명세. -/
structure YearEndInput where
  grossSalary : KRW
  numPersonalExemptions : Nat
  numChildren : Nat
  socialInsuranceDeduction : KRW
  cardSpending : CardSpendingInput
  deriving Repr, DecidableEq

/-- 근로소득 연말정산 산출 결과 (근로소득원천징수영수증 주요 항목). -/
structure YearEndResult where
  grossSalary : KRW
  earnedIncomeDeduction : KRW
  earnedIncome : KRW
  basicPersonalDeduction : KRW
  socialInsuranceDeduction : KRW
  cardDeduction : KRW
  totalIncomeDeduction : KRW
  taxableBase : KRW
  calculatedTax : KRW
  earnedIncomeTaxCredit : KRW
  childTaxCredit : KRW
  totalTaxCredit : KRW
  determinedTax : KRW
  deriving Repr, DecidableEq

/--
근로소득 연말정산 통합 계산.
총급여액 → 근로소득공제 → 근로소득금액 → 인적·사회보험료·신용카드 소득공제 →
과세표준 → 기본세율 산출세액 → 근로소득·자녀 세액공제 → 결정세액(10원 미만 절사).
-/
def computeYearEndSettlement (inp : YearEndInput) : YearEndResult :=
  let eid := earnedIncomeDeduction inp.grossSalary
  let earnedIncome := inp.grossSalary - eid
  let personalDed := basicPersonalDeduction inp.numPersonalExemptions
  let cardInput : CardSpendingInput := { inp.cardSpending with grossSalary := inp.grossSalary }
  let cardDed := cardDeduction cardInput
  let totalDed := personalDed + inp.socialInsuranceDeduction + cardDed
  let base := earnedIncome - totalDed
  let calcTax := basicTaxProgressive base
  let eitc := earnedIncomeTaxCredit inp.grossSalary calcTax
  let ctc := childTaxCredit inp.numChildren
  let totalCredit := eitc + ctc
  let detTax := truncate10 (calcTax - totalCredit)
  { grossSalary := inp.grossSalary
    earnedIncomeDeduction := eid
    earnedIncome := earnedIncome
    basicPersonalDeduction := personalDed
    socialInsuranceDeduction := inp.socialInsuranceDeduction
    cardDeduction := cardDed
    totalIncomeDeduction := totalDed
    taxableBase := base
    calculatedTax := calcTax
    earnedIncomeTaxCredit := eitc
    childTaxCredit := ctc
    totalTaxCredit := totalCredit
    determinedTax := detTax }

/-- 결정세액은 항상 산출세액 이하이다. -/
theorem determinedTax_le_calculatedTax (inp : YearEndInput) :
    (computeYearEndSettlement inp).determinedTax ≤
      (computeYearEndSettlement inp).calculatedTax := by
  unfold computeYearEndSettlement
  dsimp only
  exact Nat.le_trans (truncate10_le _) (Nat.sub_le _ _)

/-- 결정세액은 국세기본법 제86조 10원 미만 절사 규칙에 따라 항상 10의 배수이다. -/
theorem determinedTax_mod_ten (inp : YearEndInput) :
    (computeYearEndSettlement inp).determinedTax % 10 = 0 := by
  unfold computeYearEndSettlement
  dsimp only
  exact truncate10_mod_ten _

-- ============================================================================
-- Concrete Worked Examples
-- ============================================================================

private def lowIncomeInput : YearEndInput :=
  { grossSalary := 24_000_000
    numPersonalExemptions := 1
    numChildren := 0
    socialInsuranceDeduction := 2_160_000
    cardSpending :=
      { grossSalary := 24_000_000
        creditCard := 4_000_000
        debitAndCash := 2_000_000 } }

/-- 사례 1 (저소득·신용카드 최저사용금액 미달): 총급여 2,400만원, 1인 가구. -/
theorem worked_example_low_income :
    let res := computeYearEndSettlement lowIncomeInput
    res.earnedIncomeDeduction = 8_850_000 ∧
    res.cardDeduction = 0 ∧
    res.taxableBase = 11_490_000 ∧
    res.calculatedTax = 689_400 ∧
    res.earnedIncomeTaxCredit = 379_170 ∧
    res.determinedTax = 310_230 := by
  decide

private def middleIncomeInput : YearEndInput :=
  { grossSalary := 60_000_000
    numPersonalExemptions := 3
    numChildren := 1
    socialInsuranceDeduction := 5_400_000
    cardSpending :=
      { grossSalary := 60_000_000
        creditCard := 15_000_000
        debitAndCash := 8_000_000
        cultureSports := 1_000_000 } }

/-- 사례 2 (중소득·자녀 1명): 총급여 6,000만원, 기본공제 3인, 자녀 1인. -/
theorem worked_example_middle_income :
    let res := computeYearEndSettlement middleIncomeInput
    res.earnedIncomeDeduction = 12_750_000 ∧
    res.cardDeduction = 2_700_000 ∧
    res.taxableBase = 34_650_000 ∧
    res.calculatedTax = 3_937_500 ∧
    res.earnedIncomeTaxCredit = 660_000 ∧
    res.childTaxCredit = 250_000 ∧
    res.determinedTax = 3_027_500 := by
  decide

private def highIncomeInput : YearEndInput :=
  { grossSalary := 150_000_000
    numPersonalExemptions := 4
    numChildren := 2
    socialInsuranceDeduction := 10_000_000
    cardSpending :=
      { grossSalary := 150_000_000
        creditCard := 50_000_000
        debitAndCash := 10_000_000
        cultureSports := 5_000_000
        traditionalMarket := 2_000_000
        publicTransit := 1_000_000 } }

/-- 사례 3 (고소득·7천만원 초과 도서공연 제외): 총급여 1.5억원, 기본공제 4인, 자녀 2인. -/
theorem worked_example_high_income :
    let res := computeYearEndSettlement highIncomeInput
    res.earnedIncomeDeduction = 15_750_000 ∧
    res.cardDeduction = 3_700_000 ∧
    res.taxableBase = 114_550_000 ∧
    res.calculatedTax = 24_652_500 ∧
    res.earnedIncomeTaxCredit = 200_000 ∧
    res.childTaxCredit = 550_000 ∧
    res.determinedTax = 23_902_500 := by
  decide

private def cardOverflowInput : YearEndInput :=
  { grossSalary := 50_000_000
    numPersonalExemptions := 5
    numChildren := 3
    socialInsuranceDeduction := 4_500_020
    cardSpending :=
      { grossSalary := 50_000_000
        creditCard := 22_500_000
        debitAndCash := 5_000_000
        cultureSports := 5_000_000
        traditionalMarket := 5_000_000
        publicTransit := 2_500_000 } }

/-- 사례 4 (신용카드 기본·추가한도 모두 초과 + 다자녀 3인 + 10원 미만 절사): 총급여 5,000만원. -/
theorem worked_example_card_overflow :
    let res := computeYearEndSettlement cardOverflowInput
    res.earnedIncomeDeduction = 12_250_000 ∧
    res.cardDeduction = 6_000_000 ∧
    res.taxableBase = 19_749_980 ∧
    res.calculatedTax = 1_702_497 ∧
    res.earnedIncomeTaxCredit = 660_000 ∧
    res.childTaxCredit = 950_000 ∧
    res.determinedTax = 92_490 := by
  decide

end FormalizeLawKR.Tax.IncomeTax
