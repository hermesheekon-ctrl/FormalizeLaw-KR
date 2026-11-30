import FormalizeLawKR.Types

namespace FormalizeLawKR.Tax.Inheritance

/--
상속세 및 증여세법 제26조(상속세 세율) 및 제56조(증여세 세율):
5단계 초과누진세율 (누진단계 계산식).
- 1억원 이하: 10%
- 1억원 초과 ~ 5억원 이하: 1,000만원 + 초과분 20%
- 5억원 초과 ~ 10억원 이하: 9,000만원 + 초과분 30%
- 10억원 초과 ~ 30억원 이하: 2억 4,000만원 + 초과분 40%
- 30억원 초과: 10억 4,000만원 + 초과분 50%
-/
def ihTaxProgressive (base : KRW) : KRW :=
  if base ≤ 100_000_000 then
    base * 10 / 100
  else if base ≤ 500_000_000 then
    10_000_000 + (base - 100_000_000) * 20 / 100
  else if base ≤ 1_000_000_000 then
    90_000_000 + (base - 500_000_000) * 30 / 100
  else if base ≤ 3_000_000_000 then
    240_000_000 + (base - 1_000_000_000) * 40 / 100
  else
    1_040_000_000 + (base - 3_000_000_000) * 50 / 100

/--
상속세 및 증여세법 제26조 속산표 계산식.
과세표준에 구간 세율을 곱한 뒤 누진공제액(0 / 1천만원 / 6천만원 / 1억6천만원 / 4억6천만원)을 차감한다.
-/
def ihTaxQuickTable (base : KRW) : KRW :=
  if base ≤ 100_000_000 then
    base * 10 / 100
  else if base ≤ 500_000_000 then
    base * 20 / 100 - 10_000_000
  else if base ≤ 1_000_000_000 then
    base * 30 / 100 - 60_000_000
  else if base ≤ 3_000_000_000 then
    base * 40 / 100 - 160_000_000
  else
    base * 50 / 100 - 460_000_000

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

/-- 상속세·증여세 누진단계 계산식과 속산표 계산식은 모든 과세표준에 대해 완전히 일치한다. -/
theorem ihTax_eq_quickTable (base : KRW) :
    ihTaxProgressive base = ihTaxQuickTable base := by
  unfold ihTaxProgressive ihTaxQuickTable
  by_cases h1 : base ≤ 100_000_000
  · simp only [h1, ↓reduceIte]
  · have h1' : 100_000_000 ≤ base := Nat.le_of_lt (Nat.lt_of_not_le h1)
    by_cases h2 : base ≤ 500_000_000
    · simp only [h1, h2, ↓reduceIte]
      exact bracket_div_eq base 100_000_000 20 20_000_000 10_000_000 h1' rfl (by omega)
    · have h2' : 500_000_000 ≤ base := Nat.le_of_lt (Nat.lt_of_not_le h2)
      by_cases h3 : base ≤ 1_000_000_000
      · simp only [h1, h2, h3, ↓reduceIte]
        exact bracket_div_eq base 500_000_000 30 150_000_000 60_000_000 h2' rfl (by omega)
      · have h3' : 1_000_000_000 ≤ base := Nat.le_of_lt (Nat.lt_of_not_le h3)
        by_cases h4 : base ≤ 3_000_000_000
        · simp only [h1, h2, h3, h4, ↓reduceIte]
          exact bracket_div_eq base 1_000_000_000 40 400_000_000 160_000_000 h3' rfl (by omega)
        · have h4' : 3_000_000_000 ≤ base := Nat.le_of_lt (Nat.lt_of_not_le h4)
          simp only [h1, h2, h3, h4, ↓reduceIte]
          exact bracket_div_eq base 3_000_000_000 50 1_500_000_000 460_000_000 h4' rfl (by omega)

private theorem linear_div_mono (C K R a b : Nat) (h : a ≤ b) :
    C + (a - K) * R / 100 ≤ C + (b - K) * R / 100 := by
  have hdiv : (a - K) * R / 100 ≤ (b - K) * R / 100 :=
    Nat.div_le_div_right (Nat.mul_le_mul_right R (Nat.sub_le_sub_right h K))
  omega

private theorem linear_div_le (C K M R V a : Nat) (ha : a ≤ M)
    (hKM : C + (M - K) * R / 100 ≤ V) :
    C + (a - K) * R / 100 ≤ V := by
  have hle := linear_div_mono C K R a M ha
  exact Nat.le_trans hle hKM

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

private def ihTail4 (base : KRW) : KRW :=
  if base ≤ 3_000_000_000 then 240_000_000 + (base - 1_000_000_000) * 40 / 100
  else 1_040_000_000 + (base - 3_000_000_000) * 50 / 100

