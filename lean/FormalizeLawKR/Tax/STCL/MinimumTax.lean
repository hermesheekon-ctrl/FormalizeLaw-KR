import FormalizeLawKR.Types

namespace FormalizeLawKR.Tax.STCL

-- ============================================================================
-- 조세특례제한법 제127조: 중복지원의 배제 (당기 감면 vs 당기 투자세액공제)
-- ============================================================================

/-- 조세특례제한법 제127조 세액감면·세액공제 신고 선택 명세. -/
structure StclFilingChoice where
  claimsCurrentExemption : Bool
  claimsCurrentInvestmentCredit : Bool
  claimsPriorCarryforward : Bool
  deriving Repr, DecidableEq

/--
조세특례제한법 제127조 중복지원 배제 적법성 조건.
동일 과세연도의 당기 세액감면과 당기 투자세액공제는 동시에 적용받을 수 없으나,
전기 이월 세액공제는 당기 감면과 병존 가능하다.
-/
def validStclChoice (c : StclFilingChoice) : Prop :=
  ¬ (c.claimsCurrentExemption = true ∧ c.claimsCurrentInvestmentCredit = true)

instance (c : StclFilingChoice) : Decidable (validStclChoice c) :=
  inferInstanceAs (Decidable (¬ (c.claimsCurrentExemption = true ∧ c.claimsCurrentInvestmentCredit = true)))

/-- 당기 세액감면 적용 과세연도에도 전기 이월 세액공제는 중복배제 없이 공제 가능하다. -/
theorem prior_carryforward_coexists_with_exemption :
    validStclChoice
      { claimsCurrentExemption := true
        claimsCurrentInvestmentCredit := false
        claimsPriorCarryforward := true } := by
  decide

-- ============================================================================
-- 조세특례제한법 제132조: 최저한세 (Minimum Tax)
-- ============================================================================

/-- 조세특례제한법 제132조 최저한세 적용 입력 명세. -/
structure AmtInput where
  taxBeforeStcl : KRW
  amtFloor : KRW
  amtSubjectCredit : KRW
  deriving Repr, DecidableEq

/-- 조세특례제한법 제132조 최저한세 적용 산출 결과. -/
structure AmtResult where
  maxAllowed : KRW
  appliedCredit : KRW
  disallowedCarryforward : KRW
  taxAfterAmt : KRW
  deriving Repr, DecidableEq

/--
조세특례제한법 제132조 최저한세 적용 계산.
최저한세액(`amtFloor`) 미달을 방지하기 위해 공제 한도(`taxBeforeStcl - amtFloor`) 내에서만
공제를 허용하고, 배제된 금액은 이월액(`disallowedCarryforward`)으로 전환한다.
-/
def applyMinimumTax (inp : AmtInput) : AmtResult :=
  let maxAllowed := inp.taxBeforeStcl - inp.amtFloor
  let appliedCredit := min inp.amtSubjectCredit maxAllowed
  let disallowedCarryforward := inp.amtSubjectCredit - appliedCredit
  let taxAfterAmt := inp.taxBeforeStcl - appliedCredit
  { maxAllowed := maxAllowed
    appliedCredit := appliedCredit
    disallowedCarryforward := disallowedCarryforward
    taxAfterAmt := taxAfterAmt }

/-- 최저한세 이하의 산출세액이 아니더라도, 최저한세 적용 후 세액은 항상 최저한세액(`amtFloor`) 이상이다. -/
theorem amt_preserves_floor (inp : AmtInput) (h : inp.amtFloor ≤ inp.taxBeforeStcl) :
    (applyMinimumTax inp).taxAfterAmt ≥ inp.amtFloor := by
  unfold applyMinimumTax
  dsimp only
  have hle : min inp.amtSubjectCredit (inp.taxBeforeStcl - inp.amtFloor) ≤
      inp.taxBeforeStcl - inp.amtFloor := Nat.min_le_right _ _
  have hadd : inp.amtFloor + min inp.amtSubjectCredit (inp.taxBeforeStcl - inp.amtFloor) ≤
      inp.taxBeforeStcl := by
    calc
      inp.amtFloor + min inp.amtSubjectCredit (inp.taxBeforeStcl - inp.amtFloor)
        ≤ inp.amtFloor + (inp.taxBeforeStcl - inp.amtFloor) := Nat.add_le_add_left hle _
      _ = inp.taxBeforeStcl := Nat.add_sub_of_le h
  exact Nat.le_sub_of_add_le hadd

/-- 최저한세 적용 후 당기 공제액과 이월배제액의 합은 항상 신청 세액공제액과 같다(보존 법칙). -/
theorem amt_credit_conservation (inp : AmtInput) :
    (applyMinimumTax inp).appliedCredit + (applyMinimumTax inp).disallowedCarryforward =
      inp.amtSubjectCredit := by
  unfold applyMinimumTax
  dsimp only
  exact Nat.add_sub_of_le (Nat.min_le_left _ _)

-- ============================================================================
-- 조세특례제한법 제144조: 세액공제액의 이월공제 (FIFO 선입선출)
-- ============================================================================

