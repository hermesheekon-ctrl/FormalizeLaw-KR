import FormalizeLawKR.Types

namespace FormalizeLawKR.Tax.PropertyTax

-- ============================================================================
-- 종합부동산세법 제8조·제9조·제10조 및 시행령 제2조의4 (2026년 시행 현행):
-- 주택분 과세표준(기본공제 12억/9억·공정시장가액비율 60%), 7단계 초과누진세율,
-- 1세대 1주택 고령자·장기보유 세액공제 합계 80% 한도 및 세부담 상한 150%
-- ============================================================================

/-- 종합부동산세법 시행령 제2조의4제1항에 따른 2026년 주택분 공정시장가액비율(60%). -/
def defaultFmvRatioPct : Nat := 60

/--
종합부동산세법 제8조제1항 주택분 기본공제액:
- 1세대 1주택자 (`제1호`): 12억 원 (`1_200_000_000`)
- 일반 납세자 (`제3호`): 9억 원 (`900_000_000`)
(법인 중과세율 적용 대상인 `제2호`의 공제액 `0원`은 `basicDeductionWithCorp` 참조)
-/
def basicDeduction (isSingleHouse1Household : Bool) : KRW :=
  if isSingleHouse1Household then 1_200_000_000 else 900_000_000

/--
종합부동산세법 제8조제1항 각 호 전체를 반영한 주택분 기본공제액:
- `제1호` 1세대 1주택자: 12억 원
- `제2호` 법인 중과세율(제9조제2항제3호) 적용 법인 등: 0원
- `제3호` 그 밖의 일반 납세자: 9억 원
-/
def basicDeductionWithCorp (isSingleHouse1Household isHeavyCorp : Bool) : KRW :=
  if isHeavyCorp then 0 else basicDeduction isSingleHouse1Household

/--
종합부동산세법 제8조제1항 주택분 과세표준:
`(공시가격 합산액 - 기본공제액) × 공정시장가액비율(%) / 100`.
공시가격 합산액이 기본공제액 이하인 경우 `Nat` 뺄셈의 절사 성질에 의해 `0`이 된다(제8조제1항 단서).
-/
def cretTaxBase (officialPrice : KRW) (isSingleHouse1Household : Bool)
    (fmvRatioPct : Nat := defaultFmvRatioPct) : KRW :=
  (officialPrice - basicDeduction isSingleHouse1Household) * fmvRatioPct / 100

/--
종합부동산세법 제9조제1항제1호(2주택 이하 소유) 7단계 초과누진세율 (2026년 현행):
- 3억 원 이하: 0.5% (1천분의 5)
- 3억 원 초과 6억 원 이하: 150만 원 + (3억 원 초과분의 0.7%)
- 6억 원 초과 12억 원 이하: 360만 원 + (6억 원 초과분의 1.0%)
- 12억 원 초과 25억 원 이하: 960만 원 + (12억 원 초과분의 1.3%)
- 25억 원 초과 50억 원 이하: 2,650만 원 + (25억 원 초과분의 1.5%)
- 50억 원 초과 94억 원 이하: 6,400만 원 + (50억 원 초과분의 2.0%)
- 94억 원 초과: 1억 5,200만 원 + (94억 원 초과분의 2.7%)
-/
def cretCalculatedTax2OrLess (taxBase : KRW) : KRW :=
  if taxBase ≤ 300_000_000 then
    taxBase * 5 / 1000
  else if taxBase ≤ 600_000_000 then
    1_500_000 + (taxBase - 300_000_000) * 7 / 1000
  else if taxBase ≤ 1_200_000_000 then
    3_600_000 + (taxBase - 600_000_000) * 10 / 1000
  else if taxBase ≤ 2_500_000_000 then
    9_600_000 + (taxBase - 1_200_000_000) * 13 / 1000
  else if taxBase ≤ 5_000_000_000 then
    26_500_000 + (taxBase - 2_500_000_000) * 15 / 1000
  else if taxBase ≤ 9_400_000_000 then
    64_000_000 + (taxBase - 5_000_000_000) * 20 / 1000
  else
    152_000_000 + (taxBase - 9_400_000_000) * 27 / 1000

