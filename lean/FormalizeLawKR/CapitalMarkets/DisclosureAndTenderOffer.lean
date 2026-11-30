import FormalizeLawKR.Types

namespace FormalizeLawKR.CapitalMarkets

/-!
# 자본시장과 금융투자업에 관한 법률 — 공시·공개매수·단기매매차익·불공정거래 과징금

`자본시장과 금융투자업에 관한 법률` 및 `동법 시행령`의 4대 핵심 정량 규범을
정수 기반(지분율은 `bps : Nat`, `10000 = 100.00%`, `500 = 5.00%`, `100 = 1.00%`)으로 형식화한다:

1. **5% 대량보유 및 1% 변동 보고 의무** (`법 제147조제1항`)
2. **장외 매수 의무공개매수 (6개월·10인·5% 룰)** (`법 제133조제3항`, `시행령 제140조`)
3. **내부자 단기매매차익 반환 (6개월 룰)** (`법 제172조제1항`, `시행령 제195조`)
4. **불공정거래 과징금 상한 (부당이득 2배 / 산정곤란 시 40억 원)** (`법 제429조의2제1항`)
-/

/-- A. 5% 대량보유 보고 의무 (`자본시장법 제147조제1항`):
본인과 특별관계자 보유 주식등의 합계가 발행주식등 총수의 100분의 5(500 bps) 이상인 경우 보고 의무 발생. -/
def requiresInitial5PctReport (holdingBps : Nat) : Bool :=
  decide (holdingBps ≥ 500)

/-- A-2. 1% 변동 보고 의무 (`자본시장법 제147조제1항`):
대량보유자(`prevBps ≥ 500`)의 보유 비율이 100분의 1(100 bps) 이상 변동(증가 또는 감소)한 경우 보고 의무 발생. -/
def requiresChange1PctReport (prevBps currBps : Nat) : Bool :=
  decide (prevBps ≥ 500 ∧ (if currBps ≥ prevBps then currBps - prevBps ≥ 100 else prevBps - currBps ≥ 100))

/-- 5% 보고 경계(499 bps vs 500 bps) 단차(cliff) 실증 정리. -/
theorem initial5Pct_cliff_witness :
    requiresInitial5PctReport 499 = false ∧ requiresInitial5PctReport 500 = true := by
  decide

/-- 종전·현재 지분율이 모두 5%(500 bps) 이상인 구간에서 1% 변동 보고 의무는 |a - b|에 대해 대칭이다. -/
theorem change1Pct_symmetric (a b : Nat) (ha : a ≥ 500) (hb : b ≥ 500) :
    requiresChange1PctReport a b = requiresChange1PctReport b a := by
  unfold requiresChange1PctReport
  by_cases hba : b ≥ a <;> by_cases hab : a ≥ b
  · have heq : a = b := Nat.le_antisymm hba hab
    subst heq
    rfl
  · simp [ha, hb, hba, hab]
  · simp [ha, hb, hba, hab]
  · omega

/-- B. 장외 주식등 취득 명세 (`자본시장법 제133조제3항` 및 `시행령 제140조`). -/
structure OffMarketAcquisition where
  offMarket : Bool
  periodMonths : Nat
  counterpartyCount : Nat
  resultingCombinedBps : Nat
  deriving Repr, DecidableEq

/-- 의무공개매수 적용 여부 (`자본시장법 제133조제3항`, `시행령 제140조`):
증권시장 밖(`offMarket = true`)에서 6개월(`periodMonths ≤ 6`) 동안 10인 이상(`counterpartyCount ≥ 10`)으로부터 매수하여
본인 및 특별관계자 합계 보유비율이 5%(`500 bps`) 이상이 되는 경우 공개매수 의무 발생. -/
def requiresMandatoryTenderOffer (acq : OffMarketAcquisition) : Bool :=
  decide (acq.offMarket = true ∧ acq.periodMonths ≤ 6 ∧ acq.counterpartyCount ≥ 10 ∧ acq.resultingCombinedBps ≥ 500)

