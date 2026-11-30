import FormalizeLawKR.Types

namespace FormalizeLawKR.CapitalMarkets

/-!
# 자본시장법·상법 시행령 — 공모(50인)·소액공모(30억 원)·대규모 상장법인 지배구조(2조 원)

공식 현행 법령(`자본시장법` `2026-11-13` 시행, `동법 시행령` `2026-11-13` 시행,
`상법` `2026-09-10` 시행, `상법 시행령` `2026-07-23` 시행)의 3대 발행·지배구조 문턱을 형식화한다:

1. **공모(모집·매출) vs 사모 50인 기준** (`자본시장법 제9조제7항~제9항`, `시행령 제11조`)
2. **소액공모(증권신고서 제출 면제) 한도 30억 원 미만** (`자본시장법 제119조제1항`, `제130조`, `시행령 제120조제1항` `2026. 7. 28.` 개정 반영)
3. **자산총액 2조 원 이상 대규모 상장법인 지배구조 의무** (`상법 제542조의8제1항 단서`, `제542조의11제1항`, `상법 시행령 제34조제2항`, `제37조제1항`, `자본시장법 제165조의20`)
-/

-- ============================================================================
-- A. 공모 vs 사모 50인 기준 (자본시장법 제9조제7항~제9항, 시행령 제11조)
-- ============================================================================

/-- 모집·매출(공모) 성립 인원 기준 (`자본시장법 제9조제7항·제9항`): 합산 대상 청약 권유 상대방 50인 이상. -/
def publicOfferingThresholdCount : Nat := 50

/-- 공모(모집·매출) 해당 여부 (`자본시장법 제9조제7항·제9항`, `시행령 제11조제1항`):
과거 6개월간 비공모 청약 권유 대상자(전문투자자·연고자 등 제외)를 합산하여 `offereeCount ≥ 50`이면 공모. -/
def isPublicOffering (offereeCount : Nat) : Bool :=
  decide (offereeCount ≥ 50)

/-- 사모 해당 여부 (`자본시장법 제9조제8항`): 신규 발행 증권의 청약 권유로서 모집에 해당하지 아니하는 경우. -/
def isPrivatePlacement (offereeCount : Nat) : Bool :=
  !isPublicOffering offereeCount

/-- 49명(사모) vs 50명(공모) 50인 문턱 절벽(cliff) 실증 정리. -/
theorem publicOffering_50_cliff_witness :
    isPublicOffering 49 = false ∧ isPublicOffering 50 = true := by
  decide

/-- 사모는 합산 청약 권유 대상자 수가 50인 미만인 경우와 동치이다. -/
theorem privatePlacement_iff_lt_50 (offereeCount : Nat) :
    isPrivatePlacement offereeCount = true ↔ offereeCount < 50 := by
  unfold isPrivatePlacement isPublicOffering
  simp [Nat.not_le]

-- ============================================================================
-- B. 소액공모 면제 한도 30억 원 미만 (자본시장법 제119조·제130조, 시행령 제120조·제137조)
-- ============================================================================

/-- 증권신고서 제출 기준 금액 (`자본시장법 시행령 제120조제1항제1호·제2호`, `2026. 7. 28.` 개정): 30억 원. -/
def smallOfferingCapKRW : KRW := 3_000_000_000

/-- 일반 증권의 소액공모(증권신고서 제출 면제) 해당 여부 (`자본시장법 제119조제1항`, `제130조제1항`, `시행령 제120조제1항`):
당해 모집·매출가액과 과거 1년 이내 미신고 모집·매출가액 합계액이 30억 원 미만인 경우 면제(법 제130조·시행령 제137조 소액공모 공시조치 적용). -/
def isSmallOfferingExempt (aggregateOfferingKRW : KRW) : Bool :=
  decide (aggregateOfferingKRW < 3_000_000_000)

/-- 증권신고서 제출 의무 여부 (`자본시장법 시행령 제120조제1항제1호~제3호`):
투자계약증권·투자성 상품 증권·자산유동화 수익증권(`제3호`)이거나 합계액이 `30억 원` 이상인 경우 증권신고서 제출 필수. -/
def requiresSecuritiesRegistration (aggregateOfferingKRW : KRW) (isSpecialExcludedSecurity : Bool) : Bool :=
  decide (isSpecialExcludedSecurity = true ∨ aggregateOfferingKRW ≥ 3_000_000_000)

/-- 소액공모 한도(29억 9,999만 9,999원 면제 vs 30억 원 신고서 필수) 경계 실증 정리. -/
theorem smallOffering_cliff_witness :
    isSmallOfferingExempt 2_999_999_999 = true ∧ isSmallOfferingExempt 3_000_000_000 = false := by
  decide

