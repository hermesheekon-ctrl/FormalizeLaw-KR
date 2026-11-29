import FormalizeLawKR.Types

namespace FormalizeLawKR.Tax.IncomeTax

-- ============================================================================
-- A. Dependent Cascade Disqualification (부양가족 소득요건 연쇄 실격 불변식)
-- ============================================================================

/-- 연말정산 부양가족 공제 판정용 프로필. -/
structure DependentProfile where
  annualIncomeAmount : KRW
  isWageOnly : Bool
  grossWage : KRW
  medicalExpense : KRW
  educationExpense : KRW
  insurancePremium : KRW
  creditCardSpend : KRW
  donation : KRW
  deriving Repr, DecidableEq

/--
소득세법 제50조·제59조의4 부양가족 소득요건 판정.
근로소득만 있는 경우 총급여 500만원 이하, 그 외의 경우 연간 소득금액 합계액 100만원 이하.
-/
def isIncomeEligible (d : DependentProfile) : Bool :=
  if d.isWageOnly then
    decide (d.grossWage ≤ 5_000_000)
  else
    decide (d.annualIncomeAmount ≤ 1_000_000)

/-- 부양가족 관련 공제 가능 금액 판정 결과. -/
structure DependentClaimResult where
  basicPersonal : KRW
  insuranceEligible : KRW
  educationEligible : KRW
  creditCardEligible : KRW
  donationEligible : KRW
  medicalEligible : KRW
  deriving Repr, DecidableEq

/--
부양가족별 공제 가능 항목 산정.
소득요건 미충족 시 기본공제·보험료·교육비·신용카드·기부금은 모두 연쇄 실격(0원)되나,
의료비 세액공제는 소득세법 제59조의4 제2항에 따라 소득·연령 제한 없이 공제 대상이 유지된다.
-/
def evaluateDependentClaims (d : DependentProfile) : DependentClaimResult :=
  if isIncomeEligible d then
    { basicPersonal := 1_500_000
      insuranceEligible := d.insurancePremium
      educationEligible := d.educationExpense
      creditCardEligible := d.creditCardSpend
      donationEligible := d.donation
      medicalEligible := d.medicalExpense }
  else
    { basicPersonal := 0
      insuranceEligible := 0
      educationEligible := 0
      creditCardEligible := 0
      donationEligible := 0
      medicalEligible := d.medicalExpense }

/-- 부양가족 소득요건 미충족 시 소득요건 연동 5개 공제 항목이 모두 0원으로 연쇄 실격된다. -/
theorem dependent_cascade_disqualification (d : DependentProfile)
    (h : isIncomeEligible d = false) :
    let res := evaluateDependentClaims d
    res.basicPersonal = 0 ∧
    res.insuranceEligible = 0 ∧
    res.educationEligible = 0 ∧
    res.creditCardEligible = 0 ∧
    res.donationEligible = 0 := by
  simp [evaluateDependentClaims, h]

/-- 소득세법 제59조의4 제2항: 부양가족 의료비는 소득요건 충족 여부와 무관하게 항상 유지된다. -/
theorem dependent_medical_exempt_from_income_limit (d : DependentProfile) :
    (evaluateDependentClaims d).medicalEligible = d.medicalExpense := by
  unfold evaluateDependentClaims
  split <;> rfl

-- ============================================================================
-- B. Deduction Overlap & Medical Netting (중복배제 매트릭스 & 실손보험 차감)
-- ============================================================================

/-- 연말정산 주요 공제 항목 식별자 (중복적용 판정용). -/
inductive DeductionItem where
  | medical
  | preschoolAcademy
  | creditCard
  | monthlyRent
  | jeonseLoan
  deriving Repr, DecidableEq

/--
동일 지출에 대한 공제 항목 간 중복적용 허용 여부 매트릭스.
- 의료비 + 신용카드: 허용 (`true`)
- 취학 전 아동 학원비(교육비) + 신용카드: 허용 (`true`)
- 월세 세액공제 + 주택임차차입금 원리금상환액 소득공제: 금지 (`false`)
- 월세 세액공제 + 신용카드 소득공제: 금지 (`false`)
-/
def allowsDoubleDip (a b : DeductionItem) : Bool :=
  match a, b with
  | .medical, .creditCard | .creditCard, .medical => true
  | .preschoolAcademy, .creditCard | .creditCard, .preschoolAcademy => true
  | _, _ => false

