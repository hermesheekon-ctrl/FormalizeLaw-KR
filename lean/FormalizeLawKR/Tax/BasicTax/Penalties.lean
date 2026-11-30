import FormalizeLawKR.Types

namespace FormalizeLawKR.Tax.BasicTax

-- ============================================================================
-- 국세기본법 제47조의2·제47조의3·제48조 (2026년 10월 2일 시행 현행):
-- 무신고가산세(20%/40%), 과소신고가산세(10%/40%),
-- 수정신고 감면(제48조제2항제1호: 90/75/50/30/20/10%) 및
-- 기한후신고 감면(제48조제2항제2호: 50/30/20%)
-- ============================================================================

/-- 가산세 유형: 무신고가산세(제47조의2) 또는 과소·초과환급신고가산세(제47조의3). -/
inductive PenaltyKind where
  | nonFiling
  | underReporting
  deriving Repr, DecidableEq

/--
국세기본법 제47조의2제1항(무신고가산세) 기본 가산세율(%):
- 일반 무신고(제2호): 20%
- 부정행위 무신고(제1호): 40% (역외거래 부정행위는 60%)
-/
def nonFilingRatePct (isFraudulent : Bool) : Nat :=
  if isFraudulent then 40 else 20

/--
국세기본법 제47조의3제1항(과소신고·초과환급신고가산세) 기본 가산세율(%):
- 일반 과소신고(제2호): 10%
- 부정행위 과소신고(제1호가목): 40% (역외거래 부정행위는 60%)
-/
def underReportingRatePct (isFraudulent : Bool) : Nat :=
  if isFraudulent then 40 else 10

/-- 가산세 유형 및 부정행위 여부에 따른 기본 가산세율(%). -/
def basePenaltyRatePct (kind : PenaltyKind) (isFraudulent : Bool) : Nat :=
  match kind with
  | .nonFiling => nonFilingRatePct isFraudulent
  | .underReporting => underReportingRatePct isFraudulent

/-- 감면 적용 전 산출 가산세액. -/
def rawPenalty (kind : PenaltyKind) (isFraudulent : Bool) (underpaidTax : KRW) : KRW :=
  underpaidTax * basePenaltyRatePct kind isFraudulent / 100

/--
국세기본법 제48조제2항제1호(수정신고 감면율, %):
법정신고기한 경과 후 수정신고 기간(`monthsAfterDeadline`, 월 단위)에 따라:
- 1개월 이내 (가목): 90%
- 1개월 초과 3개월 이내 (나목): 75%
- 3개월 초과 6개월 이내 (다목): 50%
- 6개월 초과 1년 이내 (라목): 30%
- 1년 초과 1년 6개월 이내 (마목): 20%
- 1년 6개월 초과 2년 이내 (바목): 10%
- 2년 초과: 0%
-/
def amendedReductionPct (monthsAfterDeadline : Nat) : Nat :=
  if monthsAfterDeadline ≤ 1 then 90
  else if monthsAfterDeadline ≤ 3 then 75
  else if monthsAfterDeadline ≤ 6 then 50
  else if monthsAfterDeadline ≤ 12 then 30
  else if monthsAfterDeadline ≤ 18 then 20
  else if monthsAfterDeadline ≤ 24 then 10
  else 0

/--
국세기본법 제48조제2항제2호(기한 후 신고 감면율, %):
법정신고기한 경과 후 기한 후 신고 기간(`monthsAfterDeadline`, 월 단위)에 따라:
- 1개월 이내 (가목): 50%
- 1개월 초과 3개월 이내 (나목): 30%
- 3개월 초과 6개월 이내 (다목): 20%
- 6개월 초과: 0%
-/
def lateFilingReductionPct (monthsAfterDeadline : Nat) : Nat :=
  if monthsAfterDeadline ≤ 1 then 50
  else if monthsAfterDeadline ≤ 3 then 30
  else if monthsAfterDeadline ≤ 6 then 20
  else 0

/--
부정행위 배제 정책을 포함한 실효 가산세 감면율(%).
부정행위(`isFraudulent = true`)인 경우 감면율 `0%`를 적용하고,
그 외에는 무신고(기한 후 신고) 또는 과소신고(수정신고)의 법정 감면율표를 적용한다.
-/
def effectiveReductionPct (kind : PenaltyKind) (isFraudulent : Bool)
    (monthsAfterDeadline : Nat) : Nat :=
  if isFraudulent then
    0
  else
    match kind with
    | .nonFiling => lateFilingReductionPct monthsAfterDeadline
    | .underReporting => amendedReductionPct monthsAfterDeadline

/-- 감면 적용 후 최종 납부할 가산세액. -/
def netPenalty (kind : PenaltyKind) (isFraudulent : Bool)
    (monthsAfterDeadline : Nat) (underpaidTax : KRW) : KRW :=
  let base := rawPenalty kind isFraudulent underpaidTax
  base - base * effectiveReductionPct kind isFraudulent monthsAfterDeadline / 100

-- ============================================================================
-- 핵심 정리 및 증명 (Key Theorems)
-- ============================================================================

/--
부정행위(`isFraudulent = true`)의 경우 감면율은 항상 `0%`이며,
최종 가산세는 무신고·과소신고 모두 온전한 `40%` 세율(`underpaidTax * 40 / 100`)이 적용된다.
-/
theorem fraudulent_penalty_no_reduction
    (kind : PenaltyKind) (monthsAfterDeadline : Nat) (underpaidTax : KRW) :
    effectiveReductionPct kind true monthsAfterDeadline = 0 ∧
    netPenalty kind true monthsAfterDeadline underpaidTax = underpaidTax * 40 / 100 := by
  have hRed : effectiveReductionPct kind true monthsAfterDeadline = 0 := by
    unfold effectiveReductionPct
    rfl
  refine ⟨hRed, ?_⟩
  unfold netPenalty rawPenalty basePenaltyRatePct nonFilingRatePct underReportingRatePct
  rw [hRed]
  cases kind <;> simp

/--
수정신고 감면율 단조감소(antitone):
신고 시점이 늦어질수록(`m1 ≤ m2`) 감면율은 절대 증가하지 않는다 (`제48조제2항제1호`).
-/
theorem amended_reduction_antitone (m1 m2 : Nat) (h : m1 ≤ m2) :
    amendedReductionPct m2 ≤ amendedReductionPct m1 := by
  unfold amendedReductionPct
  repeat (split <;> try omega)

/--
기한 후 신고 감면율 단조감소(antitone):
신고 시점이 늦어질수록(`m1 ≤ m2`) 감면율은 절대 증가하지 않는다 (`제48조제2항제2호`).
-/
theorem late_filing_reduction_antitone (m1 m2 : Nat) (h : m1 ≤ m2) :
    lateFilingReductionPct m2 ≤ lateFilingReductionPct m1 := by
  unfold lateFilingReductionPct
  repeat (split <;> try omega)

/--
구체적 경계 검증: 미납세액 `1,000만 원` 과소신고 시
1개월 이내 수정신고는 `90%` 감면되어 `100,000원`인 반면,
부정행위 과소신고는 감면 없이 `4,000,000원`(`40%`)이 부과된다.
-/
theorem penalty_general_amended_1mo_vs_fraud_witness :
    netPenalty .underReporting false 1 10_000_000 = 100_000 ∧
    netPenalty .underReporting true 1 10_000_000 = 4_000_000 := by
  decide

end FormalizeLawKR.Tax.BasicTax
