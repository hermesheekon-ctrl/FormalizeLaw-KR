# 외부 오픈소스 한국 세금 계산기 차분 감사 보고서

## 1. 감사 개요 (Audit Overview)

본 문서는 `FormalizeLaw-KR`의 **Lean 4 형식 검증 평가기**(`lean/.lake/build/bin/formalizelaw-kr-eval --batch`)를 기준으로, 실제 공개된 두 오픈소스 한국 세금 계산기 MCP 프로젝트를 동일 입력 벡터(모듈별 150건, 총 1,050건 비교 실행)로 차분 테스트(Differential Testing)하고, 모든 불일치의 원인을 원시 소스코드 수준에서 분류·검증한 감사 보고서입니다.

- **감사 대상 외부 저장소 1 — UpstageAI**:
  - URL: [`https://github.com/UpstageAI/korean-tax-calc-mcp`](https://github.com/UpstageAI/korean-tax-calc-mcp)
  - 커밋 해시 (`HEAD`): `e8b8c08ac7ea1f916bc47ba4f5b4a210896f01f2`
  - 감사 범위: 근로소득 연말정산(`SETTLEMENT`, 신용카드 공제 제외), 금융소득 비교과세(`ART62` / `dividend_tax_credit`), 부동산 양도소득세(`CAPGAINS` / `capital_gains_income`, 2025·2026 기준일), 법인세 최저한세(`AMT` / `calc_cit.min_tax_adjust`)
- **감사 대상 외부 저장소 2 — pchuri**:
  - URL: [`https://github.com/pchuri/korean-capital-gains-tax-mcp`](https://github.com/pchuri/korean-capital-gains-tax-mcp)
  - 커밋 해시 (`HEAD`): `c5f50c69d0cd21d31a12ab362acf09f07cc24b74`
  - 감사 범위: 부동산 양도소득세(`CAPGAINS` / `BaseCalculator.calculateCapitalGainsTax`, 2025·2026 기준일)
- **실행 도구**: `PYTHONPATH=python python3 -m formalizelaw_kr.diff_test.external_audit --upstage .cache/upstage-tax-calc --pchuri .cache/pchuri-capgains`
- **난수 시드 / 테스트 규모**: `seed=20261130`, 도메인별 경계값·절벽(cliff) 사례 + 무작위 가구·거래 각 **150건** (총 **1,050건** 교차 비교; 지방소득세 10%는 별도 항목으로 정규화하여 분리 비교)

---

## 2. 모듈별 차분 테스트 요약표

| 외부 도구 | 모듈(도메인) | 총 건수 | 완전 일치 | 10원 절사 정규화 일치 | 실질 오류 (`Bug`) | 구법 파라미터 (`Outdated`) | 단수·절사 차이 (`Rounding`) | 적용 범위 차이 (`Scope`) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `UpstageAI` | `SETTLEMENT` (카드=0) | 150 | 79 | **150** | **0** | 0 | 71 | 0 |
| `UpstageAI` | `ART62` (금융소득 비교과세) | 150 | 144 | **144** | **0** | 0 | 0 | 6 |
| `UpstageAI` | `CAPGAINS` (`2025-06-01`) | 150 | 54 | **121** | **0** | 0 | 67 | 29 |
| `UpstageAI` | `CAPGAINS` (`2026-06-01`) | 150 | 53 | **120** | **0** | 0 | 67 | 30 |
| `UpstageAI` | `AMT` (최저한세·이월) | 150 | 128 | **128** | **22** | 0 | 0 | 0 |
| `pchuri` | `CAPGAINS` (`2025-06-01`) | 150 | 48 | 55 | **86** | **5** | 7 | 4 |
| `pchuri` | `CAPGAINS` (`2026-06-01`) | 150 | 47 | 54 | **87** | **5** | 7 | 4 |
| **합계** | **7개 감사 스위트** | **1,050** | **553** | **772** | **195** | **10** | **219** | **73** |

> 참고: `UpstageAI`는 개별 거주자의 신용카드 등 사용금액 소득공제(`조세특례제한법 제126조의2`)를 미지원으로 명시하고 있어(`server.py:12398`), `SETTLEMENT` 감사는 카드 사용액 `0` 조건에서 소득세법 제47조·제55조·제59조·제59조의2 파이프라인을 검증하였다.

---

## 3. 확정 불일치 사례 및 근본 원인 분석 (Minimal Counterexamples)

### A. `pchuri/korean-capital-gains-tax-mcp` — 중대 산식 결함 및 구법 세율

#### 1. [실질 오류 `GENUINE_BUG`] 장기보유특별공제 표 1 (일반 공제율 6%~30% → 오기 10%~40%)
- **근거 위치**: `.cache/pchuri-capgains/src/utils/constants.ts:45-55` (`LONG_TERM_DEDUCTION_RATES.generalRate`)
- **원인**: 현행 소득세법 제95조 제2항 표 1은 보유 3년 이상 연 2%씩 **6%(3년) ~ 30%(15년 이상)**이나, `pchuri`는 `3년=10%, 4년=12%, 5년=16%, ..., 11년 이상=40%`라는 잘못된 상수표를 사용한다.
- **최소 반례 (`case_index=0`, 2025-06-01 양도)**:
  - 입력: `sale=2,000,000,000원`, `acq=1,000,000,000원`, `보유=10년`, `거주=1년`, `1세대1주택=True` (거주 2년 미만으로 표 1 대상)
  - Lean 4 법정 산출: 과세대상 차익 `400,000,000원`, 표 1 공제율 **20%** (`80,000,000원`), 과세표준 `317,500,000원` → **`101,060,000원`**
  - `pchuri` 산출: 표 1 공제율 **36%** 오적용 (`144,000,000원`), 과세표준 `253,500,000원` → **`76,390,000원`** (**24,670,000원 과소 산정**)

#### 2. [실질 오류 `GENUINE_BUG`] 장기보유특별공제 표 2 (거주기간 무시 및 상한 52% 오기)
- **근거 위치**: `.cache/pchuri-capgains/src/utils/constants.ts:45-55`, `.cache/pchuri-capgains/src/utils/tax-rates.ts:52-72` (`getLongTermDeductionRate`)
- **원인**: 소득세법 제95조 제2항 표 2는 `보유 연 4%(최대 40%) + 거주 연 4%(최대 40%) = 최대 80%`이나, `pchuri`는 `hasResidenceRequirement: boolean`만 받아 `residenceYears`를 전혀 반영하지 않으며, 2년 거주를 가정한 고정표(`3년=22% ~ 11년+=52%`)로 상한을 **52%**로 잘라버린다(3년=22% vs 20%, 11년+=52% vs 48% 자체도 오류).
- **최소 반례 (`case_index=7`, 2025-06-01 양도)**:
  - 입력: `sale=3,000,000,000원`, `acq=1,000,000,000원`, `보유=20년`, `거주=20년`, `1세대1주택=True`
  - Lean 4 법정 산출: 과세대상 차익 `1,200,000,000원`, 표 2 공제율 **80%** (`960,000,000원`), 과세표준 `237,500,000원` → **`70,310,000원`**
  - `pchuri` 산출: 표 2 공제율 **52%** 오적용 (`624,000,000원`), 과세표준 `573,500,000원` → **`204,930,000원`** (**134,620,000원·약 2.9배 과다 산정**)

#### 3. [실질 오류 `GENUINE_BUG`] 다주택 중과 시 누진공제 누락 (전액 최고한계세율 정액 부과)
- **근거 위치**: `.cache/pchuri-capgains/src/calculators/base-calculator.ts:217-232`, `.cache/pchuri-capgains/src/utils/tax-rates.ts:121-136`
- **원인**: 한시 배제 기간(`2022-05-10 ~ 2026-05-09`) 종료 후(`2026-06-01`) 조정대상지역 다주택 중과가 활성화되면 `isHeavyTax = true`가 되는데, `base-calculator.ts:228`이 `taxableIncome * (applicableTaxRate / 100)`으로 계산해 **과세표준 전액에 `(최고한계세율 + 20%p)`를 누진공제 없이 정액 적용**한다.
- **최소 반례 (`case_index=8`, 2026-06-01 양도)**:
  - 입력: `sale=1,500,000,000원`, `acq=800,000,000원`, `보유=15년`, `1세대1주택=False`, `조정대상지역 다주택=True` (`과세표준=697,500,000원`)
  - 법정 중과 산출(`UpstageAI` 확인): `기본세율(257,010,000원) + 697,500,000 × 20% = 396,510,000원` (Lean 기본세율 `257,010,000원`)
  - `pchuri` 산출: `697,500,000 × 62%` (42%+20%, 누진공제 35,940,000원 누락) = **`432,450,000원`** (**35,940,000원 과다 부과**)

#### 4. [구법 파라미터 `OUTDATED_PARAMETER` / 단수 차이 `ROUNDING_DIFFERENCE`]
- **단기보유 주택 세율 구법 잔존** (`constants.ts:29-34`, `tax-rates.ts:77-84`): `2021-06-01` 이후 주택 단기세율은 `1년 미만 70% / 1~2년 60%`이나 `pchuri`는 `50% / 40%`를 적용함 (`5건`).
- **10원 미만 절사 누락** (`base-calculator.ts:244`): `Math.floor`로 1원 단위만 절사하여 국세기본법 제86조(10원 미만 절사)와 1~9원 차이 발생 (`7건`, 예: `194,106,183원` vs Lean `194,106,180원`).

---

### B. `UpstageAI/korean-tax-calc-mcp` — 내부 불일치 1건 및 단수·범위 차이

#### 1. [실질 오류 `GENUINE_BUG`] `min_tax_adjust`의 최저한세 산정 단수처리 내부 불일치 (1원 과다 바닥)
- **근거 위치**: `.cache/upstage-tax-calc/korean_tax_calc_mcp/engine/calc_cit.py:704-712` (`min_tax`) vs `781-787` (`_min_tax_amount`)
- **원인**: `UpstageAI`의 `min_tax()`는 v0.25.5 수정 주석(*"종전 반올림을 0.25.5에서 고침"*)과 함께 `_floor()` / `math.floor()`(원 미만 버림)를 사용하지만, `min_tax_adjust()`가 호출하는 내부 헬퍼 `_min_tax_amount()`(786~787행)는 여전히 `won(base * rate)`(반올림)을 사용한다. 이로 인해 소수점 0.5원 이상인 경우 **동일 저장소 내 `minimum_tax`와 `minimum_tax_adjustment`의 최저한세액이 1원 어긋나며**, 이월공제·차감세액이 1원 틀어진다 (`22/150건`).
- **최소 반례 (`case_index=71`, `AMT`)**:
  - 입력: `corpBase=741,432,887원`, `sme=False`, `taxBefore=120,872,248원`, `floor(min_tax)=74,143,288원`, `credit=105,614,351원`
  - Lean 4 산출: `(차감세액=74,143,288, 당기공제=46,728,960, 이월=58,885,391)`
  - `UpstageAI` `min_tax_adjust` 산출: `(차감세액=74,143,289, 당기공제=46,728,959, 이월=58,885,392)` (`741,432,887 × 0.10 = 74,143,288.7`을 `won()`이 반올림)

#### 2. [적용 범위 차이 `SCOPE_DIFFERENCE`] 소득세법 제62조 음수 `other_base` 거절
- **근거 위치**: `.cache/upstage-tax-calc/korean_tax_calc_mcp/server.py:6627, 6700-6704` (`dividend_tax_credit`)
- **원인**: 종합소득공제가 금융소득 외 타 소득보다 커서 `other_base < 0`인 경우 계산을 거부한다 (`6/150건`). 이로 인해 `Art62.lean`의 핵심 역전방지 증인(`naive_general_can_reverse`)을 평가하지 못한다.
- **최소 반례 (`case_index=1`, `ART62`)**:
  - 입력: `financialIncome=21,000,000원`, `otherComprehensiveIncome=0원`, `deductions=1,500,000원`
  - Lean 4 산출: 제1호 일반 `2,800,000원` < 제2호 비교 `2,940,000원` → **`2,940,000원`** (비교과세 작동)
  - `UpstageAI` 출력: `ERROR: 과세표준 19,500,000원 < 이자소득등(Gross-up 포함) 21,000,000원 — 종합소득공제가 금융소득 외 소득보다 큰 경우는 지원하지 않음`

#### 3. [단수·범위 차이 `ROUNDING_DIFFERENCE` / `SCOPE_DIFFERENCE`]
- **10원 미만 절사 정책 차이** (`engine/rounding.py:16-22`): `UpstageAI`는 산출·결정세액을 1원 단위로 반환하고 납부세액 키(`PAYABLE_KEYS`)에만 10원 절사를 적용한다(`SETTLEMENT` 71건, `CAPGAINS` 66건에서 1~9원 차이; `truncate10` 정규화 후 `SETTLEMENT` **150/150 완전 일치**).
- **고가주택 안분 단일 절사 vs 2단계 절사** (`engine/calc_capgains.py:324`):
  - 입력 (`case_index=126`): `sale=2,092,931,814원`, `acq=763,291,334원`, `보유=7년`, `거주=7년`, `1세대1주택=True`
  - `UpstageAI`는 `_floor(양도차익, 공제율, 양도가액 - 12억, div=양도가액)`(시행령 제160조① 단일 나눗셈)으로 `산출세액=73,959,209원`을 산출하고, Lean 4는 `taxableGain` 먼저 절사 후 공제율을 곱해 `73,959,210원`을 산출(1원 차이, 10원 절사 시 10원 차이).
- **양도소득세 범위 차이 (`29~30건`)**: `UpstageAI`는 1세대 1주택 비과세 시 2년 미만 보유를 입력 오류로 차단하고(`calc_capgains.py:235`), 2년 미만 일반 양도에는 제104조 단기세율(60%/70%)을 적용하며, `2025-06-01` 양도분에는 다주택 중과 한시 배제(시행령 제167조의3①12호의2)를, `2026-06-01` 양도분에는 +20%p 중과를 적용한다.

---

## 4. 양방향 검증 성과: 자체 형식 모델(`HighValueHome.lean`) 결함 발견 및 수정

차분 테스트 과정에서 `UpstageAI`와 `pchuri` **양쪽 모두가** `(sale=1,500,000,000원, acq=800,000,000원, 보유=2년, 거주=2년, 1세대1주택=True)` 사례에서 `32,685,000원`(장기보유특별공제 **0%**)을 산출한 반면, 기존 Lean 4 모델(`HighValueHome.lean`)은 `28,765,000원`(거주분 **8%** 적용)을 산출하는 불일치가 탐지되었다.

- **원인**: `소득세법 제95조 제2항 본문`은 **보유기간이 3년 이상인 자산**에 한하여 장기보유특별공제(표 1·표 2 모두 포함)를 허용하나, 기존 `ltcdTable2RatePct` 정의가 `holdingYears < 3`일 때 보유기간 항만 `0`으로 두고 거주기간 항(`if residenceYears < 2 then 0 else ...`)을 합산하고 있었다.
- **조치**: `lean/FormalizeLawKR/Tax/CapitalGains/HighValueHome.lean`과 `python/formalizelaw_kr/diff_test/reference.py`에 `holdingYears < 3 → 0` 전체 가드를 추가하고, 정리 `ltcdTable2_zero_below_3yr`를 Lean 4 커널로 기계 증명 완료하였다(`lake build` 및 1,000건 내부 차분 테스트 전수 통과).

---

## 5. 검토 범위 및 한계 (Limitations)

본 차분 감사 결과는 다음의 범위와 한계 내에서 해석되어야 합니다.

1. **표준화된 핵심 세목 중심 비교**: 차분 테스트는 근로소득 연말정산(신용카드 공제 제외), 금융소득 비교과세, 1세대 1주택·일반 양도소득세, 법인세 최저한세의 4개 핵심 산식에 한정되며, 부가가치세·취득세·재산세·종합부동산세·상속세 및 각종 조특법상 개별 감면 특례는 포함하지 않습니다.
2. **자연어 조문 → Lean 4 명세 번역의 한계**: Lean 4 평가기(`formalizelaw-kr-eval`)는 형식화된 수학적 규칙을 오차 없이 실행하지만, 해당 규칙이 대한민국 세법 조문·시행령·예규의 모든 예외(일시적 2주택·상속주택·조합원입주권·비사업용 토지 등)를 포괄하는지 여부는 별도의 법률 전문가 검토가 필요합니다.
3. **고시·예규·유권해석 및 단수처리 관행**: 10원 미만 절사(`국세기본법 제86조`) 적용 단계(산출세액 vs 결정세액 vs 납부세액) 및 안분계산 시 중간 단수처리 방식 등 실무·예규상 차이가 있는 영역은 감사 결과에서 `단수·절사 차이(Rounding)` 또는 `적용 범위 차이(Scope)`로 분리 표기하였습니다.
4. **감사 시점 스냅샷 기준**: 본 감사는 `UpstageAI`(`e8b8c08`)와 `pchuri`(`c5f50c6`)의 명시된 커밋 해시 시점(`2026-11-30` 기준) 코드를 대상으로 하며, 이후 외부 저장소의 업데이트 내용은 반영되어 있지 않습니다.