/--
종합부동산세법 제9조제1항제2호(3주택 이상 소유) 7단계 초과누진세율 (2026년 현행):
- 3억 원 이하: 0.5% (1천분의 5)
- 3억 원 초과 6억 원 이하: 150만 원 + (3억 원 초과분의 0.7%)
- 6억 원 초과 12억 원 이하: 360만 원 + (6억 원 초과분의 1.0%)
- 12억 원 초과 25억 원 이하: 960만 원 + (12억 원 초과분의 2.0%)
- 25억 원 초과 50억 원 이하: 3,560만 원 + (25억 원 초과분의 3.0%)
- 50억 원 초과 94억 원 이하: 1억 1,060만 원 + (50억 원 초과분의 4.0%)
- 94억 원 초과: 2억 8,660만 원 + (94억 원 초과분의 5.0%)
-/
def cretCalculatedTax3OrMore (taxBase : KRW) : KRW :=
  if taxBase ≤ 300_000_000 then
    taxBase * 5 / 1000
  else if taxBase ≤ 600_000_000 then
    1_500_000 + (taxBase - 300_000_000) * 7 / 1000
  else if taxBase ≤ 1_200_000_000 then
    3_600_000 + (taxBase - 600_000_000) * 10 / 1000
  else if taxBase ≤ 2_500_000_000 then
    9_600_000 + (taxBase - 1_200_000_000) * 20 / 1000
  else if taxBase ≤ 5_000_000_000 then
    35_600_000 + (taxBase - 2_500_000_000) * 30 / 1000
  else if taxBase ≤ 9_400_000_000 then
    110_600_000 + (taxBase - 5_000_000_000) * 40 / 1000
  else
    286_600_000 + (taxBase - 9_400_000_000) * 50 / 1000

/-- 종합부동산세법 제9조제1항 주택 수에 따른 주택분 산출세액. -/
def cretCalculatedTax (taxBase : KRW) (housesOwned : Nat := 1) : KRW :=
  if housesOwned ≥ 3 then
    cretCalculatedTax3OrMore taxBase
  else
    cretCalculatedTax2OrLess taxBase

/--
종합부동산세법 제9조제6항 1세대 1주택자 연령별 세액공제율(%):
- 만 60세 미만: 0%
- 만 60세 이상 만 65세 미만: 20%
- 만 65세 이상 만 70세 미만: 30%
- 만 70세 이상: 40%
-/
def seniorCreditPct (age : Nat) : Nat :=
  if age < 60 then 0
  else if age < 65 then 20
  else if age < 70 then 30
  else 40

/--
종합부동산세법 제9조제8항 1세대 1주택자 보유기간별 세액공제율(%):
- 5년 미만: 0%
- 5년 이상 10년 미만: 20%
- 10년 이상 15년 미만: 40%
- 15년 이상: 50%
-/
def longTermCreditPct (holdingYears : Nat) : Nat :=
  if holdingYears < 5 then 0
  else if holdingYears < 10 then 20
  else if holdingYears < 15 then 40
  else 50

/--
종합부동산세법 제9조제5항 후단:
연령별 공제율(제6항)과 보유기간별 공제율(제8항)의 중복 적용 합계는 100분의 80을 한도로 한다.
-/
def combinedCreditPct (age holdingYears : Nat) : Nat :=
  Nat.min 80 (seniorCreditPct age + longTermCreditPct holdingYears)

/-- 1세대 1주택자 세액공제 적용 후 종합부동산세액 (제9조제5항). -/
def applyCredits (taxAfterPropertyTaxDeduction : KRW) (isSingleHouse1Household : Bool)
    (age holdingYears : Nat) : KRW :=
  if isSingleHouse1Household then
    taxAfterPropertyTaxDeduction -
      taxAfterPropertyTaxDeduction * combinedCreditPct age holdingYears / 100
  else
    taxAfterPropertyTaxDeduction

