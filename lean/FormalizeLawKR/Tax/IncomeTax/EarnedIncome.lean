import FormalizeLawKR.Types

namespace FormalizeLawKR.Tax.IncomeTax

/--
소득세법 제47조 근로소득공제.
총급여액 구간별 공제율에 따라 근로소득공제액을 산정한다 (한도 20,000,000원).
-/
def earnedIncomeDeduction (gross : KRW) : KRW :=
  if gross ≤ 5_000_000 then
    gross * 70 / 100
  else if gross ≤ 15_000_000 then
    3_500_000 + (gross - 5_000_000) * 40 / 100
  else if gross ≤ 45_000_000 then
    7_500_000 + (gross - 15_000_000) * 15 / 100
  else if gross ≤ 100_000_000 then
    12_000_000 + (gross - 45_000_000) * 5 / 100
  else
    min 20_000_000 (14_750_000 + (gross - 100_000_000) * 2 / 100)

private theorem mul_pct_le (n R : Nat) (hR : R ≤ 100) : n * R / 100 ≤ n := by
  have h1 : n * R / 100 ≤ n * 100 / 100 :=
    Nat.div_le_div_right (Nat.mul_le_mul_left n hR)
  rw [Nat.mul_div_cancel n (by omega)] at h1
  exact h1

/-- 근로소득공제액은 법정 상한 20,000,000원을 초과할 수 없다. -/
theorem earnedIncomeDeduction_le_cap (gross : KRW) :
    earnedIncomeDeduction gross ≤ 20_000_000 := by
  unfold earnedIncomeDeduction
  by_cases h1 : gross ≤ 5_000_000
  · simp only [h1, ↓reduceIte]
    have hdiv : gross * 70 / 100 ≤ 5_000_000 * 70 / 100 :=
      Nat.div_le_div_right (Nat.mul_le_mul_right 70 h1)
    exact Nat.le_trans hdiv (by decide)
  · by_cases h2 : gross ≤ 15_000_000
    · simp only [h1, h2, ↓reduceIte]
      have hdiv : (gross - 5_000_000) * 40 / 100 ≤ (15_000_000 - 5_000_000) * 40 / 100 :=
        Nat.div_le_div_right (Nat.mul_le_mul_right 40 (Nat.sub_le_sub_right h2 _))
      exact Nat.le_trans (Nat.add_le_add_left hdiv _) (by decide)
    · by_cases h3 : gross ≤ 45_000_000
      · simp only [h1, h2, h3, ↓reduceIte]
        have hdiv : (gross - 15_000_000) * 15 / 100 ≤ (45_000_000 - 15_000_000) * 15 / 100 :=
          Nat.div_le_div_right (Nat.mul_le_mul_right 15 (Nat.sub_le_sub_right h3 _))
        exact Nat.le_trans (Nat.add_le_add_left hdiv _) (by decide)
      · by_cases h4 : gross ≤ 100_000_000
        · simp only [h1, h2, h3, h4, ↓reduceIte]
          have hdiv : (gross - 45_000_000) * 5 / 100 ≤ (100_000_000 - 45_000_000) * 5 / 100 :=
            Nat.div_le_div_right (Nat.mul_le_mul_right 5 (Nat.sub_le_sub_right h4 _))
          exact Nat.le_trans (Nat.add_le_add_left hdiv _) (by decide)
        · simp only [h1, h2, h3, h4, ↓reduceIte]
          exact Nat.min_le_left _ _

