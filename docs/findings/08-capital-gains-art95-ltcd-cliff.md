# 08. 소득세법 제89조·제95조 — 1세대 1주택 고가주택 2년 거주 장특공제 28%p 절벽 및 보유 3년 미만 0% 요건

## 요약 (Executive Summary)

| 항목 | 내용 |
| --- | --- |
| **주제 유형** | 조세 절벽(Cliff) 및 경계 조건 결함 검증 (`LTCD Residence Cliff & 3-Year Floor`) |
| **대상 법령** | 소득세법 (시행일: 2026-07-01, 법률 제21221호) |
| **핵심 조문** | `제89조(비과세 양도소득)` 제1항제3호, `제95조(양도소득금액과 장기보유 특별공제액)` 제1항·제2항·제3항, `제104조` 제7항 |
| **코퍼스 출처** | `.cache/south-korea-law` (`HEAD`: `a4b84a6f3a94939b27bc20080a3deeabceb3c9f7`) |
| **참조 파일** | `법률/1949/소득세법/art-0089.md`, `법률/1949/소득세법/art-0095.md`, `법률/1949/소득세법/art-0104.md` |
| **Lean 4 형식 검증** | [`HighValueHome.lean`](../../lean/FormalizeLawKR/Tax/CapitalGains/HighValueHome.lean) (`oneHouse_exempt_below_12Eok`, `ltcdTable1_le_30`, `ltcdTable2_le_80`, `ltcdTable2_zero_below_3yr`, `regulated_multihome_zero_ltcd`, `ltcd_residence_cliff_witness`) |
| **외부 감사 연계** | [`docs/external_calculator_audit.md`](../external_calculator_audit.md) (`pchuri` 표 1·표 2 오기 및 다주택 중과 버그) |

1세대 1주택 고가주택(양도가액 12억 원 초과분 안분 과세)에 대해 `소득세법 제95조제2항`은 **거주기간 2년 충족 여부**에 따라 일반 표 1(연 2%, 최대 30%)과 1세대 1주택 표 2(보유 연 4% + 거주 연 4%, 최대 80%)를 불연속적으로 전환한다. 이로 인해 10년 보유 주택의 경우 **거주기간 1년 vs 2년 차이만으로 장기보유특별공제율이 20%에서 48%로 단번에 28%p 급등하는 극단적 절벽(cliff)**이 발생한다. 아울러 제2항 본문의 `"보유기간이 3년 이상인 것"` 전제로 인해 **2년 이상 거주하더라도 보유기간이 3년 미만이면 표 2 공제율 역시 0%**가 된다.

---

## 법령 원문 (Verbatim Statutory Text)

> **출처**: `.cache/south-korea-law` (commit `a4b84a6f3a94939b27bc20080a3deeabceb3c9f7`)

### 1) `소득세법` 제89조제1항제3호 (`법률/1949/소득세법/art-0089.md`)

```text
제89조(비과세 양도소득)
① 다음 각 호의 소득에 대해서는 양도소득에 대한 소득세(이하 “양도소득세”라 한다)를 과세하지 아니한다.
3. 다음 각 목의 어느 하나에 해당하는 주택(주택 및 이에 딸린 토지의 양도 당시 실지거래가액의 합계액이 12억원을 초과하는 고가주택은 제외한다)과 이에 딸린 토지로서 건물이 정착된 면적에 지역별로 대통령령으로 정하는 배율을 곱하여 산정한 면적 이내의 토지(이하 이 조에서 “주택부수토지”라 한다)의 양도로 발생하는 소득
가. 1세대가 1주택을 보유하는 경우로서 대통령령으로 정하는 요건을 충족하는 주택
나. 1세대가 1주택을 양도하기 전에 다른 주택을 대체취득하거나 상속, 동거봉양, 혼인 등으로 인하여 2주택 이상을 보유하는 경우로서 대통령령으로 정하는 주택
```

### 2) `소득세법` 제95조제1항~제3항 (`법률/1949/소득세법/art-0095.md`)

```text
제95조(양도소득금액과 장기보유 특별공제액)
① 양도소득금액은 양도차익에서 장기보유 특별공제액을 공제한 금액으로 한다.
②제1항에서 “장기보유 특별공제액”이란 제94조제1항제1호에 따른 자산(제104조제3항에 따른 미등기양도자산과 같은 조 제7항 각 호에 따른 자산은 제외한다)으로서 보유기간이 3년 이상인 것 및 제94조제1항제2호가목에 따른 자산 중 조합원입주권(조합원으로부터 취득한 것은 제외한다)에 대하여 그 자산의 양도차익(조합원입주권을 양도하는 경우에는 「도시 및 주거환경정비법」 제74조에 따른 관리처분계획 인가 및 「빈집 및 소규모주택 정비에 관한 특례법」 제29조에 따른 사업시행계획인가 전 토지분 또는 건물분의 양도차익으로 한정한다)에 다음 표 1에 따른 보유기간별 공제율을 곱하여 계산한 금액을 말한다. 다만, 대통령령으로 정하는 1세대 1주택(이에 딸린 토지를 포함한다)에 해당하는 자산의 경우에는 그 자산의 양도차익에 다음 표 2에 따른 보유기간별 공제율을 곱하여 계산한 금액과 같은 표에 따른 거주기간별 공제율을 곱하여 계산한 금액을 합산한 것을 말한다.
![]()
![]()
③ 제89조제1항제3호에 따라 양도소득의 비과세대상에서 제외되는 고가주택(이에 딸린 토지를 포함한다) 및 같은 항 제4호 각 목 외의 부분 단서에 따라 양도소득의 비과세대상에서 제외되는 조합원입주권에 해당하는 자산의 양도차익 및 장기보유 특별공제액은 제1항에도 불구하고 대통령령으로 정하는 바에 따라 계산한 금액으로 한다.
```