/-- 증권시장 내 매수(`offMarket = false`)는 제133조제3항 의무공개매수 대상에서 제외된다. -/
theorem tenderOffer_exempt_on_exchange (acq : OffMarketAcquisition) (h : acq.offMarket = false) :
    requiresMandatoryTenderOffer acq = false := by
  unfold requiresMandatoryTenderOffer
  simp [h]

/-- 의무공개매수 상대방 수 경계(6개월·500 bps 조건에서 9명 vs 10명) 실증 정리. -/
theorem tenderOffer_counterparty_cliff_witness :
    requiresMandatoryTenderOffer
      { offMarket := true, periodMonths := 6, counterpartyCount := 9, resultingCombinedBps := 500 } = false ∧
    requiresMandatoryTenderOffer
      { offMarket := true, periodMonths := 6, counterpartyCount := 10, resultingCombinedBps := 500 } = true := by
  decide

/-- C. 내부자·주요주주 단기매매 거래 명세 (`자본시장법 제172조제1항`). -/
structure ShortSwingTrade where
  isInsiderOr10Pct : Bool
  holdingMonths : Nat
  buyPrice : KRW
  sellPrice : KRW
  shares : Nat
  deriving Repr, DecidableEq

/-- 단기매매차익 반환액 (`자본시장법 제172조제1항`, `시행령 제195조제1항제1호` 순수 매매차익 모델):
임직원 또는 주요주주가 6개월 이내(`holdingMonths ≤ 6`) 매수 후 매도(또는 매도 후 매수)하여 이익(`sellPrice > buyPrice`)을 얻은 경우
매매차익 `(sellPrice - buyPrice) * shares` 반환. -/
def shortSwingDisgorgement (t : ShortSwingTrade) : KRW :=
  if t.isInsiderOr10Pct ∧ t.holdingMonths ≤ 6 ∧ t.sellPrice > t.buyPrice then
    (t.sellPrice - t.buyPrice) * t.shares
  else
    0

/-- 보유·매매 간격이 6개월을 초과(`holdingMonths > 6`)하면 단기매매차익 반환액은 0이다. -/
theorem shortSwing_zero_beyond_6months (t : ShortSwingTrade) (h : t.holdingMonths > 6) :
    shortSwingDisgorgement t = 0 := by
  unfold shortSwingDisgorgement
  have hnot : ¬ (t.holdingMonths ≤ 6) := Nat.not_le_of_gt h
  simp [hnot]

/-- 매도가가 매수가 이하(`sellPrice ≤ buyPrice`)이면 반환할 단기매매차익은 0이다. -/
theorem shortSwing_zero_if_loss (t : ShortSwingTrade) (h : t.sellPrice ≤ t.buyPrice) :
    shortSwingDisgorgement t = 0 := by
  unfold shortSwingDisgorgement
  have hnot : ¬ (t.sellPrice > t.buyPrice) := Nat.not_lt_of_ge h
  simp [hnot]

/-- D. 불공정거래 과징금 법정 상한 (`자본시장법 제429조의2제1항`):
부당이득(미실현 이익·회피 손실액 포함) 산정 가능 시 그 2배, 없거나 산정 곤란 시 40억 원(`4_000_000_000`). -/
def unfairTradingPenaltyCap (illicitGain : KRW) (gainComputable : Bool) : KRW :=
  if gainComputable then illicitGain * 2 else 4_000_000_000

/-- 부당이득 산정 가능 시 과징금 상한은 부당이득의 2배이다. -/
theorem penaltyCap_computable_eq_double (illicitGain : KRW) :
    unfairTradingPenaltyCap illicitGain true = illicitGain * 2 := by
  rfl

/-- 부당이득이 없거나 산정 곤란한 경우 과징금 상한은 40억 원이다. -/
theorem penaltyCap_incomputable_eq_4B (illicitGain : KRW) :
    unfairTradingPenaltyCap illicitGain false = 4_000_000_000 := by
  rfl

end FormalizeLawKR.CapitalMarkets