/-- 근로소득공제액은 총급여액을 초과할 수 없다. -/
theorem earnedIncomeDeduction_le_gross (gross : KRW) :
    earnedIncomeDeduction gross ≤ gross := by
  dsimp only [KRW] at *
  unfold earnedIncomeDeduction
  by_cases h1 : gross ≤ 5_000_000
  · simp only [h1, ↓reduceIte]
    exact mul_pct_le gross 70 (by omega)
  · have h1' : 5_000_000 ≤ gross := Nat.le_of_lt (Nat.lt_of_not_le h1)
    by_cases h2 : gross ≤ 15_000_000
    · simp only [h1, h2, ↓reduceIte]
      have hm := mul_pct_le (gross - 5_000_000) 40 (by omega)
      calc
        3_500_000 + (gross - 5_000_000) * 40 / 100
          ≤ 5_000_000 + (gross - 5_000_000) := Nat.add_le_add (by omega) hm
        _ = gross := Nat.add_sub_of_le h1'
    · have h2' : 15_000_000 ≤ gross := Nat.le_of_lt (Nat.lt_of_not_le h2)
      by_cases h3 : gross ≤ 45_000_000
      · simp only [h1, h2, h3, ↓reduceIte]
        have hm := mul_pct_le (gross - 15_000_000) 15 (by omega)
        calc
          7_500_000 + (gross - 15_000_000) * 15 / 100
            ≤ 15_000_000 + (gross - 15_000_000) := Nat.add_le_add (by omega) hm
          _ = gross := Nat.add_sub_of_le h2'
      · have h3' : 45_000_000 ≤ gross := Nat.le_of_lt (Nat.lt_of_not_le h3)
        by_cases h4 : gross ≤ 100_000_000
        · simp only [h1, h2, h3, h4, ↓reduceIte]
          have hm := mul_pct_le (gross - 45_000_000) 5 (by omega)
          calc
            12_000_000 + (gross - 45_000_000) * 5 / 100
              ≤ 45_000_000 + (gross - 45_000_000) := Nat.add_le_add (by omega) hm
            _ = gross := Nat.add_sub_of_le h3'
        · have h4' : 100_000_000 ≤ gross := Nat.le_of_lt (Nat.lt_of_not_le h4)
          simp only [h1, h2, h3, h4, ↓reduceIte]
          exact Nat.le_trans (Nat.min_le_left _ _) (Nat.le_trans (by omega) h4')

private theorem ded_linear_mono (C K R a b : Nat) (h : a ≤ b) :
    C + (a - K) * R / 100 ≤ C + (b - K) * R / 100 := by
  have hdiv : (a - K) * R / 100 ≤ (b - K) * R / 100 :=
    Nat.div_le_div_right (Nat.mul_le_mul_right R (Nat.sub_le_sub_right h K))
  omega

private theorem ded_mono_step {f g : Nat → Nat} (K V : Nat)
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

private def dedTail4 (gross : KRW) : KRW :=
  if gross ≤ 100_000_000 then 12_000_000 + (gross - 45_000_000) * 5 / 100
  else min 20_000_000 (14_750_000 + (gross - 100_000_000) * 2 / 100)

private def dedTail3 (gross : KRW) : KRW :=
  if gross ≤ 45_000_000 then 7_500_000 + (gross - 15_000_000) * 15 / 100
  else dedTail4 gross

private def dedTail2 (gross : KRW) : KRW :=
  if gross ≤ 15_000_000 then 3_500_000 + (gross - 5_000_000) * 40 / 100
  else dedTail3 gross

private theorem dedTail4_mono : ∀ a b, a ≤ b → dedTail4 a ≤ dedTail4 b := by
  refine ded_mono_step (f := fun x => 12_000_000 + (x - 45_000_000) * 5 / 100)
    (g := fun x => min 20_000_000 (14_750_000 + (x - 100_000_000) * 2 / 100))
    100_000_000 14_750_000 ?_ ?_ ?_ ?_
  · intro a b hab _
    exact ded_linear_mono _ _ _ a b hab
  · intro a ha
    have hle := ded_linear_mono 12_000_000 45_000_000 5 a 100_000_000 ha
    exact Nat.le_trans hle (by decide)
  · intro a b _ hab
    have hle := ded_linear_mono 14_750_000 100_000_000 2 a b hab
    exact Nat.le_min.mpr ⟨Nat.min_le_left _ _, Nat.le_trans (Nat.min_le_right _ _) hle⟩
  · intro b _
    exact Nat.le_min.mpr ⟨by omega, by omega⟩

private theorem dedTail3_mono : ∀ a b, a ≤ b → dedTail3 a ≤ dedTail3 b := by
  refine ded_mono_step (f := fun x => 7_500_000 + (x - 15_000_000) * 15 / 100)
    (g := dedTail4) 45_000_000 12_000_000 ?_ ?_ ?_ ?_
  · intro a b hab _
    exact ded_linear_mono _ _ _ a b hab
  · intro a ha
    have hle := ded_linear_mono 7_500_000 15_000_000 15 a 45_000_000 ha
    exact Nat.le_trans hle (by decide)
  · intro a b _ hab
    exact dedTail4_mono a b hab
  · intro b _
    unfold dedTail4
    split
    · omega
    · exact Nat.le_min.mpr ⟨by omega, by omega⟩

private theorem dedTail2_mono : ∀ a b, a ≤ b → dedTail2 a ≤ dedTail2 b := by
  refine ded_mono_step (f := fun x => 3_500_000 + (x - 5_000_000) * 40 / 100)
    (g := dedTail3) 15_000_000 7_500_000 ?_ ?_ ?_ ?_
  · intro a b hab _
    exact ded_linear_mono _ _ _ a b hab
  · intro a ha
    have hle := ded_linear_mono 3_500_000 5_000_000 40 a 15_000_000 ha
    exact Nat.le_trans hle (by decide)
  · intro a b _ hab
    exact dedTail3_mono a b hab
  · intro b _
    unfold dedTail3 dedTail4
    repeat (first | split | omega | exact Nat.le_min.mpr ⟨by omega, by omega⟩)

private theorem earnedIncomeDeduction_eq_tail (gross : KRW) :
    earnedIncomeDeduction gross =
      if gross ≤ 5_000_000 then gross * 70 / 100 else dedTail2 gross := by
  unfold earnedIncomeDeduction dedTail2 dedTail3 dedTail4
  rfl

/-- 근로소득공제액은 총급여액에 대해 단조증가한다. -/
theorem earnedIncomeDeduction_monotone (a b : KRW) (h : a ≤ b) :
    earnedIncomeDeduction a ≤ earnedIncomeDeduction b := by
  rw [earnedIncomeDeduction_eq_tail a, earnedIncomeDeduction_eq_tail b]
  refine ded_mono_step (f := fun x => x * 70 / 100) (g := dedTail2)
    5_000_000 3_500_000 ?_ ?_ ?_ ?_ a b h
  · intro x y hxy _
    exact Nat.div_le_div_right (Nat.mul_le_mul_right 70 hxy)
  · intro x hx
    have hdiv : x * 70 / 100 ≤ 5_000_000 * 70 / 100 :=
      Nat.div_le_div_right (Nat.mul_le_mul_right 70 hx)
    exact Nat.le_trans hdiv (by decide)
  · intro x y _ hxy
    exact dedTail2_mono x y hxy
  · intro y _
    unfold dedTail2 dedTail3 dedTail4
    repeat (first | split | omega | exact Nat.le_min.mpr ⟨by omega, by omega⟩)

/--
소득세법 제59조 제1항 근로소득세액공제 공제전 계산액 (한도 적용 전).
산출세액 130만원 이하분은 55%, 초과분은 30%를 공제한다.
-/
def earnedIncomeTaxCreditRaw (calcTax : KRW) : KRW :=
  if calcTax ≤ 1_300_000 then
    calcTax * 55 / 100
  else
    715_000 + (calcTax - 1_300_000) * 30 / 100

/--
소득세법 제59조 제2항 근로소득세액공제 공제한도.
총급여액 구간에 따라 한도 74만원 / 66만원 / 50만원 / 20만원으로 체감한다.
-/
def earnedIncomeTaxCreditCap (gross : KRW) : KRW :=
  if gross ≤ 33_000_000 then
    740_000
  else if gross ≤ 70_000_000 then
    max 660_000 (740_000 - (gross - 33_000_000) * 8 / 1000)
  else if gross ≤ 120_000_000 then
    max 500_000 (660_000 - (gross - 70_000_000) / 2)
  else
    max 200_000 (500_000 - (gross - 120_000_000) / 2)

/--
소득세법 제59조 근로소득세액공제 최종 공제액.
공제전 계산액과 총급여 기준 공제한도 중 작은 금액으로 결정한다.
-/
def earnedIncomeTaxCredit (gross calcTax : KRW) : KRW :=
  min (earnedIncomeTaxCreditRaw calcTax) (earnedIncomeTaxCreditCap gross)

/-- 근로소득세액공제는 총급여액별 공제한도를 초과할 수 없다. -/
theorem earnedIncomeTaxCredit_le_cap (gross calcTax : KRW) :
    earnedIncomeTaxCredit gross calcTax ≤ earnedIncomeTaxCreditCap gross :=
  Nat.min_le_right _ _

private theorem earnedIncomeTaxCreditRaw_le_tax (calcTax : KRW) :
    earnedIncomeTaxCreditRaw calcTax ≤ calcTax := by
  dsimp only [KRW] at *
  unfold earnedIncomeTaxCreditRaw
  by_cases h : calcTax ≤ 1_300_000
  · simp only [h, ↓reduceIte]
    exact mul_pct_le calcTax 55 (by omega)
  · have h' : 1_300_000 ≤ calcTax := Nat.le_of_lt (Nat.lt_of_not_le h)
    simp only [h, ↓reduceIte]
    have hm := mul_pct_le (calcTax - 1_300_000) 30 (by omega)
    calc
      715_000 + (calcTax - 1_300_000) * 30 / 100
        ≤ 1_300_000 + (calcTax - 1_300_000) := Nat.add_le_add (by omega) hm
      _ = calcTax := Nat.add_sub_of_le h'

/-- 근로소득세액공제는 산출세액을 초과할 수 없다. -/
theorem earnedIncomeTaxCredit_le_tax (gross calcTax : KRW) :
    earnedIncomeTaxCredit gross calcTax ≤ calcTax :=
  Nat.le_trans (Nat.min_le_left _ _) (earnedIncomeTaxCreditRaw_le_tax calcTax)

/--
소득세법 제59조의2 자녀세액공제 (2025년 개정 현행).
기본공제대상 자녀 수에 따라 1명 25만원, 2명 55만원, 3명 이상은 55만원 + (n - 2) * 40만원.
-/
def childTaxCredit : Nat → KRW
  | 0 => 0
  | 1 => 250_000
  | 2 => 550_000
  | n + 3 => 550_000 + (n + 1) * 400_000

/-- 자녀세액공제는 공제대상 자녀 수에 대해 단조증가한다. -/
theorem childTaxCredit_monotone (a b : Nat) (h : a ≤ b) :
    childTaxCredit a ≤ childTaxCredit b := by
  match a, b with
  | 0, _ => simp [childTaxCredit]
  | 1, 0 => omega
  | 1, 1 => simp [childTaxCredit]
  | 1, 2 => decide
  | 1, m + 3 =>
    simp only [childTaxCredit]
    exact Nat.le_trans (by decide) (Nat.le_add_right 550_000 ((m + 1) * 400_000))
  | 2, 0 | 2, 1 => omega
  | 2, 2 => simp [childTaxCredit]
  | 2, m + 3 =>
    simp only [childTaxCredit]
    exact Nat.le_add_right 550_000 ((m + 1) * 400_000)
  | k + 3, 0 | k + 3, 1 | k + 3, 2 => omega
  | k + 3, m + 3 =>
    simp only [childTaxCredit]
    have hk : k + 1 ≤ m + 1 := by omega
    have hmul : (k + 1) * 400_000 ≤ (m + 1) * 400_000 :=
      Nat.mul_le_mul_right 400_000 hk
    exact Nat.add_le_add_left hmul 550_000

end FormalizeLawKR.Tax.IncomeTax
