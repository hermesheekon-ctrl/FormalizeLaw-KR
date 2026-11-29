import FormalizeLawKR.Types
import FormalizeLawKR.Tax.IncomeTax.Rates

namespace FormalizeLawKR.Tax.IncomeTax

/-- 소득세법 제62조 금융소득 종합과세 기준금액 (연 2,000만원). -/
def financialThreshold : KRW := 20_000_000

/-- 소득세법 제129조 이자·배당소득 원천징수세율 (14%). -/
def withholdingRatePct : Nat := 14

/-- 금융소득 종합과세(제62조 비교과세) 입력 명세. -/
structure FinancialIncomeInput where
  financialIncome : KRW
  otherComprehensiveIncome : KRW
  deductions : KRW
  deriving Repr, DecidableEq

/--
소득세법 제62조 제1호 일반 산출세액.
기준금액(2,000만원) 이하분에는 원천징수세율(14%)을 적용하고,
기준금액 초과분과 다른 종합소득의 합산 과세표준에 기본세율을 적용한다.
(금융소득 2,000만원 초과 시 적용 대상)
-/
def generalTax (inp : FinancialIncomeInput) : KRW :=
  financialThreshold * withholdingRatePct / 100 +
    basicTaxProgressive ((inp.financialIncome - financialThreshold) + inp.otherComprehensiveIncome - inp.deductions)

/--
소득세법 제62조 제2호 비교 산출세액.
금융소득 전액에 원천징수세율(14%)을 적용한 세액과
금융소득을 제외한 다른 종합소득 과세표준에 기본세율을 적용한 세액을 합산한다.
-/
def comparativeTax (inp : FinancialIncomeInput) : KRW :=
  inp.financialIncome * withholdingRatePct / 100 +
    basicTaxProgressive (inp.otherComprehensiveIncome - inp.deductions)

/--
소득세법 제62조 금융소득 종합과세 산출세액 특례.
금융소득이 기준금액(2,000만원) 이하인 경우에는 비교 산출세액을 적용하고,
초과하는 경우에는 제1호(일반 산출세액)와 제2호(비교 산출세액) 중 큰 금액으로 한다.
-/
def art62Tax (inp : FinancialIncomeInput) : KRW :=
  if inp.financialIncome ≤ financialThreshold then
    comparativeTax inp
  else
    max (generalTax inp) (comparativeTax inp)

/--
역전 방지 불변식: 제62조 산출세액은 항상 비교 산출세액 이상이다.
(종합과세로 전환되더라도 원천징수세율 14% 분리과세 수준보다 세 부담이 낮아지는 역전을 방지한다.)
-/
theorem art62_no_reversal (inp : FinancialIncomeInput) :
    art62Tax inp ≥ comparativeTax inp := by
  unfold art62Tax
  split
  · exact Nat.le_refl _
  · exact Nat.le_max_right _ _

/--
단순 일반계산 역전 반례: 금융소득이 기준금액(2,000만원)을 초과하더라도
소득공제가 초과분 등을 잠식하면 제1호 일반 산출세액이 제2호 비교 산출세액보다 작아질 수 있다.
-/
theorem naive_general_can_reverse :
    ∃ inp : FinancialIncomeInput,
      inp.financialIncome > financialThreshold ∧ generalTax inp < comparativeTax inp := by
  refine ⟨{ financialIncome := 21_000_000, otherComprehensiveIncome := 0, deductions := 1_500_000 }, ?_⟩
  decide

private theorem comparativeTax_monotone_financial (a b : FinancialIncomeInput)
    (hSameOther : a.otherComprehensiveIncome = b.otherComprehensiveIncome)
    (hSameDed : a.deductions = b.deductions)
    (hFin : a.financialIncome ≤ b.financialIncome) :
    comparativeTax a ≤ comparativeTax b := by
  unfold comparativeTax
  have hLeft : a.financialIncome * withholdingRatePct / 100 ≤
      b.financialIncome * withholdingRatePct / 100 :=
    Nat.div_le_div_right (Nat.mul_le_mul_right withholdingRatePct hFin)
  rw [hSameOther, hSameDed]
  exact Nat.add_le_add_right hLeft _

