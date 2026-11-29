# 07. 소득세법 제62조 — 금융소득 종합과세 2,000만 원 초과 시 세금 역전 모순 및 비교과세 패치

## 요약 (Executive Summary)

| 항목 | 내용 |
| --- | --- |
| **주제 유형** | 조세 산식 불변식 및 경계값 역전 방지 (`Tax Cliff / Reversal Guard`) |
| **대상 법령** | 소득세법 (시행일: 2026-07-01, 법률 제21221호) |
| **핵심 조문** | `제62조(이자소득 등에 대한 종합과세 시 세액 계산의 특례)`, `제14조제3항제6호`, `제129조제1항` |
| **코퍼스 출처** | `.cache/south-korea-law` (`HEAD`: `a4b84a6f3a94939b27bc20080a3deeabceb3c9f7`) |
| **참조 파일** | `법률/1949/소득세법/art-0062.md`, `법률/1949/소득세법/art-0014.md`, `법률/1949/소득세법/art-0129.md` |
| **Lean 4 형식 검증** | [`Art62.lean`](../../lean/FormalizeLawKR/Tax/IncomeTax/Art62.lean) (`naive_general_can_reverse`, `art62_no_reversal`, `art62_monotone_financial`, `worked_example_21M_reversal_guarded`) |
| **외부 감사 연계** | [`docs/external_calculator_audit.md`](../external_calculator_audit.md) (`UpstageAI` `ART62` 음수 `other_base` 미지원 6건) |

`소득세법`은 금융소득(이자·배당소득)이 연 2,000만 원(`이자소득등의 종합과세기준금액`)을 초과하면 종합과세로 전환하되, **단순 일반 산출세액(`제62조제1호`)만 적용할 경우 2,000만 원 초과자가 오히려 14% 원천징수 분리과세보다 세금을 덜 내는 조세 역전 모순**이 발생한다. `소득세법 제62조`는 제1호와 제2호(비교 산출세액) 중 **큰 금액(`max`)**을 선택하는 비교과세 패치로 이 역전을 구조적으로 차단한다.

---

## 법령 원문 (Verbatim Statutory Text)

> **출처**: `.cache/south-korea-law` (commit `a4b84a6f3a94939b27bc20080a3deeabceb3c9f7`)

### 1) `소득세법` 제62조 (`법률/1949/소득세법/art-0062.md`)

```text
제62조(이자소득 등에 대한 종합과세 시 세액 계산의 특례) 거주자의 종합소득과세표준에 포함된 이자소득과 배당소득(이하 이 조에서 “이자소득등”이라 한다)이 이자소득등의 종합과세기준금액(이하 이 조에서 “종합과세기준금액”이라 한다)을 초과하는 경우에는 그 거주자의 종합소득 산출세액은 다음 각 호의 금액 중 큰 금액으로 하고, 종합과세기준금액을 초과하지 아니하는 경우에는 제2호의 금액으로 한다. 이 경우 제17조제1항제8호에 따른 배당소득이 있을 때에는 그 배당소득금액은 이자소득등으로 보지 아니한다.
1. 다음 각 목의 세액을 더한 금액
가. 이자소득등의 금액 중 종합과세기준금액을 초과하는 금액과 이자소득등을 제외한 다른 종합소득금액을 더한 금액에 대한 산출세액
나. 종합과세기준금액에 제129조제1항제1호라목의 세율을 적용하여 계산한 세액
2. 다음 각 목의 세액을 더한 금액
가. 이자소득등에 대하여 제129조제1항제1호 및 제2호의 세율을 적용하여 계산한 세액. 다만, 다음의 어느 하나에 해당하는 소득에 대해서는 그 구분에 따른 세율을 적용한다.
1) 삭제
2) 제127조에 따라 원천징수되지 아니하는 이자소득등 중 제16조제1항제11호의 소득: 제129조제1항제1호나목의 세율
3) 제127조에 따라 원천징수되지 아니하는 이자소득등 중 제16조제1항제11호의 소득을 제외한 이자소득등: 제129조제1항제1호라목의 세율
나. 이자소득등을 제외한 다른 종합소득금액에 대한 산출세액. 다만, 그 세액이 제17조제1항제8호에 따른 배당소득에 대하여 제129조제1항제1호라목의 세율을 적용하여 계산한 세액과 이자소득등 및 제17조제1항제8호에 따른 배당소득을 제외한 다른 종합소득금액에 대한 산출세액을 합산한 금액(이하 이 목에서 “종합소득 비교세액”이라 한다)에 미달하는 경우 종합소득 비교세액으로 한다.
```

### 2) 관련 근거 — `제14조제3항제6호` 및 `제129조제1항` (`art-0014.md`, `art-0129.md`)

```text
제14조(과세표준의 계산)
③ 다음 각 호에 따른 소득의 금액은 종합소득과세표준을 계산할 때 합산하지 아니한다.
6. 제3호부터 제5호까지의 규정 외의 이자소득과 배당소득(제17조제1항제8호에 따른 배당소득은 제외한다)으로서 그 소득의 합계액이 2천만원(이하 “이자소득등의 종합과세기준금액”이라 한다) 이하이면서 제127조에 따라 원천징수된 소득
```