private def ihTail3 (base : KRW) : KRW :=
  if base ≤ 1_000_000_000 then 90_000_000 + (base - 500_000_000) * 30 / 100
  else ihTail4 base

private def ihTail2 (base : KRW) : KRW :=
  if base ≤ 500_000_000 then 10_000_000 + (base - 100_000_000) * 20 / 100
  else ihTail3 base

private theorem ihTail4_mono : ∀ a b, a ≤ b → ihTail4 a ≤ ihTail4 b :=
  mono_step 3_000_000_000 1_040_000_000
    (fun a b hab _ => linear_div_mono _ _ _ a b hab)
    (fun a ha => linear_div_le 240_000_000 1_000_000_000 3_000_000_000 40 1_040_000_000 a ha (by decide))
    (fun a b _ hab => linear_div_mono _ _ _ a b hab)
    (fun _ _ => by omega)

private theorem ihTail3_mono : ∀ a b, a ≤ b → ihTail3 a ≤ ihTail3 b :=
  mono_step 1_000_000_000 240_000_000
    (fun a b hab _ => linear_div_mono _ _ _ a b hab)
    (fun a ha => linear_div_le 90_000_000 500_000_000 1_000_000_000 30 240_000_000 a ha (by decide))
    (fun a b _ hab => ihTail4_mono a b hab)
    (fun b hb => by unfold ihTail4; repeat (first | split | omega))

private theorem ihTail2_mono : ∀ a b, a ≤ b → ihTail2 a ≤ ihTail2 b :=
  mono_step 500_000_000 90_000_000
    (fun a b hab _ => linear_div_mono _ _ _ a b hab)
    (fun a ha => linear_div_le 10_000_000 100_000_000 500_000_000 20 90_000_000 a ha (by decide))
    (fun a b _ hab => ihTail3_mono a b hab)
    (fun b hb => by unfold ihTail3 ihTail4; repeat (first | split | omega))

private theorem ihTaxProgressive_eq_tail (base : KRW) :
    ihTaxProgressive base =
      if base ≤ 100_000_000 then base * 10 / 100 else ihTail2 base := by
  unfold ihTaxProgressive ihTail2 ihTail3 ihTail4
  rfl

/-- 상속세·증여세 산출세액은 과세표준에 대해 단조증가한다. -/
theorem ihTax_monotone (a b : KRW) (h : a ≤ b) :
    ihTaxProgressive a ≤ ihTaxProgressive b := by
  rw [ihTaxProgressive_eq_tail a, ihTaxProgressive_eq_tail b]
  refine mono_step (f := fun x => x * 10 / 100) (g := ihTail2) 100_000_000 10_000_000 ?_ ?_ ?_ ?_ a b h
  · intro x y hxy _
    exact Nat.div_le_div_right (Nat.mul_le_mul_right 10 hxy)
  · intro x hx
    have hdiv : x * 10 / 100 ≤ 100_000_000 * 10 / 100 :=
      Nat.div_le_div_right (Nat.mul_le_mul_right 10 hx)
    exact Nat.le_trans hdiv (by decide)
  · intro x y _ hxy
    exact ihTail2_mono x y hxy
  · intro y hy
    unfold ihTail2 ihTail3 ihTail4
    repeat (first | split | omega)

/--
상속세 및 증여세법 제21조(일괄공제):
기초공제(2억원, 제18조) + 그 밖의 인적공제(제20조제1항)의 합계액과 일괄공제(5억원) 중 큰 금액을 공제한다.
-/
def optimalInheritanceDeduction (otherPersonal : KRW) : KRW :=
  max 500_000_000 (200_000_000 + otherPersonal)

/-- 그 밖의 인적공제 합계가 3억원 이하이면 일괄공제 5억원이 항상 유리(최적)하다. -/
theorem lump_sum_optimal_when_other_le_300M (otherPersonal : KRW)
    (h : otherPersonal ≤ 300_000_000) :
    optimalInheritanceDeduction otherPersonal = 500_000_000 := by
  unfold optimalInheritanceDeduction
  exact Nat.max_eq_left (Nat.le_trans (Nat.add_le_add_left h 200_000_000) (by decide))

/--
상속세 10년 이내 사전증여 합산과세 및 증여세액 공제 계산 입력 명세.
- `netEstate`: 본래 상속재산가액(채무 등 차감 후)
- `priorGiftWithin10Yrs`: 상속개시일 전 10년 이내 피상속인이 상속인에게 증여한 재산가액 (제13조제1항제1호)
- `priorGiftTaxPaid`: 가산한 증여재산에 대한 증여 당시 증여세 산출세액 (제28조제1항)
- `deductions`: 상속공제 합계액 (일괄공제 5억원 등)
-/
structure InheritanceInput where
  netEstate : KRW
  priorGiftWithin10Yrs : KRW
  priorGiftTaxPaid : KRW
  deductions : KRW
  deriving Repr, DecidableEq