/--
조세특례제한법 제144조 이월세액공제 선입선출(FIFO) 차감 계산.
가장 먼저 발생한 이월분(`head`)부터 공제한도(`cap`) 내에서 순차 차감하여
`(총 사용 공제액, 잔여 이월공제 큐)`를 반환한다.
-/
def applyCarryforwardFIFO (cap : KRW) : List KRW → KRW × List KRW
  | [] => (0, [])
  | head :: tail =>
    let used := min head cap
    let remHead := head - used
    let (tailUsed, remTail) := applyCarryforwardFIFO (cap - used) tail
    (used + tailUsed, remHead :: remTail)

/-- 이월공제 FIFO 차감에서 사용액과 잔여 이월액 총합은 항상 기존 이월액 총합과 일치한다. -/
theorem fifo_conservation (cap : KRW) (queue : List KRW) :
    (applyCarryforwardFIFO cap queue).1 + (applyCarryforwardFIFO cap queue).2.sum = queue.sum := by
  induction queue generalizing cap with
  | nil =>
    simp [applyCarryforwardFIFO]
  | cons head tail ih =>
    simp only [applyCarryforwardFIFO, List.sum_cons]
    have ih' := ih (cap - min head cap)
    cases hrec : applyCarryforwardFIFO (cap - min head cap) tail with
    | mk tailUsed remTail =>
      rw [hrec] at ih'
      dsimp only at ih' ⊢
      have hhead : min head cap + (head - min head cap) = head :=
        Nat.add_sub_of_le (Nat.min_le_left head cap)
      rw [Nat.add_assoc, Nat.add_left_comm tailUsed (head - min head cap) remTail.sum,
        ← Nat.add_assoc (min head cap) (head - min head cap), hhead, ih']

/-- 이월공제 FIFO 차감의 총 사용 공제액은 항상 공제한도(`cap`) 이하이다. -/
theorem fifo_used_le_cap (cap : KRW) (queue : List KRW) :
    (applyCarryforwardFIFO cap queue).1 ≤ cap := by
  induction queue generalizing cap with
  | nil =>
    simp [applyCarryforwardFIFO]
  | cons head tail ih =>
    simp only [applyCarryforwardFIFO]
    have ih' := ih (cap - min head cap)
    cases hrec : applyCarryforwardFIFO (cap - min head cap) tail with
    | mk tailUsed remTail =>
      rw [hrec] at ih'
      dsimp only at ih' ⊢
      calc
        min head cap + tailUsed ≤ min head cap + (cap - min head cap) :=
          Nat.add_le_add_left ih' _
        _ = cap := Nat.add_sub_of_le (Nat.min_le_right head cap)

-- ============================================================================
-- 농어촌특별세법 제5조: 감면세액에 대한 농어촌특별세 (20%)
-- ============================================================================

/--
농어촌특별세법 제5조 제1항 제1호 농어촌특별세 산출.
비과세 대상이 아닌 조특법상 감면·세액공제 절감세액에 대해 20% 세율을 적용한다.
-/
def ruralDevelopmentTax (taxSaved : KRW) (isExempt : Bool) : KRW :=
  if isExempt then 0 else taxSaved * 20 / 100

/-- 농어촌특별세는 항상 절감세액의 20% 이하이다. -/
theorem ruralDevelopmentTax_le_20pct (taxSaved : KRW) (isExempt : Bool) :
    ruralDevelopmentTax taxSaved isExempt ≤ taxSaved * 20 / 100 := by
  unfold ruralDevelopmentTax
  cases isExempt <;> simp

-- ============================================================================
-- 통합 실증 사례 (최저한세 + FIFO 이월공제 + 농어촌특별세 파이프라인)
-- ============================================================================

/--
통합 검증 사례:
1. 최저한세 전 산출세액 1억원, 최저한세액 7천만원, 당기 세액공제 1천만원 → 한도 3천만원 중 1천만원 전액 공제, 잔여 한도 2천만원.
2. 전기 이월공제 큐 `[1,500만원, 1,000만원]`을 잔여 한도 2천만원에 FIFO 적용 → 총 2천만원 공제, 잔여 `[0원, 500만원]`.
3. 총 절감세액 3천만원(비과세 아님)에 대한 농어촌특별세 20% → 600만원.
-/
theorem stcl_pipeline_worked_example :
    let amt := applyMinimumTax
      { taxBeforeStcl := 100_000_000
        amtFloor := 70_000_000
        amtSubjectCredit := 10_000_000 }
    let remainingCap := amt.maxAllowed - amt.appliedCredit
    let fifo := applyCarryforwardFIFO remainingCap [15_000_000, 10_000_000]
    let totalSaved := amt.appliedCredit + fifo.1
    let rdt := ruralDevelopmentTax totalSaved false
    amt.appliedCredit = 10_000_000 ∧
      amt.disallowedCarryforward = 0 ∧
      fifo.1 = 20_000_000 ∧
      fifo.2 = [0, 5_000_000] ∧
      rdt = 6_000_000 := by
  decide

end FormalizeLawKR.Tax.STCL