/-- 일반 증권(`isSpecialExcludedSecurity = false`)의 소액공모 면제는 증권신고서 제출 의무의 정확한 여집합이다. -/
theorem smallOffering_iff_not_reg_for_general (aggregateOfferingKRW : KRW) :
    isSmallOfferingExempt aggregateOfferingKRW = !requiresSecuritiesRegistration aggregateOfferingKRW false := by
  unfold isSmallOfferingExempt requiresSecuritiesRegistration
  by_cases h : aggregateOfferingKRW < 3_000_000_000
  · have hge : ¬ (aggregateOfferingKRW ≥ 3_000_000_000) := Nat.not_le_of_gt h
    simp [h, hge]
  · have hge : aggregateOfferingKRW ≥ 3_000_000_000 := Nat.le_of_not_lt h
    simp [h, hge]

/-- 투자계약증권 등(`시행령 제120조제1항제3호`)은 합계액과 무관하게 증권신고서 제출 대상이다. -/
theorem specialSecurity_never_exempt (aggregateOfferingKRW : KRW) :
    requiresSecuritiesRegistration aggregateOfferingKRW true = true := by
  unfold requiresSecuritiesRegistration
  simp

-- ============================================================================
-- C. 대규모 상장법인 지배구조 특례 (자산총액 2조 원 이상)
-- ============================================================================

/-- 대규모 상장법인 자산총액 문턱 (`상법 시행령 제34조제2항`, `제37조제1항`, `자본시장법 제165조의20`): 2조 원. -/
def largeListedAssetsThresholdKRW : KRW := 2_000_000_000_000

/-- 감사위원회 설치 의무 여부 (`상법 제542조의11제1항`, `상법 시행령 제37조제1항`):
최근 사업연도 말 현재 자산총액 2조 원 이상인 상장회사는 감사위원회를 설치하여야 한다(법령상 제외법인 제외). -/
def requiresAuditCommittee (assetsKRW : KRW) : Bool :=
  decide (assetsKRW ≥ 2_000_000_000_000)

/-- 독립이사(종전 사외이사) 3명 이상 및 과반수 의무 여부 (`상법 제542조의8제1항 단서`, `상법 시행령 제34조제2항`). -/
def requiresMajorityIndependentDirectors (assetsKRW : KRW) : Bool :=
  decide (assetsKRW ≥ 2_000_000_000_000)

/-- 이사회 성별 구성 다양성 특례 의무 여부 (`자본시장법 제165조의20`):
자산총액 2조 원 이상 주권상장법인은 이사 전원을 특정 성(性)으로 구성할 수 없다. -/
def requiresBoardGenderDiversity (assetsKRW : KRW) : Bool :=
  decide (assetsKRW ≥ 2_000_000_000_000)

/-- 대규모 상장법인 이사회 요건 충족 여부 (`상법 제542조의8제1항 단서`):
독립이사 수가 3명 이상이고(`independentDirectors ≥ 3`), 이사 총수의 과반수(`independentDirectors * 2 > totalDirectors`)여야 한다. -/
def satisfiesLargeListedBoard (totalDirectors independentDirectors : Nat) : Bool :=
  decide (independentDirectors ≤ totalDirectors ∧ independentDirectors ≥ 3 ∧ independentDirectors * 2 > totalDirectors)

/-- 자산총액 2조 원 문턱(1조 9,999억 9,999만 9,999원 vs 2조 원) 경계 실증 정리. -/
theorem auditCommittee_2T_cliff_witness :
    requiresAuditCommittee 1_999_999_999_999 = false ∧
    requiresAuditCommittee 2_000_000_000_000 = true := by
  decide

/-- 자산총액 2조 원 이상에 도달하면 감사위원회·독립이사 과반수·성별 다양성 의무가 동시에 발동한다. -/
theorem largeListed_triggers_all_three (assetsKRW : KRW) (h : assetsKRW ≥ 2_000_000_000_000) :
    requiresAuditCommittee assetsKRW = true ∧
    requiresMajorityIndependentDirectors assetsKRW = true ∧
    requiresBoardGenderDiversity assetsKRW = true := by
  unfold requiresAuditCommittee requiresMajorityIndependentDirectors requiresBoardGenderDiversity
  simp [h]

/-- 과반수(초과) 요건 경계 실증: 이사 5인 중 2인 미충족, 3인 충족; 이사 4인 중 2인(정확히 50%) 미충족. -/
theorem largeListedBoard_5_3_witness :
    satisfiesLargeListedBoard 5 2 = false ∧
    satisfiesLargeListedBoard 5 3 = true ∧
    satisfiesLargeListedBoard 4 2 = false := by
  decide

end FormalizeLawKR.CapitalMarkets