```text
제129조(원천징수세율)
① 원천징수의무자가 제127조제1항 각 호에 따른 소득을 지급하여 소득세를 원천징수할 때 적용하는 세율(이하 “원천징수세율”이라 한다)은 다음 각 호의 구분에 따른다.
1. 이자소득에 대해서는 다음에 규정하는 세율
라. 그 밖의 이자소득에 대해서는 100분의 14
2. 배당소득에 대해서는 다음에 규정하는 세율
나. 그 밖의 배당소득에 대해서는 100분의 14
```

---

## 구체적 반례: 2,100만 원 역전 모순 (Concrete 21M KRW Counterexample)

다른 종합소득이 없고(`otherComprehensiveIncome = 0`), 인적공제 등 종합소득공제가 `1,500,000원`(`deductions = 1,500,000`)인 납세자가 금융소득 **`21,000,000원`**(기준금액 2,000만 원 초과)을 수령한 경우를 보자.

| 계산 방식 | 산식 적용 | 과세표준 | 산출세액 |
| --- | --- | ---: | ---: |
| **제1호 일반 (`generalTax`)** | `2,000만 × 14% + basicTax((2,100만 - 2,000만) + 0 - 150만)` | `0원` *(초과분 100만이 공제 150만에 잠식)* | **`2,800,000원`** |
| **제2호 비교 (`comparativeTax`)** | `2,100만 × 14% + basicTax(0 - 150만)` | `0원` | **`2,940,000원`** |
| **제62조 최종 (`art62Tax`)** | `max(generalTax, comparativeTax)` | — | **`2,940,000원`** |

- **역전 모순의 본질**: 만약 제62조에 제2호 비교과세(`max`)가 없고 제1호만 적용되었다면, 금융소득 2,000만 원 수령자(`2,800,000원` 원천징수)보다 금융소득을 100만 원 더 번 2,100만 원 수령자도 여전히 **`2,800,000원`**만 내거나, 나아가 다른 소득이 적어 공제가 금융소득 초과분·기본세율 구간(6% < 14%)에 적용될수록 원천징수세율(14%)보다 세 부담이 낮아지는 **비단조성(non-monotonicity) 및 분리과세 역전**이 발생한다.
- **`UpstageAI` 외부 계산기 감사 결과**: [`docs/external_calculator_audit.md`](../external_calculator_audit.md)의 차분 감사에서 `UpstageAI/korean-tax-calc-mcp`의 `dividend_tax_credit`은 `other_base < 0`인 경우(`deductions > otherComprehensiveIncome`, 예: 위 2,100만 원 사례)를 지원하지 않고 오류를 반환(`6/150건`)하여, 정작 제62조 비교과세가 핵심적으로 작동하는 역전 방지 경계를 계산하지 못함이 확인되었다.

---

## Lean 4 형식 검증 (Formal Verification)

[`lean/FormalizeLawKR/Tax/IncomeTax/Art62.lean`](../../lean/FormalizeLawKR/Tax/IncomeTax/Art62.lean)에서 단순 일반계산의 역전 반례, 제62조의 역전 방지 불변식, 금융소득 단조성 및 2,100만 원 실증 증인을 기계적으로 증명하였다.

```lean
theorem art62_no_reversal (inp : FinancialIncomeInput) :
    art62Tax inp ≥ comparativeTax inp

theorem naive_general_can_reverse :
    ∃ inp : FinancialIncomeInput,
      inp.financialIncome > financialThreshold ∧ generalTax inp < comparativeTax inp

theorem art62_monotone_financial (a b : FinancialIncomeInput)
    (hSameOther : a.otherComprehensiveIncome = b.otherComprehensiveIncome)
    (hSameDed : a.deductions = b.deductions)
    (hFin : a.financialIncome ≤ b.financialIncome) :
    art62Tax a ≤ art62Tax b

theorem worked_example_21M_reversal_guarded :
    generalTax reversal21MInput = 2_800_000 ∧
    comparativeTax reversal21MInput = 2_940_000 ∧
    generalTax reversal21MInput < comparativeTax reversal21MInput ∧
    art62Tax reversal21MInput = 2_940_000 := by
  decide
```

---

## 설계·입법적 시사점 (Structural Takeaways)

- `소득세법 제62조`의 `max(제1호, 제2호)` 구조는 단순한 세액 가산 규칙이 아니라 **종합과세 전환 경계에서 분리과세 하한(`14%`) 및 한계세율 역전을 방어하는 수학적 패치(invariant guard)**이다.
- 따라서 세금 계산 소프트웨어는 `otherComprehensiveIncome - deductions < 0`이 되더라도 0원 하한(`Nat` 절단)으로 비교과세를 정상 수행해야 하며, 이를 입력 오류로 거절하면 법령의 핵심 안전장치가 무력화된다.
