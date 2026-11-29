import FormalizeLawKR.Types
import FormalizeLawKR.Tax.IncomeTax.Rates

namespace FormalizeLawKR.Tax.CapitalGains

open FormalizeLawKR.Tax.IncomeTax

/-- 소득세법 제89조 제1항 제3호 및 시행령 제156조 고가주택 기준금액 (12억원). -/
def highValueThreshold : KRW := 1_200_000_000

/-- 소득세법 제103조 양도소득 기본공제 (연 250만원). -/
def capitalGainsBasicDeduction : KRW := 2_500_000

/--
소득세법 제95조 제2항 표 1: 일반 장기보유특별공제 공제율 (%).
보유기간 3년 이상부터 연 2%씩 최대 30%(15년 이상) 적용.
-/
def ltcdTable1RatePct (holdingYears : Nat) : Nat :=
  if holdingYears < 3 then 0 else min 30 (holdingYears * 2)

/--
소득세법 제95조 제2항 표 2: 1세대 1주택자(2년 이상 거주) 장기보유특별공제 공제율 (%).
보유기간 3년 이상 연 4%(최대 40%) + 거주기간 2년 이상 연 4%(최대 40%), 합산 최대 80%.
-/
def ltcdTable2RatePct (holdingYears residenceYears : Nat) : Nat :=
  if holdingYears < 3 then 0
  else
    min 40 (holdingYears * 4) +
      (if residenceYears < 2 then 0 else min 40 (residenceYears * 4))

/-- 부동산 양도소득세 계산 입력 명세. -/
structure CapitalGainsInput where
  salePrice : KRW
  acquisitionAndExpenses : KRW
  holdingYears : Nat
  residenceYears : Nat
  isOneHouseExempt : Bool
  isRegulatedMultiHome : Bool
  deriving Repr, DecidableEq

/--
소득세법 제89조·제95조·시행령 제160조 과세대상 양도차익 산정.
1세대 1주택 비과세 요건 충족 시 양도가액 12억원 이하는 전액 비과세(0원),
12억원 초과 고가주택은 `양도차익 × (양도가액 - 12억원) / 양도가액`으로 안분한다.
-/
def taxableGain (inp : CapitalGainsInput) : KRW :=
  let totalGain := inp.salePrice - inp.acquisitionAndExpenses
  if inp.isOneHouseExempt then
    if inp.salePrice ≤ highValueThreshold then
      0
    else
      totalGain * (inp.salePrice - highValueThreshold) / inp.salePrice
  else
    totalGain

/--
소득세법 제95조 제2항 적용 장기보유특별공제 공제율 (%).
- 1세대 1주택 비과세 대상(고가주택 포함): 거주기간 2년 이상이면 표 2, 2년 미만이면 표 1 적용
- 비과세 미적용 + 조정대상지역 다주택 중과 대상: 0%
- 그 외 일반 과세: 표 1 적용
-/
def effectiveLtcdRatePct (inp : CapitalGainsInput) : Nat :=
  if inp.isOneHouseExempt then
    if inp.residenceYears ≥ 2 then
      ltcdTable2RatePct inp.holdingYears inp.residenceYears
    else
      ltcdTable1RatePct inp.holdingYears
  else if inp.isRegulatedMultiHome then
    0
  else
    ltcdTable1RatePct inp.holdingYears

/-- 부동산 양도소득세 산출 결과. -/
structure CapitalGainsResult where
  taxableGain : KRW
  ltcdRatePct : Nat
  ltcdAmount : KRW
  taxBase : KRW
  calculatedTax : KRW
  determinedTax : KRW
  deriving Repr, DecidableEq

/--
부동산 양도소득세 계산 파이프라인.
과세대상 양도차익 → 장기보유특별공제 → 양도소득금액 → 기본공제(250만원) →
양도소득 과세표준 → 기본세율(`basicTaxProgressive`) → 결정세액(10원 미만 절사).
-/
def computeCapitalGainsTax (inp : CapitalGainsInput) : CapitalGainsResult :=
  let tg := taxableGain inp
  let rate := effectiveLtcdRatePct inp
  let ltcdAmt := tg * rate / 100
  let incomeAmt := tg - ltcdAmt
  let base := incomeAmt - capitalGainsBasicDeduction
  let calcTax := basicTaxProgressive base
  let detTax := truncate10 calcTax
  { taxableGain := tg
    ltcdRatePct := rate
    ltcdAmount := ltcdAmt
    taxBase := base
    calculatedTax := calcTax
    determinedTax := detTax }

