import FormalizeLawKR.Types

namespace FormalizeLawKR.Tax.CorporateTax

-- ============================================================================
-- 법인세법 제55조제1항제1호 (법률 제21217호, 2026-01-01 시행 현행):
-- 내국법인 4단계 초과누진세율 (10% / 20% / 22% / 25%) 및 속산표 동치
-- ============================================================================

/--
법인세법 제55조제1항제1호(2026년 시행 현행) 내국법인 4단계 초과누진세율 (누진단계 계산식):
- 2억 원 이하: 과세표준의 10%
- 2억 원 초과 200억 원 이하: 2천만 원 + (2억 원 초과분의 20%)
- 200억 원 초과 3,000억 원 이하: 39억 8천만 원 + (200억 원 초과분의 22%)
- 3,000억 원 초과: 655억 8천만 원 + (3,000억 원 초과분의 25%)
-/
def citProgressive (base : KRW) : KRW :=
  if base ≤ 200_000_000 then
    base * 10 / 100
  else if base ≤ 20_000_000_000 then
    20_000_000 + (base - 200_000_000) * 20 / 100
  else if base ≤ 300_000_000_000 then
    3_980_000_000 + (base - 20_000_000_000) * 22 / 100
  else
    65_580_000_000 + (base - 300_000_000_000) * 25 / 100

/--
법인세법 제55조제1항제1호 속산표 계산식.
과세표준에 구간 세율을 곱한 뒤 누진공제액(0 / 2천만 원 / 4억 2천만 원 / 94억 2천만 원)을 차감한다.
-/
def citQuickTable (base : KRW) : KRW :=
  if base ≤ 200_000_000 then
    base * 10 / 100
  else if base ≤ 20_000_000_000 then
    base * 20 / 100 - 20_000_000
  else if base ≤ 300_000_000_000 then
    base * 22 / 100 - 420_000_000
  else
    base * 25 / 100 - 9_420_000_000

private theorem bracket_div_eq (base K rate M ded : Nat)
    (hK : K ≤ base) (hKM : K * rate = M * 100) (hded : ded ≤ M) :
    (M - ded) + (base - K) * rate / 100 = base * rate / 100 - ded := by
  have h1 : base * rate = (base - K) * rate + M * 100 := by
    calc
      base * rate = ((base - K) + K) * rate := by rw [Nat.sub_add_cancel hK]
      _ = (base - K) * rate + K * rate := Nat.add_mul (base - K) K rate
      _ = (base - K) * rate + M * 100 := by rw [hKM]
  rw [h1, Nat.add_mul_div_right _ _ (by omega)]
  omega

/-- 법인세 4단계 누진단계 계산식과 속산표 계산식은 모든 과세표준에 대해 완전히 일치한다. -/
theorem citTax_eq_quickTable (base : KRW) :
    citProgressive base = citQuickTable base := by
  unfold citProgressive citQuickTable
  by_cases h1 : base ≤ 200_000_000
  · simp only [h1, ↓reduceIte]
  · have h1' : 200_000_000 ≤ base := Nat.le_of_lt (Nat.lt_of_not_le h1)
    by_cases h2 : base ≤ 20_000_000_000
    · simp only [h1, h2, ↓reduceIte]
      exact bracket_div_eq base 200_000_000 20 40_000_000 20_000_000 h1' rfl (by omega)
    · have h2' : 20_000_000_000 ≤ base := Nat.le_of_lt (Nat.lt_of_not_le h2)
      by_cases h3 : base ≤ 300_000_000_000
      · simp only [h1, h2, h3, ↓reduceIte]
        exact bracket_div_eq base 20_000_000_000 22 4_400_000_000 420_000_000 h2' rfl (by omega)
      · have h3' : 300_000_000_000 ≤ base := Nat.le_of_lt (Nat.lt_of_not_le h3)
        simp only [h1, h2, h3, ↓reduceIte]
        exact bracket_div_eq base 300_000_000_000 25 75_000_000_000 9_420_000_000 h3' rfl (by omega)

