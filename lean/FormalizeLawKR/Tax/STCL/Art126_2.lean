import FormalizeLawKR.Types

namespace FormalizeLawKR.Tax.STCL

/--
조세특례제한법 제126조의2 신용카드 등 사용금액 소득공제 입력 명세.
- `grossSalary`: 총급여액
- `creditCard`: 신용카드 사용금액 (공제율 15%)
- `debitAndCash`: 직불카드·선불카드·현금영수증 사용금액 (공제율 30%)
- `cultureSports`: 도서·공연·박물관·미술관·신문·체육시설 등 사용금액 (총급여 7천만원 이하 시 30%)
- `traditionalMarket`: 전통시장 사용금액 (공제율 40%)
- `publicTransit`: 대중교통 이용금액 (공제율 40%)
-/
structure CardSpendingInput where
  grossSalary : KRW
  creditCard : KRW := 0
  debitAndCash : KRW := 0
  cultureSports : KRW := 0
  traditionalMarket : KRW := 0
  publicTransit : KRW := 0
  deriving Repr, DecidableEq

/-- 최저사용금액 기준 (총급여액의 25%). -/
def cardThreshold (grossSalary : KRW) : KRW :=
  grossSalary * 25 / 100

/-- 신용카드 등 소득공제 기본공제한도 (총급여 7천만원 이하 300만원, 초과 250만원). -/
def cardBasicCap (grossSalary : KRW) : KRW :=
  if grossSalary ≤ 70_000_000 then 3_000_000 else 2_500_000

/--
추가공제한도 (기본공제한도 초과분 중 도서·공연 등[7천만원 이하]·전통시장·대중교통 사용분 대상:
총급여 7천만원 이하 300만원, 초과 200만원).
-/
def cardAdditionalCap (grossSalary : KRW) : KRW :=
  if grossSalary ≤ 70_000_000 then 3_000_000 else 2_000_000

/--
조세특례제한법 제126조의2 신용카드 등 사용금액 소득공제액 계산.
낮은 공제율 항목부터 순차로 최저사용금액(총급여 25%)을 소진한 뒤,
기본공제한도 및 추가공제한도를 적용한다.
-/
def cardDeduction (inp : CardSpendingInput) : KRW :=
  let threshold := cardThreshold inp.grossSalary
  let cultureBucket := if inp.grossSalary ≤ 70_000_000 then inp.cultureSports else 0
  let bucket40 := inp.traditionalMarket + inp.publicTransit
  -- 1단계: 신용카드(15%)가 최저사용금액 우선 소진
  let creditConsumed := min inp.creditCard threshold
  let creditExcess := inp.creditCard - creditConsumed
  let rem1 := threshold - creditConsumed
  -- 2단계: 직불·현금영수증 및 도서·공연·체육시설(30%)이 잔여 최저사용금액 소진
  let debitConsumed := min inp.debitAndCash rem1
  let debitExcess := inp.debitAndCash - debitConsumed
  let rem2 := rem1 - debitConsumed
  let cultureConsumed := min cultureBucket rem2
  let cultureExcess := cultureBucket - cultureConsumed
  let rem3 := rem2 - cultureConsumed
  -- 3단계: 전통시장·대중교통(40%)이 잔여 최저사용금액 소진
  let bucket40Consumed := min bucket40 rem3
  let bucket40Excess := bucket40 - bucket40Consumed
  -- 공제금액 산정 및 기본/추가 한도 적용
  let creditDed := creditExcess * 15 / 100
  let debitDed := debitExcess * 30 / 100
  let cultureDed := cultureExcess * 30 / 100
  let bucket40Ded := bucket40Excess * 40 / 100
  let rawTotal := creditDed + debitDed + cultureDed + bucket40Ded
  let basicCap := cardBasicCap inp.grossSalary
  let basicDed := min rawTotal basicCap
  let overflow := rawTotal - basicDed
  let addEligible := cultureDed + bucket40Ded
  let addDed := min overflow (min addEligible (cardAdditionalCap inp.grossSalary))
  basicDed + addDed

