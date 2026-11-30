import FormalizeLawKR.Types
import FormalizeLawKR.Tax.IncomeTax.Rates
import FormalizeLawKR.Tax.CapitalGains.HighValueHome

namespace FormalizeLawKR.Tax.CapitalGains

/--
소득세법 시행령 제155조 제1항: 일시적 2주택 비과세 특례 요건 판정 (일반 3년 유예 기준).
종전의 주택을 취득한 날부터 1년 이상이 지난 후 신규 주택을 취득하고,
신규 주택을 취득한 날부터 3년(조정대상지역 내 종전·신규 주택 취득 시에도 2023.1.12 개정 후 3년) 이내에
종전의 주택을 양도하는 경우 1세대 1주택으로 본다.
-/
def isTempTwoHouseExempt (yearsOldBeforeNew disposalYearsAfterNew : Nat) : Bool :=
  decide (yearsOldBeforeNew ≥ 1 ∧ disposalYearsAfterNew ≤ 3)

/--
소득세법 시행령 제155조 제5항 (2024.11.12 개정): 혼인합가 2주택 비과세 특례.
1주택 보유자 간 혼인(또는 60세 이상 직계존속 동거봉양 무주택자와의 혼인)으로
1세대 2주택이 된 경우 혼인한 날부터 10년 이내에 먼저 양도하는 주택은 1세대 1주택으로 본다.
-/
def isMarriageTwoHouseExempt (yearsSinceMarriage : Nat) : Bool :=
  decide (yearsSinceMarriage ≤ 10)

/--
겸용주택(주택과 주택 외의 부분이 복합된 건물) 양도차익 산정 입력 명세.
-/
structure MixedUseInput where
  salePrice : KRW
  acquisitionCost : KRW
  residentialArea : Nat
  commercialArea : Nat
  isOneHouseExemptEligible : Bool
  deriving Repr, DecidableEq

/--
소득세법 시행령 제154조 제3항 · 제156조 제2항 · 제160조 제1항에 따른 겸용주택 과세대상 양도차익.
- 1세대 1주택 비과세 요건 충족 + 총 양도가액 12억원 이하 + 주택 연면적 > 주택 외 연면적:
  건물 전부를 주택으로 보아 전액 비과세(`0`).
- 총 양도가액 12억원 초과(고가주택):
  주택 연면적이 더 넓더라도 `시행령 제160조 제1항`에 따라 주택 외 부분은 주택으로 보지 않으므로,
  주택 부분만 12억원 초과 안분 과세하고 주택 외(상가) 부분의 양도차익은 전액(`100%`) 과세한다.
- 주택 연면적 ≤ 주택 외 연면적:
  `시행령 제154조 제3항 단서`에 따라 주택 외 부분은 주택으로 보지 않아 상가분 양도차익은 전액 과세한다.
-/
def mixedUseTaxableGain (inp : MixedUseInput) : KRW :=
  let totalArea := inp.residentialArea + inp.commercialArea
  let totalGain := inp.salePrice - inp.acquisitionCost
  if inp.isOneHouseExemptEligible then
    if inp.salePrice ≤ highValueThreshold ∧ inp.residentialArea > inp.commercialArea then
      0
    else if totalArea > 0 then
      let resSale := inp.salePrice * inp.residentialArea / totalArea
      let resGain := totalGain * inp.residentialArea / totalArea
      let commGain := totalGain * inp.commercialArea / totalArea
      let resTaxable :=
        if resSale > highValueThreshold then
          resGain * (resSale - highValueThreshold) / resSale
        else
          0
      resTaxable + commGain
    else
      0
  else
    totalGain

/-- 종전 주택 1년 이상 보유 후 신규 주택 취득일로부터 3년 이내 양도 시 일시적 2주택 비과세 요건을 충족한다. -/
theorem tempTwoHouse_exempt_within_3yr (oldYrs dispYrs : Nat)
    (hOld : oldYrs ≥ 1) (hDisp : dispYrs ≤ 3) :
    isTempTwoHouseExempt oldYrs dispYrs = true := by
  unfold isTempTwoHouseExempt
  simp [hOld, hDisp]

/-- 혼인한 날부터 10년 이내 먼저 양도하는 주택은 혼인합가 2주택 특례 요건을 충족한다. -/
theorem marriageTwoHouse_exempt_within_10yr (yrs : Nat) (h : yrs ≤ 10) :
    isMarriageTwoHouseExempt yrs = true := by
  unfold isMarriageTwoHouseExempt
  simp [h]

/--
소득세법 시행령 제154조 제3항 본문:
1세대 1주택 비과세 요건을 충족하고, 양도가액이 12억원 이하이며, 주택 연면적이 주택 외 연면적보다 크면
건물 전부를 주택으로 의제하여 과세대상 양도차익이 0원이다.
-/
theorem mixedUse_deemed_all_residential_below_12Eok (inp : MixedUseInput)
    (hExempt : inp.isOneHouseExemptEligible = true)
    (hPrice : inp.salePrice ≤ highValueThreshold)
    (hArea : inp.residentialArea > inp.commercialArea) :
    mixedUseTaxableGain inp = 0 := by
  unfold mixedUseTaxableGain
  simp [hExempt, hPrice, hArea]

/--
겸용주택 12억원 경계 절벽 증인:
주택 60㎡ · 상가 40㎡ · 취득가액 6억원 · 1세대 1주택 비과세 요건 충족 건물에서
양도가액이 `12억원`이면 전액 비과세(`0원`)이지만,
양도가액이 `12억 1,000만원`(+1,000만원)으로 12억원을 초과하는 순간
상가분 전체(40%)가 과세대상으로 전환되어 과세대상 양도차익이 `2억 4,400만원`(≥ 2억 4,000만원)으로 급등한다.
-/
private def mixedUseBelow12Eok : MixedUseInput :=
  { salePrice := 1_200_000_000
    acquisitionCost := 600_000_000
    residentialArea := 60
    commercialArea := 40
    isOneHouseExemptEligible := true }

private def mixedUseAbove12Eok : MixedUseInput :=
  { salePrice := 1_210_000_000
    acquisitionCost := 600_000_000
    residentialArea := 60
    commercialArea := 40
    isOneHouseExemptEligible := true }

theorem mixedUse_12eok_cliff_witness :
    mixedUseTaxableGain mixedUseBelow12Eok = 0 ∧
      mixedUseTaxableGain mixedUseAbove12Eok ≥ 240_000_000 := by
  decide

end FormalizeLawKR.Tax.CapitalGains