> 참고: `south-korea-law` 마크다운 코퍼스에서는 `제95조제2항`의 **표 1**과 **표 2**가 이미지 표(`![]()`)로 수록되어 있으며, 국가법령정보센터 원문 표에 따른 공제율 구조는 [`HighValueHome.lean`](../../lean/FormalizeLawKR/Tax/CapitalGains/HighValueHome.lean)에 형식화되어 있다:
> - **표 1 (일반)**: 보유기간 3년 이상부터 연 2%씩 최대 30%(15년 이상)
> - **표 2 (1세대 1주택, 거주기간 2년 이상)**: 보유기간 3년 이상 연 4%(최대 40%) + 거주기간 2년 이상 연 4%(최대 40%), 합산 최대 80%
> - **조정대상지역 다주택(`제104조제7항` 각 호)**: `제95조제2항` 본문 괄호에 따라 장기보유특별공제 적용 제외(`0%`).

---

## 구체적 절벽 사례 및 구조 분석 (Concrete Cliff Analysis)

### 1) 거주기간 2년 미만 vs 2년 이상: 28%p 공제율 절벽 (`ltcd_residence_cliff_witness`)

동일한 1세대 1주택 고가주택(`양도가액 20억 원`, `취득가액 및 필요경비 10억 원`, `보유기간 10년`)에 대해 거주기간만 1년과 2년으로 달리한 경우:

| 구분 | 거주 1년 (`cliffInput1Yr`) | 거주 2년 (`cliffInput2Yr`) | 차이 |
| --- | ---: | ---: | ---: |
| **총 양도차익** | `1,000,000,000원` | `1,000,000,000원` | — |
| **고가주택 과세대상 양도차익** (`× (20억 - 12억) / 20억`) | `400,000,000원` | `400,000,000원` | — |
| **적용 공제표** | 표 1 (거주 2년 미만) | 표 2 (거주 2년 이상) | 표 전환 |
| **장특공제율 (`ltcdRatePct`)** | **20%** (`10년 × 2%`) | **48%** (`보유 40% + 거주 8%`) | **+28%p 절벽** |
| **장기보유특별공제액** | `80,000,000원` | `192,000,000원` | `+112,000,000원` |
| **양도소득 과세표준** (`기본공제 250만 차감`) | `317,500,000원` | `205,500,000원` | `-112,000,000원` |
| **결정세액 (`determinedTax`)** | **`101,060,000원`** | **`58,150,000원`** *(기본세율 적용)* | **`-42,910,000원` 급감** |

### 2) 보유기간 3년 미만 0% 가드 누락 버그 발견 사례 (`ltcdTable2_zero_below_3yr`)

- `제95조제2항` 본문은 `"보유기간이 3년 이상인 것"`을 표 1과 표 2 모두의 공통 전제 요건으로 두고 있다.
- 따라서 예컨대 2년 보유·2년 거주한 1세대 1주택 고가주택의 경우 거주기간 요건(2년)은 충족했으나 보유기간 요건(3년 이상)을 충족하지 못했으므로 장특공제율은 `0%`여야 한다.
- 프로젝트 내 외부 계산기 차분 감사([`docs/external_calculator_audit.md`](../external_calculator_audit.md)) 과정에서 `UpstageAI`와의 양방향 교차 검증을 통해 초기 모델의 3년 미만 보유 가드 누락을 조기에 발견·수정하고 `ltcdTable2_zero_below_3yr` 정리를 추가 증명하였다.
- 또한 외부 오픈소스 `pchuri/korean-capital-gains-tax-mcp`는 표 1 상수표 오기(`10~40%`), 표 2 거주기간 무시 및 상한 `52%` 절단(본 프로젝트 `20년 보유·20년 거주` 사례에서 `134,620,000원` 과다 산정), 다주택 중과 시 누진공제 누락 등 중대 결함을 보였다.

---

## Lean 4 형식 검증 (Formal Verification)

[`lean/FormalizeLawKR/Tax/CapitalGains/HighValueHome.lean`](../../lean/FormalizeLawKR/Tax/CapitalGains/HighValueHome.lean)에서 다음 정리들을 증명하였다.

```lean
theorem oneHouse_exempt_below_12Eok (inp : CapitalGainsInput)
    (hExempt : inp.isOneHouseExempt = true)
    (hPrice : inp.salePrice ≤ highValueThreshold) :
    (computeCapitalGainsTax inp).taxableGain = 0 ∧
      (computeCapitalGainsTax inp).determinedTax = 0

theorem ltcdTable1_le_30 (holdingYears : Nat) :
    ltcdTable1RatePct holdingYears ≤ 30

theorem ltcdTable2_le_80 (holdingYears residenceYears : Nat) :
    ltcdTable2RatePct holdingYears residenceYears ≤ 80

theorem ltcdTable2_zero_below_3yr (holdingYears residenceYears : Nat) (h : holdingYears < 3) :
    ltcdTable2RatePct holdingYears residenceYears = 0

theorem regulated_multihome_zero_ltcd (inp : CapitalGainsInput)
    (hNotExempt : inp.isOneHouseExempt = false)
    (hMulti : inp.isRegulatedMultiHome = true) :
    effectiveLtcdRatePct inp = 0

theorem ltcd_residence_cliff_witness :
    let res1 := computeCapitalGainsTax cliffInput1Yr
    let res2 := computeCapitalGainsTax cliffInput2Yr
    res1.ltcdRatePct = 20 ∧ res2.ltcdRatePct = 48 ∧ res2.determinedTax < res1.determinedTax := by
  decide
```
