import FormalizeLawKR.Types

namespace FormalizeLawKR.Tax.IncomeTax

/--
소득세법 제55조 제1항 기본세율 (누진단계 계산식).
과세표준 구간별 초과분에 해당 세율을 순차 적용하여 산출세액을 계산한다.
-/
def basicTaxProgressive (base : KRW) : KRW :=
  if base ≤ 14_000_000 then
    base * 6 / 100
  else if base ≤ 50_000_000 then
    840_000 + (base - 14_000_000) * 15 / 100
  else if base ≤ 88_000_000 then
    6_240_000 + (base - 50_000_000) * 24 / 100
  else if base ≤ 150_000_000 then
    15_360_000 + (base - 88_000_000) * 35 / 100
  else if base ≤ 300_000_000 then
    37_060_000 + (base - 150_000_000) * 38 / 100
  else if base ≤ 500_000_000 then
    94_060_000 + (base - 300_000_000) * 40 / 100
  else if base ≤ 1_000_000_000 then
    174_060_000 + (base - 500_000_000) * 42 / 100
  else
    384_060_000 + (base - 1_000_000_000) * 45 / 100

/--
소득세법 제55조 제1항 기본세율 속산표 계산식.
과세표준에 해당 구간 세율을 곱한 뒤 누진공제액을 차감한다.
-/
def basicTaxQuickTable (base : KRW) : KRW :=
  if base ≤ 14_000_000 then
    base * 6 / 100
  else if base ≤ 50_000_000 then
    base * 15 / 100 - 1_260_000
  else if base ≤ 88_000_000 then
    base * 24 / 100 - 5_760_000
  else if base ≤ 150_000_000 then
    base * 35 / 100 - 15_440_000
  else if base ≤ 300_000_000 then
    base * 38 / 100 - 19_940_000
  else if base ≤ 500_000_000 then
    base * 40 / 100 - 25_940_000
  else if base ≤ 1_000_000_000 then
    base * 42 / 100 - 35_940_000
  else
    base * 45 / 100 - 65_940_000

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

/-- 누진단계 계산식과 속산표 계산식은 모든 과세표준 `base : Nat`에 대해 정확히 일치한다. -/
theorem basicTax_eq_quickTable (base : KRW) :
    basicTaxProgressive base = basicTaxQuickTable base := by
  unfold basicTaxProgressive basicTaxQuickTable
  by_cases h1 : base ≤ 14_000_000
  · simp only [h1, ↓reduceIte]
  · have h1' : 14_000_000 ≤ base := Nat.le_of_lt (Nat.lt_of_not_le h1)
    by_cases h2 : base ≤ 50_000_000
    · simp only [h1, h2, ↓reduceIte]
      exact bracket_div_eq base 14_000_000 15 2_100_000 1_260_000 h1' rfl (by omega)
    · have h2' : 50_000_000 ≤ base := Nat.le_of_lt (Nat.lt_of_not_le h2)
      by_cases h3 : base ≤ 88_000_000
      · simp only [h1, h2, h3, ↓reduceIte]
        exact bracket_div_eq base 50_000_000 24 12_000_000 5_760_000 h2' rfl (by omega)
      · have h3' : 88_000_000 ≤ base := Nat.le_of_lt (Nat.lt_of_not_le h3)
        by_cases h4 : base ≤ 150_000_000
        · simp only [h1, h2, h3, h4, ↓reduceIte]
          exact bracket_div_eq base 88_000_000 35 30_800_000 15_440_000 h3' rfl (by omega)
        · have h4' : 150_000_000 ≤ base := Nat.le_of_lt (Nat.lt_of_not_le h4)
          by_cases h5 : base ≤ 300_000_000
          · simp only [h1, h2, h3, h4, h5, ↓reduceIte]
            exact bracket_div_eq base 150_000_000 38 57_000_000 19_940_000 h4' rfl (by omega)
          · have h5' : 300_000_000 ≤ base := Nat.le_of_lt (Nat.lt_of_not_le h5)
            by_cases h6 : base ≤ 500_000_000
            · simp only [h1, h2, h3, h4, h5, h6, ↓reduceIte]
              exact bracket_div_eq base 300_000_000 40 120_000_000 25_940_000 h5' rfl (by omega)
            · have h6' : 500_000_000 ≤ base := Nat.le_of_lt (Nat.lt_of_not_le h6)
              by_cases h7 : base ≤ 1_000_000_000
              · simp only [h1, h2, h3, h4, h5, h6, h7, ↓reduceIte]
                exact bracket_div_eq base 500_000_000 42 210_000_000 35_940_000 h6' rfl (by omega)
              · have h7' : 1_000_000_000 ≤ base := Nat.le_of_lt (Nat.lt_of_not_le h7)
                simp only [h1, h2, h3, h4, h5, h6, h7, ↓reduceIte]
                exact bracket_div_eq base 1_000_000_000 45 450_000_000 65_940_000 h7' rfl (by omega)

/-- 과세표준이 0원이면 기본세율 산출세액도 0원이다. -/
theorem basicTax_zero : basicTaxProgressive 0 = 0 := by
  decide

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

private def taxTail7 (base : KRW) : KRW :=
  if base ≤ 1_000_000_000 then 174_060_000 + (base - 500_000_000) * 42 / 100
  else 384_060_000 + (base - 1_000_000_000) * 45 / 100

