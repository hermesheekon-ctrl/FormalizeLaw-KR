namespace FormalizeLawKR.Linter

/-- Statutory index extracted from an `open.law.go.kr` XML statute for kernel-checked linting. -/
structure StatuteIndex where
  name : String
  effectiveDate : Nat
  activeKeys : List String
  repealedKeys : List String
  sunsetDates : List (String × Nat)
  rawKeys : List String
  activeSubKeys : List String := []
  rawChildKeys : List String := []
  deriving Repr, DecidableEq

/-- Classification of static lint defects detected in a Korean statute. -/
inductive FindingKind where
  | deadReference
  | unclosedParen
  | duplicateDesignation
  | expiredSunsetRef
  | brokenJunyong
  deriving Repr, DecidableEq

/-- Checks whether an article reference is dead (missing from active keys or explicitly repealed). -/
def isDeadRef (idx : StatuteIndex) (targetKey : String) : Bool :=
  !(idx.activeKeys.contains targetKey) || idx.repealedKeys.contains targetKey

/-- Checks whether a paragraph/subparagraph reference is dead. -/
def isDeadSubRef (idx : StatuteIndex) (articleKey subKey : String) : Bool :=
  isDeadRef idx articleKey || !(idx.activeSubKeys.contains subKey)

/-- Checks whether a mutatis mutandis (`준용`) reference points to a missing or repealed article. -/
def isBrokenJunyong (idx : StatuteIndex) (targetKey : String) : Bool :=
  isDeadRef idx targetKey

private def matchingClose (openCh : Char) : Char :=
  if openCh == '(' then ')'
  else if openCh == '[' then ']'
  else '」'

private def checkParenList : List Char → List Char → Bool
  | [], stack => !stack.isEmpty
  | c :: cs, stack =>
    if c == '(' || c == '[' || c == '「' then
      checkParenList cs (c :: stack)
    else if c == ')' || c == ']' || c == '」' then
      match stack with
      | [] => true
      | top :: rest =>
        if matchingClose top == c then
          checkParenList cs rest
        else
          true
    else
      checkParenList cs stack

/-- Returns `true` if `s` contains unclosed or mismatched `( )`, `[ ]`, or `「 」` delimiters. -/
def hasUnbalancedParens (s : String) : Bool :=
  checkParenList s.toList []

/-- Counts occurrences of `k` in `keys`. -/
def countKey (k : String) : List String → Nat
  | [] => 0
  | x :: xs => (if x == k then 1 else 0) + countKey k xs

/-- Returns `true` if `k` appears more than once in `keys`. -/
def hasDuplicateKey (keys : List String) (k : String) : Bool :=
  countKey k keys > 1

private def hasExpiredSunsetEntry (k : String) (refDate : Nat) : List (String × Nat) → Bool
  | [] => false
  | (key, d) :: rest =>
    (key == k && d < refDate) || hasExpiredSunsetEntry k refDate rest

/-- Returns `true` if `targetKey` has a sunset deadline strictly earlier than `refDate` (`YYYYMMDD`). -/
def isExpiredSunsetRef (idx : StatuteIndex) (targetKey : String) (refDate : Nat) : Bool :=
  hasExpiredSunsetEntry targetKey refDate idx.sunsetDates

-- ============================================================================
-- Soundness lemmas
-- ============================================================================

/-- The empty string has balanced delimiters. -/
theorem hasUnbalancedParens_balanced_empty : hasUnbalancedParens "" = false := by
  decide

/-- Soundness of `isDeadRef`: if `k` is not active or is repealed, `isDeadRef` returns `true`. -/
theorem isDeadRef_of_not_active_or_repealed (idx : StatuteIndex) (k : String)
    (h : k ∉ idx.activeKeys ∨ k ∈ idx.repealedKeys) :
    isDeadRef idx k = true := by
  simp only [isDeadRef, Bool.or_eq_true, Bool.not_eq_true', List.contains_eq_mem,
    decide_eq_false_iff_not, decide_eq_true_eq]
  exact h

/-- Exact characterization of `isDeadRef idx k = true`. -/
theorem isDeadRef_eq_true_iff (idx : StatuteIndex) (k : String) :
    isDeadRef idx k = true ↔ k ∉ idx.activeKeys ∨ k ∈ idx.repealedKeys := by
  simp only [isDeadRef, Bool.or_eq_true, Bool.not_eq_true', List.contains_eq_mem,
    decide_eq_false_iff_not, decide_eq_true_eq]

/-- An empty key list contains no duplicates. -/
theorem hasDuplicateKey_nil (k : String) : hasDuplicateKey [] k = false := by
  simp [hasDuplicateKey, countKey]

/-- Two consecutive identical keys always trigger `hasDuplicateKey`. -/
theorem hasDuplicateKey_cons_cons_same (k : String) (xs : List String) :
    hasDuplicateKey (k :: k :: xs) k = true := by
  simp [hasDuplicateKey, countKey]
  omega

/-- If `sunsetDates` is empty, `isExpiredSunsetRef` is always `false`. -/
theorem isExpiredSunsetRef_nil (idx : StatuteIndex) (k : String) (refDate : Nat)
    (h : idx.sunsetDates = []) :
    isExpiredSunsetRef idx k refDate = false := by
  simp [isExpiredSunsetRef, h, hasExpiredSunsetEntry]

private theorem hasExpiredSunsetEntry_of_mem (entries : List (String × Nat))
    (k : String) (d refDate : Nat)
    (hmem : (k, d) ∈ entries) (hlt : d < refDate) :
    hasExpiredSunsetEntry k refDate entries = true := by
  induction entries with
  | nil => cases hmem
  | cons hd tl ih =>
    rcases hd with ⟨key, date⟩
    simp only [hasExpiredSunsetEntry, Bool.or_eq_true, Bool.and_eq_true, beq_iff_eq,
      decide_eq_true_eq]
    cases List.mem_cons.mp hmem with
    | inl heq =>
      cases heq
      left
      exact ⟨rfl, hlt⟩
    | inr htl =>
      right
      exact ih htl

/-- If `(k, d) ∈ idx.sunsetDates` and `d < refDate`, `isExpiredSunsetRef` returns `true`. -/
theorem isExpiredSunsetRef_of_mem (idx : StatuteIndex) (k : String) (d refDate : Nat)
    (hmem : (k, d) ∈ idx.sunsetDates) (hlt : d < refDate) :
    isExpiredSunsetRef idx k refDate = true :=
  hasExpiredSunsetEntry_of_mem idx.sunsetDates k d refDate hmem hlt

end FormalizeLawKR.Linter