private theorem linear_div_mono (C K R D a b : Nat) (h : a ≤ b) :
    C + (a - K) * R / D ≤ C + (b - K) * R / D := by
  have hdiv : (a - K) * R / D ≤ (b - K) * R / D :=
    Nat.div_le_div_right (Nat.mul_le_mul_right R (Nat.sub_le_sub_right h K))
  omega

private theorem linear_div_le (C K M R D V a : Nat) (ha : a ≤ M)
    (hKM : C + (M - K) * R / D ≤ V) :
    C + (a - K) * R / D ≤ V :=
  Nat.le_trans (linear_div_mono C K R D a M ha) hKM

private theorem mono_step {f g : Nat → Nat} (K V : Nat)
    (hf_mono : ∀ a b, a ≤ b → b ≤ K → f a ≤ f b)
    (hf_le : ∀ a, a ≤ K → f a ≤ V)
    (hg_mono : ∀ a b, K < a → a ≤ b → g a ≤ g b)
    (hg_ge : ∀ b, K < b → V ≤ g b) :
    ∀ a b, a ≤ b →
      (if a ≤ K then f a else g a) ≤ (if b ≤ K then f b else g b) := by
  intro a b hab
  by_cases ha : a ≤ K <;> by_cases hb : b ≤ K
  · simp only [ha, hb, ↓reduceIte]
    exact hf_mono a b hab hb
  · simp only [ha, hb, ↓reduceIte]
    exact Nat.le_trans (hf_le a ha) (hg_ge b (by omega))
  · omega
  · simp only [ha, hb, ↓reduceIte]
    exact hg_mono a b (by omega) hab

private def citTail3 (base : KRW) : KRW :=
  if base ≤ 300_000_000_000 then
    3_980_000_000 + (base - 20_000_000_000) * 22 / 100
  else
    65_580_000_000 + (base - 300_000_000_000) * 25 / 100

private def citTail2 (base : KRW) : KRW :=
  if base ≤ 20_000_000_000 then
    20_000_000 + (base - 200_000_000) * 20 / 100
  else
    citTail3 base

private theorem citTail3_mono : ∀ a b, a ≤ b → citTail3 a ≤ citTail3 b :=
  mono_step 300_000_000_000 65_580_000_000
    (fun a b hab _ => linear_div_mono _ _ _ _ a b hab)
    (fun a ha => linear_div_le 3_980_000_000 20_000_000_000 300_000_000_000 22 100 65_580_000_000 a ha (by decide))
    (fun a b _ hab => linear_div_mono _ _ _ _ a b hab)
    (fun _ _ => by omega)

private theorem citTail2_mono : ∀ a b, a ≤ b → citTail2 a ≤ citTail2 b :=
  mono_step 20_000_000_000 3_980_000_000
    (fun a b hab _ => linear_div_mono _ _ _ _ a b hab)
    (fun a ha => linear_div_le 20_000_000 200_000_000 20_000_000_000 20 100 3_980_000_000 a ha (by decide))
    (fun a b _ hab => citTail3_mono a b hab)
    (fun b hb => by unfold citTail3; repeat (first | split | omega))

private theorem citProgressive_eq_tail (base : KRW) :
    citProgressive base =
      if base ≤ 200_000_000 then base * 10 / 100 else citTail2 base := by
  unfold citProgressive citTail2 citTail3
  rfl

/-- 법인세 산출세액은 과세표준에 대해 단조증가한다. -/
theorem citTax_monotone (a b : KRW) (h : a ≤ b) :
    citProgressive a ≤ citProgressive b := by
  rw [citProgressive_eq_tail a, citProgressive_eq_tail b]
  refine mono_step (f := fun x => x * 10 / 100) (g := citTail2) 200_000_000 20_000_000 ?_ ?_ ?_ ?_ a b h
  · intro x y hxy _
    exact Nat.div_le_div_right (Nat.mul_le_mul_right 10 hxy)
  · intro x hx
    have hdiv : x * 10 / 100 ≤ 200_000_000 * 10 / 100 :=
      Nat.div_le_div_right (Nat.mul_le_mul_right 10 hx)
    exact Nat.le_trans hdiv (by decide)
  · intro x y _ hxy
    exact citTail2_mono x y hxy
  · intro y hy
    unfold citTail2 citTail3
    repeat (first | split | omega)