private def taxTail6 (base : KRW) : KRW :=
  if base ≤ 500_000_000 then 94_060_000 + (base - 300_000_000) * 40 / 100
  else taxTail7 base

private def taxTail5 (base : KRW) : KRW :=
  if base ≤ 300_000_000 then 37_060_000 + (base - 150_000_000) * 38 / 100
  else taxTail6 base

private def taxTail4 (base : KRW) : KRW :=
  if base ≤ 150_000_000 then 15_360_000 + (base - 88_000_000) * 35 / 100
  else taxTail5 base

private def taxTail3 (base : KRW) : KRW :=
  if base ≤ 88_000_000 then 6_240_000 + (base - 50_000_000) * 24 / 100
  else taxTail4 base

private def taxTail2 (base : KRW) : KRW :=
  if base ≤ 50_000_000 then 840_000 + (base - 14_000_000) * 15 / 100
  else taxTail3 base

private theorem taxTail7_mono : ∀ a b, a ≤ b → taxTail7 a ≤ taxTail7 b :=
  mono_step 1_000_000_000 384_060_000
    (fun a b hab _ => linear_div_mono _ _ _ a b hab)
    (fun a ha => linear_div_le 174_060_000 500_000_000 1_000_000_000 42 384_060_000 a ha (by decide))
    (fun a b _ hab => linear_div_mono _ _ _ a b hab)
    (fun _ _ => by omega)

private theorem taxTail6_mono : ∀ a b, a ≤ b → taxTail6 a ≤ taxTail6 b :=
  mono_step 500_000_000 174_060_000
    (fun a b hab _ => linear_div_mono _ _ _ a b hab)
    (fun a ha => linear_div_le 94_060_000 300_000_000 500_000_000 40 174_060_000 a ha (by decide))
    (fun a b _ hab => taxTail7_mono a b hab)
    (fun b hb => by unfold taxTail7; repeat (first | split | omega))

private theorem taxTail5_mono : ∀ a b, a ≤ b → taxTail5 a ≤ taxTail5 b :=
  mono_step 300_000_000 94_060_000
    (fun a b hab _ => linear_div_mono _ _ _ a b hab)
    (fun a ha => linear_div_le 37_060_000 150_000_000 300_000_000 38 94_060_000 a ha (by decide))
    (fun a b _ hab => taxTail6_mono a b hab)
    (fun b hb => by unfold taxTail6 taxTail7; repeat (first | split | omega))

private theorem taxTail4_mono : ∀ a b, a ≤ b → taxTail4 a ≤ taxTail4 b :=
  mono_step 150_000_000 37_060_000
    (fun a b hab _ => linear_div_mono _ _ _ a b hab)
    (fun a ha => linear_div_le 15_360_000 88_000_000 150_000_000 35 37_060_000 a ha (by decide))
    (fun a b _ hab => taxTail5_mono a b hab)
    (fun b hb => by unfold taxTail5 taxTail6 taxTail7; repeat (first | split | omega))

private theorem taxTail3_mono : ∀ a b, a ≤ b → taxTail3 a ≤ taxTail3 b :=
  mono_step 88_000_000 15_360_000
    (fun a b hab _ => linear_div_mono _ _ _ a b hab)
    (fun a ha => linear_div_le 6_240_000 50_000_000 88_000_000 24 15_360_000 a ha (by decide))
    (fun a b _ hab => taxTail4_mono a b hab)
    (fun b hb => by unfold taxTail4 taxTail5 taxTail6 taxTail7; repeat (first | split | omega))

private theorem taxTail2_mono : ∀ a b, a ≤ b → taxTail2 a ≤ taxTail2 b :=
  mono_step 50_000_000 6_240_000
    (fun a b hab _ => linear_div_mono _ _ _ a b hab)
    (fun a ha => linear_div_le 840_000 14_000_000 50_000_000 15 6_240_000 a ha (by decide))
    (fun a b _ hab => taxTail3_mono a b hab)
    (fun b hb => by unfold taxTail3 taxTail4 taxTail5 taxTail6 taxTail7; repeat (first | split | omega))

private theorem basicTaxProgressive_eq_tail (base : KRW) :
    basicTaxProgressive base =
      if base ≤ 14_000_000 then base * 6 / 100 else taxTail2 base := by
  unfold basicTaxProgressive taxTail2 taxTail3 taxTail4 taxTail5 taxTail6 taxTail7
  rfl

/-- 기본세율 산출세액은 과세표준에 대해 단조증가한다. -/
theorem basicTax_monotone (a b : KRW) (h : a ≤ b) :
    basicTaxProgressive a ≤ basicTaxProgressive b := by
  rw [basicTaxProgressive_eq_tail a, basicTaxProgressive_eq_tail b]
  refine mono_step (f := fun x => x * 6 / 100) (g := taxTail2) 14_000_000 840_000 ?_ ?_ ?_ ?_ a b h
  · intro x y hxy _
    exact Nat.div_le_div_right (Nat.mul_le_mul_right 6 hxy)
  · intro x hx
    have hdiv : x * 6 / 100 ≤ 14_000_000 * 6 / 100 :=
      Nat.div_le_div_right (Nat.mul_le_mul_right 6 hx)
    exact Nat.le_trans hdiv (by decide)
  · intro x y _ hxy
    exact taxTail2_mono x y hxy
  · intro y hy
    unfold taxTail2 taxTail3 taxTail4 taxTail5 taxTail6 taxTail7
    repeat (first | split | omega)

end FormalizeLawKR.Tax.IncomeTax