/-- 총사용금액이 최저사용금액(총급여 25%) 이하이면 신용카드 등 소득공제액은 0원이다. -/
theorem cardDeduction_zero_below_threshold (inp : CardSpendingInput)
    (h : inp.creditCard + inp.debitAndCash + inp.cultureSports +
        inp.traditionalMarket + inp.publicTransit ≤ inp.grossSalary * 25 / 100) :
    cardDeduction inp = 0 := by
  rcases inp with ⟨g, c, d, cs, m, p⟩
  dsimp only [cardDeduction, cardThreshold] at *
  have hCulture : (if g ≤ 70_000_000 then cs else 0) ≤ cs := by
    by_cases hc : g ≤ 70_000_000 <;> simp [hc]
  have h1 : c ≤ g * 25 / 100 := by
    exact Nat.le_trans (Nat.le_add_right _ _) (Nat.le_trans (Nat.le_add_right _ _)
      (Nat.le_trans (Nat.le_add_right _ _) (Nat.le_trans (Nat.le_add_right _ _) h)))
  have hm1 : min c (g * 25 / 100) = c := Nat.min_eq_left h1
  have h2 : d ≤ g * 25 / 100 - c := by
    apply Nat.le_sub_of_add_le'
    exact Nat.le_trans (Nat.le_add_right _ _) (Nat.le_trans (Nat.le_add_right _ _)
      (Nat.le_trans (Nat.le_add_right _ _) h))
  have hm2 : min d (g * 25 / 100 - c) = d := Nat.min_eq_left h2
  have h3 : (if g ≤ 70_000_000 then cs else 0) ≤ g * 25 / 100 - c - d := by
    apply Nat.le_sub_of_add_le'
    apply Nat.le_sub_of_add_le'
    calc
      c + (d + (if g ≤ 70_000_000 then cs else 0))
        = c + d + (if g ≤ 70_000_000 then cs else 0) := (Nat.add_assoc _ _ _).symm
      _ ≤ c + d + cs := Nat.add_le_add_left hCulture _
      _ ≤ c + d + cs + m := Nat.le_add_right _ _
      _ ≤ c + d + cs + m + p := Nat.le_add_right _ _
      _ ≤ g * 25 / 100 := h
  have hm3 : min (if g ≤ 70_000_000 then cs else 0) (g * 25 / 100 - c - d) =
      (if g ≤ 70_000_000 then cs else 0) := Nat.min_eq_left h3
  have h4 : m + p ≤ g * 25 / 100 - c - d - (if g ≤ 70_000_000 then cs else 0) := by
    apply Nat.le_sub_of_add_le'
    apply Nat.le_sub_of_add_le'
    apply Nat.le_sub_of_add_le'
    calc
      c + (d + ((if g ≤ 70_000_000 then cs else 0) + (m + p)))
        ≤ c + (d + (cs + (m + p))) :=
          Nat.add_le_add_left (Nat.add_le_add_left (Nat.add_le_add_right hCulture _) _) _
      _ = c + d + cs + m + p := by simp only [Nat.add_assoc]
      _ ≤ g * 25 / 100 := h
  have hm4 : min (m + p) (g * 25 / 100 - c - d - (if g ≤ 70_000_000 then cs else 0)) = m + p :=
    Nat.min_eq_left h4
  rw [hm1, hm2, hm3, hm4]
  simp

/-- 신용카드 등 소득공제액은 기본공제한도와 추가공제한도의 합을 초과할 수 없다. -/
theorem cardDeduction_le_total_cap (inp : CardSpendingInput) :
    cardDeduction inp ≤ cardBasicCap inp.grossSalary + cardAdditionalCap inp.grossSalary := by
  unfold cardDeduction
  dsimp only
  exact Nat.add_le_add
    (Nat.min_le_right _ _)
    (Nat.le_trans (Nat.min_le_right _ _) (Nat.min_le_right _ _))

end FormalizeLawKR.Tax.STCL
