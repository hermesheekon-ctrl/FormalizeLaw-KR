import FormalizeLawKR.Types

namespace FormalizeLawKR.Tax.VAT

-- ============================================================================
-- 부가가치세법 제40조 · 부가가치세법 시행령 제81조제1항·제2항:
-- 공통매입세액 안분 계산 및 5% / 500만 원 소액 예외
-- ============================================================================

/--
부가가치세법 제40조 및 동법 시행령 제81조에 따른 공통매입세액 안분 입력 명세.
- `commonInputTax`: 과세사업과 면세사업등에 공통으로 사용되어 실지귀속을 구분할 수 없는 매입세액
- `taxableSupply`: 해당 과세기간의 과세공급가액
- `exemptSupply`: 해당 과세기간의 면세공급가액
- `commonSupplyTotal`: 총공급가액 참조 필드(실제 안분 분모는 `taxableSupply + exemptSupply` 사용)
-/
structure CommonInputTaxInput where
  commonInputTax : KRW
  taxableSupply : KRW
  exemptSupply : KRW
  commonSupplyTotal : KRW
  deriving Repr, DecidableEq

/--
부가가치세법 시행령 제81조제1항·제2항에 따른 면세사업 관련 불공제 매입세액 계산.
- 총공급가액(`taxableSupply + exemptSupply`)이 0이면 0
- 제81조제2항제1호: 면세공급가액 비율이 5% 미만(`exemptSupply * 100 < totalSupply * 5`)이고
  공통매입세액이 5백만 원 미만(`commonInputTax < 5_000_000`)이면 전액 공제(불공제액 0)
- 제81조제2항제2호: 공통매입세액이 5만 원 미만(`commonInputTax < 50_000`)이면 전액 공제(불공제액 0)
- 그 외의 경우: `공통매입세액 × 면세공급가액 / 총공급가액`
-/
def nonDeductibleInputTax (inp : CommonInputTaxInput) : KRW :=
  let totalSupply := inp.taxableSupply + inp.exemptSupply
  if totalSupply = 0 then
    0
  else if inp.exemptSupply * 100 < totalSupply * 5 ∧ inp.commonInputTax < 5_000_000 then
    0
  else if inp.commonInputTax < 50_000 then
    0
  else
    inp.commonInputTax * inp.exemptSupply / totalSupply

/-- 공제되는 공통매입세액 (`공통매입세액 - 면세분 불공제 매입세액`). -/
def deductibleInputTax (inp : CommonInputTaxInput) : KRW :=
  inp.commonInputTax - nonDeductibleInputTax inp

/-- 면세분 불공제 매입세액은 어떠한 경우에도 원래의 공통매입세액을 초과할 수 없다. -/
theorem nonDeductible_le_commonInputTax (inp : CommonInputTaxInput) :
    nonDeductibleInputTax inp ≤ inp.commonInputTax := by
  unfold nonDeductibleInputTax
  dsimp only
  split
  · exact Nat.zero_le _
  · next hnz =>
    split
    · exact Nat.zero_le _
    · split
      · exact Nat.zero_le _
      · have hpos : 0 < inp.taxableSupply + inp.exemptSupply := Nat.pos_of_ne_zero hnz
        have hle : inp.exemptSupply ≤ inp.taxableSupply + inp.exemptSupply := Nat.le_add_left _ _
        have hmul :
            inp.commonInputTax * inp.exemptSupply ≤
              inp.commonInputTax * (inp.taxableSupply + inp.exemptSupply) :=
          Nat.mul_le_mul_left _ hle
        exact Nat.le_trans (Nat.div_le_div_right hmul)
          (by rw [Nat.mul_div_cancel _ hpos]; exact Nat.le_refl _)

/--
공통매입세액 5% 면세비율 1원 경계 절벽 증인 (시행령 제81조제2항제1호):
- 공통매입세액 `4,000,000원` (< 500만 원), 총공급가액 `1,000,000,000원`일 때,
- 면세공급가액 `49,999,999원` (비율 `4.9999999% < 5%`)이면 전액 공제(`불공제 0원`),
- 면세공급가액이 단 1원 늘어 `50,000,000원` (`5.0%`)에 도달하는 즉시
  소액 예외가 전면 배제되어 `200,000원`이 일시에 불공제 전환된다.
-/
private def below5PctInput : CommonInputTaxInput :=
  { commonInputTax := 4_000_000
    taxableSupply := 950_000_001
    exemptSupply := 49_999_999
    commonSupplyTotal := 1_000_000_000 }

private def at5PctInput : CommonInputTaxInput :=
  { commonInputTax := 4_000_000
    taxableSupply := 950_000_000
    exemptSupply := 50_000_000
    commonSupplyTotal := 1_000_000_000 }

theorem exempt_ratio_5pct_cliff_witness :
    nonDeductibleInputTax below5PctInput = 0 ∧
      nonDeductibleInputTax at5PctInput = 200_000 := by
  decide

-- ============================================================================
-- 부가가치세법 제61조 · 제63조제2항 · 제69조제1항:
-- 간이과세자 납부세액 및 4,800만 원 납부의무 면제 절벽
-- ============================================================================

/--
부가가치세법 제63조제2항 및 제69조제1항에 따른 간이과세자 납부세액(세액공제 전):
- 연간(해당 과세기간) 공급대가 합계액이 `4,800만 원` 미만이면 납부의무 전액 면제(`0원`)
- `4,800만 원` 이상이면 `공급대가 × 업종별 부가가치율(%) × 10%` (10원 미만 절사)
-/
def simplifiedVatPayable (annualSupply : KRW) (valueAddedRatePct : Nat) : KRW :=
  if annualSupply < 48_000_000 then
    0
  else
    truncate10 (annualSupply * valueAddedRatePct * 10 / 10000)

/-- 공급대가가 4,800만 원 미만이면 업종별 부가가치율과 무관하게 납부세액은 항상 0원이다. -/
theorem simplified_exempt_below_48M (annualSupply : KRW) (r : Nat)
    (h : annualSupply < 48_000_000) :
    simplifiedVatPayable annualSupply r = 0 := by
  unfold simplifiedVatPayable
  simp [h]

/--
간이과세자 4,800만 원 납부의무 면제 1원 절벽 증인 (부가가치율 30% 업종 기준):
- 공급대가 `47,999,999원` → 납부세액 `0원` (면제)
- 공급대가 `48,000,000원` (+1원) → 면제 전면 해제, `1,440,000원` 전액 부과
-/
theorem simplified_48M_cliff_witness :
    simplifiedVatPayable 47_999_999 30 = 0 ∧
      simplifiedVatPayable 48_000_000 30 = 1_440_000 := by
  decide

end FormalizeLawKR.Tax.VAT