private theorem generalTax_monotone_financial (a b : FinancialIncomeInput)
    (hSameOther : a.otherComprehensiveIncome = b.otherComprehensiveIncome)
    (hSameDed : a.deductions = b.deductions)
    (hFin : a.financialIncome ≤ b.financialIncome) :
    generalTax a ≤ generalTax b := by
  unfold generalTax
  have hSub : a.financialIncome - financialThreshold ≤ b.financialIncome - financialThreshold :=
    Nat.sub_le_sub_right hFin financialThreshold
  have hBase : (a.financialIncome - financialThreshold) + a.otherComprehensiveIncome - a.deductions ≤
      (b.financialIncome - financialThreshold) + b.otherComprehensiveIncome - b.deductions := by
    rw [hSameOther, hSameDed]
    exact Nat.sub_le_sub_right (Nat.add_le_add_right hSub _) _
  exact Nat.add_le_add_left (basicTax_monotone _ _ hBase) _

/--
금융소득 증가에 대한 단조성: 다른 종합소득과 소득공제가 동일할 때,
금융소득이 증가하면 제62조 산출세액도 단조증가한다.
-/
theorem art62_monotone_financial (a b : FinancialIncomeInput)
    (hSameOther : a.otherComprehensiveIncome = b.otherComprehensiveIncome)
    (hSameDed : a.deductions = b.deductions)
    (hFin : a.financialIncome ≤ b.financialIncome) :
    art62Tax a ≤ art62Tax b := by
  have hComp := comparativeTax_monotone_financial a b hSameOther hSameDed hFin
  have hGen := generalTax_monotone_financial a b hSameOther hSameDed hFin
  unfold art62Tax
  by_cases ha : a.financialIncome ≤ financialThreshold <;>
    by_cases hb : b.financialIncome ≤ financialThreshold
  · simp only [ha, hb, ↓reduceIte]
    exact hComp
  · simp only [ha, hb, ↓reduceIte]
    exact Nat.le_trans hComp (Nat.le_max_right _ _)
  · exfalso
    exact ha (Nat.le_trans hFin hb)
  · simp only [ha, hb, ↓reduceIte]
    exact Nat.max_le.mpr
      ⟨Nat.le_trans hGen (Nat.le_max_left _ _), Nat.le_trans hComp (Nat.le_max_right _ _)⟩

-- ============================================================================
-- Concrete Worked Examples
-- ============================================================================

private def below20MInput : FinancialIncomeInput :=
  { financialIncome := 15_000_000
    otherComprehensiveIncome := 30_000_000
    deductions := 3_000_000 }

/-- 사례 1 (2,000만원 이하): 금융소득 1,500만원, 타 종합소득 3,000만원, 공제 300만원. -/
theorem worked_example_below_20M :
    comparativeTax below20MInput = 4_890_000 ∧
    art62Tax below20MInput = 4_890_000 := by
  decide

private def reversal21MInput : FinancialIncomeInput :=
  { financialIncome := 21_000_000
    otherComprehensiveIncome := 0
    deductions := 1_500_000 }

/-- 사례 2 (2,100만원 역전방지): 일반 산출세액(280만원) < 비교 산출세액(294만원)이므로 비교 산출세액 적용. -/
theorem worked_example_21M_reversal_guarded :
    generalTax reversal21MInput = 2_800_000 ∧
    comparativeTax reversal21MInput = 2_940_000 ∧
    generalTax reversal21MInput < comparativeTax reversal21MInput ∧
    art62Tax reversal21MInput = 2_940_000 := by
  decide

private def high100MInput : FinancialIncomeInput :=
  { financialIncome := 100_000_000
    otherComprehensiveIncome := 50_000_000
    deductions := 5_000_000 }

/-- 사례 3 (1억원 고액 구간): 일반 산출세액(3,111만원) > 비교 산출세액(1,949만원)이므로 일반 산출세액 적용. -/
theorem worked_example_100M_high_bracket :
    generalTax high100MInput = 31_110_000 ∧
    comparativeTax high100MInput = 19_490_000 ∧
    generalTax high100MInput > comparativeTax high100MInput ∧
    art62Tax high100MInput = 31_110_000 := by
  decide

end FormalizeLawKR.Tax.IncomeTax