/--
1세대 1주택 비과세 요건을 충족하고 양도가액이 12억원(`highValueThreshold`) 이하이면
과세대상 양도차익과 결정세액은 모두 0원이다.
-/
theorem oneHouse_exempt_below_12Eok (inp : CapitalGainsInput)
    (hExempt : inp.isOneHouseExempt = true)
    (hPrice : inp.salePrice ≤ highValueThreshold) :
    (computeCapitalGainsTax inp).taxableGain = 0 ∧
      (computeCapitalGainsTax inp).determinedTax = 0 := by
  unfold computeCapitalGainsTax taxableGain
  simp only [hExempt, hPrice, ↓reduceIte]
  exact ⟨trivial, by simp [basicTax_zero, truncate10]⟩

/-- 일반 장기보유특별공제(표 1) 공제율은 항상 30% 이하이다. -/
theorem ltcdTable1_le_30 (holdingYears : Nat) :
    ltcdTable1RatePct holdingYears ≤ 30 := by
  unfold ltcdTable1RatePct
  split
  · omega
  · exact Nat.min_le_left 30 _

/-- 1세대 1주택 장기보유특별공제(표 2) 합산 공제율은 항상 80% 이하이다. -/
theorem ltcdTable2_le_80 (holdingYears residenceYears : Nat) :
    ltcdTable2RatePct holdingYears residenceYears ≤ 80 := by
  unfold ltcdTable2RatePct
  split
  · omega
  · have h1 : min 40 (holdingYears * 4) ≤ 40 := Nat.min_le_left 40 _
    have h2 : (if residenceYears < 2 then 0 else min 40 (residenceYears * 4)) ≤ 40 := by
      split
      · omega
      · exact Nat.min_le_left 40 _
    omega

/-- 보유기간이 3년 미만이면 표 2 장기보유특별공제율도 0%이다 (소득세법 제95조 제2항 본문). -/
theorem ltcdTable2_zero_below_3yr (holdingYears residenceYears : Nat) (h : holdingYears < 3) :
    ltcdTable2RatePct holdingYears residenceYears = 0 := by
  unfold ltcdTable2RatePct
  simp [h]

/-- 비과세 미적용 조정대상지역 다주택자는 장기보유특별공제율이 0%이다. -/
theorem regulated_multihome_zero_ltcd (inp : CapitalGainsInput)
    (hNotExempt : inp.isOneHouseExempt = false)
    (hMulti : inp.isRegulatedMultiHome = true) :
    effectiveLtcdRatePct inp = 0 := by
  unfold effectiveLtcdRatePct
  simp [hNotExempt, hMulti]

/--
거주기간 2년 미만(1년, 표 1: 20%) vs 2년 이상(2년, 표 2: 48%)에 따른
고가주택(20억 양도·10억 취득·10년 보유) 장기보유특별공제 절벽 증인.
-/
private def cliffInput1Yr : CapitalGainsInput :=
  { salePrice := 2_000_000_000
    acquisitionAndExpenses := 1_000_000_000
    holdingYears := 10
    residenceYears := 1
    isOneHouseExempt := true
    isRegulatedMultiHome := false }

private def cliffInput2Yr : CapitalGainsInput :=
  { salePrice := 2_000_000_000
    acquisitionAndExpenses := 1_000_000_000
    holdingYears := 10
    residenceYears := 2
    isOneHouseExempt := true
    isRegulatedMultiHome := false }

theorem ltcd_residence_cliff_witness :
    let res1 := computeCapitalGainsTax cliffInput1Yr
    let res2 := computeCapitalGainsTax cliffInput2Yr
    res1.ltcdRatePct = 20 ∧ res2.ltcdRatePct = 48 ∧ res2.determinedTax < res1.determinedTax := by
  decide

end FormalizeLawKR.Tax.CapitalGains