-- ============================================================================
-- 법인세법 제13조제1항제1호:
-- 이월결손금 공제한도 (중소기업 100% vs 일반법인 80%)
-- ============================================================================

/--
법인세법 제13조제1항제1호에 따른 이월결손금 공제 허용액:
- 중소기업(`isSme = true`): 각 사업연도 소득의 100% 한도 (`min lossCarryforward income`)
- 일반법인(`isSme = false`): 각 사업연도 소득의 80% 한도 (`min lossCarryforward (income * 80 / 100)`)
-/
def allowedLossCarryforward (income : KRW) (lossCarryforward : KRW) (isSme : Bool) : KRW :=
  if isSme then min lossCarryforward income
  else min lossCarryforward (income * 80 / 100)

/-- 이월결손금 공제 후 법인세 과세표준. -/
def citTaxBaseAfterLoss (income : KRW) (lossCarryforward : KRW) (isSme : Bool) : KRW :=
  income - allowedLossCarryforward income lossCarryforward isSme

/-- 공제되는 이월결손금은 어떠한 경우에도 해당 사업연도 소득금액을 초과할 수 없다. -/
theorem lossCarryforward_le_income (inc loss : KRW) (isSme : Bool) :
    allowedLossCarryforward inc loss isSme ≤ inc := by
  unfold allowedLossCarryforward
  cases isSme
  · simp only [Bool.false_eq_true, ↓reduceIte]
    have h80 : inc * 80 / 100 ≤ inc := by
      have hmul : inc * 80 ≤ inc * 100 := Nat.mul_le_mul_left inc (by decide)
      exact Nat.le_trans (Nat.div_le_div_right hmul)
        (by rw [Nat.mul_div_cancel _ (by omega)]; exact Nat.le_refl _)
    exact Nat.le_trans (Nat.min_le_right _ _) h80
  · simp only [↓reduceIte]
    exact Nat.min_le_right _ _

/-- 일반법인(`isSme = false`)의 이월결손금 공제액은 각 사업연도 소득의 80% 이하로 제한된다. -/
theorem lossCarryforward_non_sme_le_80pct (inc loss : KRW) (isSme : Bool)
    (h : isSme = false) :
    allowedLossCarryforward inc loss isSme ≤ inc * 80 / 100 := by
  subst h
  unfold allowedLossCarryforward
  simp only [Bool.false_eq_true, ↓reduceIte]
  exact Nat.min_le_right _ _

/--
중소기업(100%) vs 일반법인(80%) 이월결손금 한도 차이 실증 증인:
- 당기 소득 `10억 원`과 동일한 `10억 원`의 이월결손금을 보유하더라도,
- 중소기업은 전액 공제되어 과세표준 `0원`, 산출세액 `0원`인 반면,
- 일반법인은 소득의 80%(`8억 원`)까지만 공제되어 잔여 과세표준 `2억 원`에 대해
  2026년 현행 최저세율 10% 기준 **`20,000,000원`**의 법인세가 부과된다.
-/
theorem sme_vs_non_sme_loss_cliff_witness :
    citTaxBaseAfterLoss 1_000_000_000 1_000_000_000 true = 0 ∧
      citProgressive (citTaxBaseAfterLoss 1_000_000_000 1_000_000_000 true) = 0 ∧
      citTaxBaseAfterLoss 1_000_000_000 1_000_000_000 false = 200_000_000 ∧
      citProgressive (citTaxBaseAfterLoss 1_000_000_000 1_000_000_000 false) = 20_000_000 := by
  decide

-- ============================================================================
-- 법인세법 제25조제4항:
-- 기업업무추진비 손금산입 한도 (기본한도 + 수입금액별 한도, 12개월 사업연도 기준)
-- ============================================================================