/-- 상속세 합산과세 산출 결과. -/
structure InheritanceResult where
  aggregatedEstate : KRW
  aggregatedBase : KRW
  grossTax : KRW
  creditCap : KRW
  appliedCredit : KRW
  finalTax : KRW
  deriving Repr, DecidableEq

/--
상속세 및 증여세법 제13조·제26조·제28조 상속세 산정 파이프라인:
1. 상속세 과세가액: `netEstate + priorGiftWithin10Yrs`
2. 과세표준: `aggregatedEstate - deductions`
3. 산출세액: `ihTaxProgressive aggregatedBase`
4. 증여세액 공제한도 (`제28조제2항`): `grossTax × priorGiftWithin10Yrs / aggregatedEstate`
5. 공제세액: `min priorGiftTaxPaid creditCap`
6. 최종 납부(결정)세액: `truncate10 (grossTax - appliedCredit)`
-/
def computeInheritanceTax (inp : InheritanceInput) : InheritanceResult :=
  let aggEstate := inp.netEstate + inp.priorGiftWithin10Yrs
  let aggBase := aggEstate - inp.deductions
  let gross := ihTaxProgressive aggBase
  let cap := if aggEstate > 0 then gross * inp.priorGiftWithin10Yrs / aggEstate else 0
  let applied := min inp.priorGiftTaxPaid cap
  let final := truncate10 (gross - applied)
  { aggregatedEstate := aggEstate
    aggregatedBase := aggBase
    grossTax := gross
    creditCap := cap
    appliedCredit := applied
    finalTax := final }

/-- 제28조 제2항에 따라 공제되는 증여세액은 어떠한 경우에도 총 상속세 산출세액을 초과할 수 없다. -/
theorem credit_applied_le_gross (inp : InheritanceInput) :
    (computeInheritanceTax inp).appliedCredit ≤ (computeInheritanceTax inp).grossTax := by
  unfold computeInheritanceTax
  dsimp only
  refine Nat.le_trans (Nat.min_le_right _ _) ?_
  split
  · next hpos =>
    have hle : inp.priorGiftWithin10Yrs ≤ inp.netEstate + inp.priorGiftWithin10Yrs :=
      Nat.le_add_left _ _
    have hmul :
        ihTaxProgressive (inp.netEstate + inp.priorGiftWithin10Yrs - inp.deductions) *
            inp.priorGiftWithin10Yrs ≤
          ihTaxProgressive (inp.netEstate + inp.priorGiftWithin10Yrs - inp.deductions) *
            (inp.netEstate + inp.priorGiftWithin10Yrs) :=
      Nat.mul_le_mul_left _ hle
    exact Nat.le_trans (Nat.div_le_div_right hmul) (by rw [Nat.mul_div_cancel _ hpos]; exact Nat.le_refl _)
  · exact Nat.zero_le _

/--
10년 이내 사전증여 합산과세 누진구간 상승 및 공제한도 제약 증인:
- 본래 상속재산 `8억원` (일괄공제 `5억원`)만 단독 과세하면 과세표준 `3억원`으로 `20%` 구간(`5,000만원`)이 적용되나,
- 10년 이내 자녀 사전증여 `3억원`(당시 증여세 산출세액 `4,000만원`, 공제 5,000만원 후 과표 2.5억원 기준)을 합산하면
  과세표준이 `6억원`(`30%` 구간)으로 상승하여 합산 산출세액이 `1억 2,000만원`이 되며,
- `제28조 제2항` 공제한도(`1억 2,000만원 × 3억 / 11억 = 32,727,272원`)까지 작동해
  기납부 증여세 전액 공제가 제한되고 총 세부담이 `9,000만원 → 1억 2,727만 2,720원`으로 급증한다.
-/
private def standaloneEstateInput : InheritanceInput :=
  { netEstate := 800_000_000
    priorGiftWithin10Yrs := 0
    priorGiftTaxPaid := 0
    deductions := 500_000_000 }

private def aggregatedEstateInput : InheritanceInput :=
  { netEstate := 800_000_000
    priorGiftWithin10Yrs := 300_000_000
    priorGiftTaxPaid := 40_000_000
    deductions := 500_000_000 }

theorem prior_gift_bracket_push_witness :
    let standalone := computeInheritanceTax standaloneEstateInput
    let aggregated := computeInheritanceTax aggregatedEstateInput
    standalone.finalTax + aggregatedEstateInput.priorGiftTaxPaid = 90_000_000 ∧
      aggregated.finalTax + aggregatedEstateInput.priorGiftTaxPaid >
        standalone.finalTax + aggregatedEstateInput.priorGiftTaxPaid ∧
      aggregated.appliedCredit < aggregatedEstateInput.priorGiftTaxPaid := by
  decide

end FormalizeLawKR.Tax.Inheritance
