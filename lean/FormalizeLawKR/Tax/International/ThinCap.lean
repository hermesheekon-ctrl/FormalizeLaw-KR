import FormalizeLawKR.Types

namespace FormalizeLawKR.Tax.International

-- ============================================================================
-- 국제조세조정에 관한 법률 제22조 및 시행령 제48조·제50조 (2026년 시행 현행):
-- 과소자본세제 — 국외지배주주 출자금액 대비 과다차입금(일반 2배 / 금융업 6배)
-- 초과분에 대한 지급이자 손금불산입
-- ============================================================================

/--
국제조세조정에 관한 법률 제22조제2항·제3항 및 시행령 제50조제1항에 따른 차입금 기준배수:
- 금융업 (`isFinancial = true`): 6배
- 일반 법인 (`isFinancial = false`): 2배
-/
def debtMultiplier (isFinancial : Bool) : Nat :=
  if isFinancial then 6 else 2

/--
국제조세조정에 관한 법률 제22조제2항 및 시행령 제48조제1항에 따른 지급이자 손금불산입액:
- 기준배수: 금융업 `6배`, 일반 업종 `2배`
- 초과차입금: `debtFromForeignController - equityShare * multiplier` (`Nat` 차감으로 0 이상 절사)
- 손금불산입 지급이자: 차입금이 0이거나 초과차입금이 0이면 `0`,
  그렇지 않으면 `totalInterest * excessDebt / debtFromForeignController` (단일 이자율 안분 기준)
-/
def nonDeductibleInterest (totalInterest debtFromForeignController equityShare : KRW)
    (isFinancial : Bool) : KRW :=
  let multiplier := debtMultiplier isFinancial
  let excessDebt := debtFromForeignController - equityShare * multiplier
  if debtFromForeignController = 0 ∨ excessDebt = 0 then
    0
  else
    totalInterest * excessDebt / debtFromForeignController

-- ============================================================================
-- 핵심 정리 및 증명 (Key Theorems)
-- ============================================================================

/--
국외지배주주 등으로부터의 차입금이 출자금액의 허용 배수(일반 2배·금융업 6배) 이내이면
초과차입금이 0이므로 손금불산입 지급이자는 항상 0이다 (법 제22조제2항).
-/
theorem thinCap_zero_within_ratio
    (totalInterest debtFromForeignController equityShare : KRW) (isFinancial : Bool)
    (h : debtFromForeignController ≤ equityShare * debtMultiplier isFinancial) :
    nonDeductibleInterest totalInterest debtFromForeignController equityShare isFinancial = 0 := by
  unfold nonDeductibleInterest
  have hExcess : debtFromForeignController - equityShare * debtMultiplier isFinancial = 0 :=
    Nat.sub_eq_zero_of_le h
  simp [hExcess]

/--
과소자본세제에 따른 손금불산입 지급이자는 어떠한 경우에도 총 지급이자(`totalInterest`)를
초과할 수 없다 (시행령 제48조제1항).
-/
theorem thinCap_le_totalInterest
    (totalInterest debtFromForeignController equityShare : KRW) (isFinancial : Bool) :
    nonDeductibleInterest totalInterest debtFromForeignController equityShare isFinancial ≤
      totalInterest := by
  unfold nonDeductibleInterest
  by_cases hZero :
      debtFromForeignController = 0 ∨
      debtFromForeignController - equityShare * debtMultiplier isFinancial = 0
  · simp only [hZero, ↓reduceIte]
    exact Nat.zero_le totalInterest
  · simp only [hZero, ↓reduceIte]
    have hNe : debtFromForeignController ≠ 0 := fun hEq => hZero (Or.inl hEq)
    have hPos : 0 < debtFromForeignController := Nat.pos_of_ne_zero hNe
    have hExcessLe :
        debtFromForeignController - equityShare * debtMultiplier isFinancial ≤
          debtFromForeignController :=
      Nat.sub_le debtFromForeignController (equityShare * debtMultiplier isFinancial)
    calc
      totalInterest * (debtFromForeignController - equityShare * debtMultiplier isFinancial) /
          debtFromForeignController
          ≤ totalInterest * debtFromForeignController / debtFromForeignController :=
        Nat.div_le_div_right (Nat.mul_le_mul_left totalInterest hExcessLe)
      _ = totalInterest := Nat.mul_div_cancel totalInterest hPos

/--
구체적 업종별 배수 격차 검증:
출자금액 `10억 원`, 국외지배주주 차입금 `40억 원`(4배), 총 지급이자 `2억 원`인 경우,
- 일반 법인(2배 한도): 한도 `20억 원`, 초과 `20억 원`(50%) → 손금불산입 **`1억 원`**
- 금융업 법인(6배 한도): 한도 `60억 원`, 초과 `0원` → 손금불산입 **`0원`**
-/
theorem thinCap_2x_vs_6x_witness :
    nonDeductibleInterest 200_000_000 4_000_000_000 1_000_000_000 false = 100_000_000 ∧
    nonDeductibleInterest 200_000_000 4_000_000_000 1_000_000_000 true = 0 := by
  decide

end FormalizeLawKR.Tax.International