/-- 중복적용 허용 여부는 대칭적이다. -/
theorem doubleDip_symmetric (a b : DeductionItem) :
    allowsDoubleDip a b = allowsDoubleDip b a := by
  cases a <;> cases b <;> rfl

/-- 의료비 세액공제와 신용카드 등 소득공제는 중복적용이 허용된다. -/
theorem doubleDip_medical_creditCard :
    allowsDoubleDip .medical .creditCard = true := by
  rfl

/-- 월세 세액공제와 주택임차차입금 원리금상환액 소득공제는 중복적용이 금지된다. -/
theorem doubleDip_rent_jeonse_forbidden :
    allowsDoubleDip .monthlyRent .jeonseLoan = false := by
  rfl

/-- 주택자금(월세·전세자금대출) 신고 내역. -/
structure HousingFiling where
  claimsMonthlyRent : Bool
  claimsJeonseLoan : Bool
  deriving Repr, DecidableEq

/-- 적법한 주택자금 신고는 월세 세액공제와 전세자금대출 소득공제를 동시에 청구할 수 없다. -/
def validHousingFiling (h : HousingFiling) : Prop :=
  ¬ (h.claimsMonthlyRent = true ∧ h.claimsJeonseLoan = true)

/--
의료비 세액공제 대상 순지출액 산정 (소득세법 시행령 제118조의5).
총 지출 의료비에서 실손의료보험금 수령액과 본인부담상한제 사후환급금을 차감한다.
-/
def netMedicalExpense (gross indemnityRefund capRefund : KRW) : KRW :=
  gross - indemnityRefund - capRefund

/-- 실손보험금 및 본인부담상한제 환급금 차감 후 순의료비는 총 지출 의료비를 초과할 수 없다. -/
theorem netMedicalExpense_le_gross (gross indemnityRefund capRefund : KRW) :
    netMedicalExpense gross indemnityRefund capRefund ≤ gross := by
  unfold netMedicalExpense
  exact Nat.le_trans (Nat.sub_le _ _) (Nat.sub_le _ _)

-- ============================================================================
-- C. Marriage Neutrality vs. Household-Cap Marriage Penalty (혼인 중립성 & 가구합산 절벽)
-- ============================================================================

/--
조세특례제한법 제95조의3 혼인세액공제 (2024~2026년 혼인신고 시 1인당 50만원, 부부 합산 최대 100만원).
-/
def marriageTaxCredit (isFirstMarriage2024to2026 : Bool) : KRW :=
  if isFirstMarriage2024to2026 then 500_000 else 0

/-- 혼인세액공제 비불이익 불변식: 공제 적용 후 부부 합산 결정세액은 공제 전 합산세액 이하이다. -/
theorem marriage_credit_non_penalty (t1 t2 : KRW) :
    (t1 - marriageTaxCredit true) + (t2 - marriageTaxCredit true) ≤ t1 + t2 := by
  exact Nat.add_le_add (Nat.sub_le _ _) (Nat.sub_le _ _)

/--
소득 상한 기반 정책 지원 대상 인원수 산정.
- 미혼(`isMarried = false`): 각자 소득이 개인 상한(`indivCap`) 이하이면 개별 수혜 (최대 2명).
- 기혼(`isMarried = true`): 부부 합산 소득이 가구 상한(`householdCap`) 이하일 때만 2명 모두 수혜, 초과 시 0명.
-/
def householdBenefitEligible (isMarried : Bool) (inc1 inc2 indivCap householdCap : KRW) : Nat :=
  if isMarried then
    if inc1 + inc2 ≤ householdCap then 2 else 0
  else
    (if inc1 ≤ indivCap then 1 else 0) + (if inc2 ≤ indivCap then 1 else 0)

/--
가구합산 혼인 페널티(marriage penalty) 반례:
각자 연소득 6,000만원(개인 상한 7,000만원 이하)인 두 사람은 미혼 시 2명 모두 수혜 가능하지만,
혼인 시 합산 소득 1억 2,000만원이 가구 상한 1억원을 초과하여 수혜 인원이 0명으로 급감한다.
-/
theorem household_cap_marriage_penalty_witness :
    ∃ inc1 inc2 indivCap householdCap : KRW,
      householdBenefitEligible false inc1 inc2 indivCap householdCap = 2 ∧
      householdBenefitEligible true inc1 inc2 indivCap householdCap = 0 := by
  refine ⟨60_000_000, 60_000_000, 70_000_000, 100_000_000, ?_⟩
  decide

end FormalizeLawKR.Tax.IncomeTax
