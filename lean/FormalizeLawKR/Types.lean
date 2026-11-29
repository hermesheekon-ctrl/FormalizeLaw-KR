namespace FormalizeLawKR

/-- Non-negative Korean Won (원). -/
abbrev KRW := Nat

/-- Signed Korean Won (원), used for net tax adjustments, losses, or refunds. -/
abbrev SignedKRW := Int

/-- Normative hierarchy of Korean statutes and administrative rules (법령 위계). -/
inductive NormTier where
  | law
  | presidentialDecree
  | ministerialRule
  | notice
  | ntsPractice
  deriving Repr, DecidableEq

/-- Citation metadata linking a formalized rule to its statutory source. -/
structure Citation where
  statute : String
  article : String
  tier : NormTier
  effectiveYear : Nat
  deriving Repr, DecidableEq

/-- 국세기본법 제86조 / 소득세법 10원 미만 절사 (truncation below 10 KRW). -/
def truncate10 (n : Nat) : Nat :=
  (n / 10) * 10

/-- Truncating below 10 KRW never exceeds the original amount. -/
theorem truncate10_le (n : Nat) : truncate10 n ≤ n := by
  unfold truncate10
  exact Nat.div_mul_le_self n 10

/-- The result of `truncate10` is always a multiple of 10. -/
theorem truncate10_mod_ten (n : Nat) : truncate10 n % 10 = 0 := by
  unfold truncate10
  exact Nat.mul_mod_left (n / 10) 10

end FormalizeLawKR