/--
종합부동산세법 제10조 세부담 상한:
당해 연도 주택분 재산세액상당액 + 주택분 종합부동산세액상당액의 합계액이
직전 연도 총세액상당액의 100분의 150을 초과하는 경우 그 초과세액은 없는 것으로 본다.
-/
def applyBurdenCap (currentTotalTax priorYearTotalTax : KRW) : KRW :=
  if priorYearTotalTax = 0 then
    currentTotalTax
  else
    Nat.min currentTotalTax (priorYearTotalTax * 150 / 100)

-- ============================================================================
-- 핵심 정리 및 증명 (Key Theorems)
-- ============================================================================

/--
공시가격 합산액이 기본공제액 이하이면 과세표준은 0이고 산출세액도 0이다 (제8조제1항·제9조제1항).
-/
theorem cret_exempt_below_basicDeduction
    (officialPrice : KRW) (isSingleHouse1Household : Bool) (fmvRatioPct housesOwned : Nat)
    (h : officialPrice ≤ basicDeduction isSingleHouse1Household) :
    cretTaxBase officialPrice isSingleHouse1Household fmvRatioPct = 0 ∧
    cretCalculatedTax (cretTaxBase officialPrice isSingleHouse1Household fmvRatioPct) housesOwned = 0 := by
  have hSub : officialPrice - basicDeduction isSingleHouse1Household = 0 := Nat.sub_eq_zero_of_le h
  have hBase : cretTaxBase officialPrice isSingleHouse1Household fmvRatioPct = 0 := by
    unfold cretTaxBase
    rw [hSub]
    simp
  refine ⟨hBase, ?_⟩
  rw [hBase]
  unfold cretCalculatedTax cretCalculatedTax2OrLess cretCalculatedTax3OrMore
  split <;> simp

/--
1세대 1주택자 고령자 공제율과 장기보유 공제율의 합산 공제율은 항상 80% 이하이다 (제9조제5항).
-/
theorem cret_combinedCredit_le_80pct (age holdingYears : Nat) :
    combinedCreditPct age holdingYears ≤ 80 := by
  unfold combinedCreditPct
  exact Nat.min_le_left 80 _

/--
직전 연도 세액이 존재하는 경우, 세부담 상한 적용 후 세액은 직전 연도 총세액상당액의 150%를
절대 초과하지 않는다 (제10조).
-/
theorem cret_burdenCap_preserves_150pct (currentTotalTax priorYearTotalTax : KRW)
    (hPrior : 0 < priorYearTotalTax) :
    applyBurdenCap currentTotalTax priorYearTotalTax ≤ priorYearTotalTax * 150 / 100 := by
  unfold applyBurdenCap
  have hNe : priorYearTotalTax ≠ 0 := Nat.ne_of_gt hPrior
  simp only [hNe, ↓reduceIte]
  exact Nat.min_le_right currentTotalTax (priorYearTotalTax * 150 / 100)

/--
구체적 반례·경계 검증: 만 70세 이상(40%)·15년 이상 보유(50%)인 경우 단순 합계는 90%이나
제9조제5항 한도에 의해 80%로 제한된다.
-/
theorem cret_senior_longTerm_80pct_cap_witness :
    seniorCreditPct 70 + longTermCreditPct 15 = 90 ∧
    combinedCreditPct 70 15 = 80 := by
  decide

/--
구체적 공제 검증: 공시가격 15억 원 주택에 대해 1세대 1주택 단독명의(12억 공제)는 과세표준 1.8억 원
(공정시장가액비율 60%), 일반 1주택자(9억 공제)는 과세표준 3.6억 원이 된다.
-/
theorem cret_15eok_single_vs_general_witness :
    cretTaxBase 1_500_000_000 true 60 = 180_000_000 ∧
    cretTaxBase 1_500_000_000 false 60 = 360_000_000 ∧
    cretCalculatedTax (cretTaxBase 1_500_000_000 true 60) 1 = 900_000 ∧
    cretCalculatedTax (cretTaxBase 1_500_000_000 false 60) 1 = 1_920_000 := by
  decide

end FormalizeLawKR.Tax.PropertyTax