/-- 법인세법 제25조제4항제1호 기본한도 (12개월 기준: 중소기업 3,600만 원, 일반법인 1,200만 원). -/
def businessPromoBasicLimit (isSme : Bool) : KRW :=
  if isSme then 36_000_000 else 12_000_000

/--
법인세법 제25조제4항제2호 수입금액별 한도:
- 100억 원 이하: 수입금액 × 0.3% (`* 3 / 1000`)
- 100억 원 초과 500억 원 이하: 3천만 원 + (100억 원 초과분 × 0.2%)
- 500억 원 초과: 1억 1천만 원 + (500억 원 초과분 × 0.03%)
-/
def businessPromoRevenueLimit (revenue : KRW) : KRW :=
  if revenue ≤ 10_000_000_000 then
    revenue * 3 / 1000
  else if revenue ≤ 50_000_000_000 then
    30_000_000 + (revenue - 10_000_000_000) * 2 / 1000
  else
    110_000_000 + (revenue - 50_000_000_000) * 3 / 10000

/-- 법인세법 제25조제4항 기업업무추진비 손금산입 한도 합계 (`기본한도 + 수입금액별 한도`). -/
def businessPromoLimit (isSme : Bool) (revenue : KRW) : KRW :=
  businessPromoBasicLimit isSme + businessPromoRevenueLimit revenue

private def promoRevTail (revenue : KRW) : KRW :=
  if revenue ≤ 50_000_000_000 then
    30_000_000 + (revenue - 10_000_000_000) * 2 / 1000
  else
    110_000_000 + (revenue - 50_000_000_000) * 3 / 10000

private theorem promoRevTail_mono : ∀ a b, a ≤ b → promoRevTail a ≤ promoRevTail b :=
  mono_step 50_000_000_000 110_000_000
    (fun a b hab _ => linear_div_mono _ _ _ _ a b hab)
    (fun a ha => linear_div_le 30_000_000 10_000_000_000 50_000_000_000 2 1000 110_000_000 a ha (by decide))
    (fun a b _ hab => linear_div_mono _ _ _ _ a b hab)
    (fun _ _ => by omega)

private theorem businessPromoRevenueLimit_eq_tail (revenue : KRW) :
    businessPromoRevenueLimit revenue =
      if revenue ≤ 10_000_000_000 then revenue * 3 / 1000 else promoRevTail revenue := by
  unfold businessPromoRevenueLimit promoRevTail
  rfl

/-- 기업업무추진비 손금산입 한도는 수입금액이 증가할수록 단조증가한다. -/
theorem businessPromoLimit_monotone_revenue (isSme : Bool) (r1 r2 : KRW) (h : r1 ≤ r2) :
    businessPromoLimit isSme r1 ≤ businessPromoLimit isSme r2 := by
  unfold businessPromoLimit
  apply Nat.add_le_add_left
  rw [businessPromoRevenueLimit_eq_tail r1, businessPromoRevenueLimit_eq_tail r2]
  refine mono_step (f := fun x => x * 3 / 1000) (g := promoRevTail)
    10_000_000_000 30_000_000 ?_ ?_ ?_ ?_ r1 r2 h
  · intro x y hxy _
    exact Nat.div_le_div_right (Nat.mul_le_mul_right 3 hxy)
  · intro x hx
    have hdiv : x * 3 / 1000 ≤ 10_000_000_000 * 3 / 1000 :=
      Nat.div_le_div_right (Nat.mul_le_mul_right 3 hx)
    exact Nat.le_trans hdiv (by decide)
  · intro x y _ hxy
    exact promoRevTail_mono x y hxy
  · intro y hy
    unfold promoRevTail
    repeat (first | split | omega)

/-- 기업업무추진비 총 손금산입 한도는 항상 기본한도 이상이다. -/
theorem businessPromoLimit_ge_basic (isSme : Bool) (revenue : KRW) :
    businessPromoBasicLimit isSme ≤ businessPromoLimit isSme revenue := by
  unfold businessPromoLimit
  exact Nat.le_add_right _ _

end FormalizeLawKR.Tax.CorporateTax
