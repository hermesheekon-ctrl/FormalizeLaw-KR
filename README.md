# FormalizeLaw-KR

대한민국 법령의 조문·산식·규범 위계·결함 여부를 **Lean 4**로 형식 검증(Formal Verification)하고, 법령 XML 정적 린트 및 Python ↔ Lean 4 차분 테스트(Differential Testing)를 수행하는 오픈소스 프로젝트입니다.

초기 도메인은 조문 구조가 엄격하고 수리적 산식이 집약된 **한국 조세법령(`FormalizeLawKR.Tax`: 소득세법·조세특례제한법·농어촌특별세법)**으로 시작하며, 공통 규범 위계(`NormTier`)·조문 인용(`Citation`)·법령 린터 커널(`FormalizeLawKR.Linter`)을 기반으로 향후 민법·상법·행정법 등 대한민국 전체 법령 체계로 확장 가능하도록 설계되었습니다.

---

## 아키텍처

```
Law XML (국가법령정보센터 open.law.go.kr 조문·항·호·목·부칙)
   │
   ▼
Python Static Linter & CertGen (`python/formalizelaw_kr/linter/`)
   ├─ 조문 구조 파싱 + 5종 정적 결함 탐지 (불능참조·괄호불균형·중복번호·만료일몰·준용결함)
   └─ Lean 4 검증 인증서(`SampleCert.lean` 등) 자동 생성
   │
   ▼
Lean 4 Formalization & Kernel Proofs (`lean/FormalizeLawKR/`)
   ├─ Mathlib 없는 순수 Lean 4.36 표준 라이브러리 기반 (초고속 빌드, `sorry`/`admit`/`axiom` 0건)
   └─ `formalizelaw-kr-eval --batch` 배치 실행기 (`lean/Main.lean`)
   │
   ▼
Python ↔ Lean 4 Differential Testing (`python/formalizelaw_kr/diff_test/`)
   └─ 경계값·절벽(cliff) 사례 + 결정론적 무작위 가구 1,000건 이상 교차 검증
```

---

## 디렉토리 구조

```text
.
├── README.md
├── data/
│   └── fixtures/
│       ├── clean_tax_statute.xml           # 결함 0건 정상 세법 XML 픽스처
│       └── sample_tax_statute.xml          # 5종 결함 포함 세법 XML 픽스처
├── lean/
│   ├── lean-toolchain                      # leanprover/lean4:v4.36.0
│   ├── lakefile.toml
│   ├── Main.lean                           # CLI 및 `--batch` 차분 테스트 실행기
│   ├── FormalizeLawKR.lean
│   └── FormalizeLawKR/
│       ├── Types.lean                      # KRW, SignedKRW, NormTier, Citation, truncate10
│       ├── Linter/
│       │   ├── Kernel.lean                 # Lean 4 법령 린트 커널 & 건전성 정리
│       │   └── SampleCert.lean             # 샘플 XML 5종 결함 기계검증 인증서
│       └── Tax/
│           ├── IncomeTax/
│           │   ├── Rates.lean              # 소득세법 제55조 기본세율(누진식 = 속산표 동치)
│           │   ├── EarnedIncome.lean       # 제47조 근로소득공제, 제59조·제59조의2 세액공제
│           │   ├── Settlement.lean         # 근로소득 연말정산 통합 파이프라인 & 실증 사례
│           │   ├── Art62.lean              # 제62조 금융소득 종합과세 비교과세 & 역전방지
│           │   └── Invariants.lean         # 부양가족 연쇄실격, 중복배제 매트릭스, 혼인 페널티
│           ├── CapitalGains/
│           │   └── HighValueHome.lean      # 제89조·제95조·제103조 1세대1주택 12억·장특공제
│           └── STCL/
│               ├── Art126_2.lean           # 조특법 제126조의2 신용카드 등 사용금액 소득공제
│               └── MinimumTax.lean         # 제127조 중복배제, 제132조 최저한세, 제144조 FIFO, 농특세
└── python/
    ├── pyproject.toml
    ├── formalizelaw_kr/
    │   ├── __init__.py
    │   ├── linter/                         # Phase 0/2: XML 파서, 정적 린터, Lean 인증서 생성기, CLI
    │   │   ├── xml_parser.py
    │   │   ├── checks.py
    │   │   ├── certgen.py
    │   │   └── cli.py
    │   └── diff_test/                      # Phase 3: 독립 Python 참조 구현 및 차분 테스트 하니스
    │       ├── __init__.py
    │       ├── reference.py
    │       └── harness.py
    └── tests/
        ├── test_smoke.py
        ├── test_linter.py
        └── test_diff_harness.py
```

---

## 구현 모듈 및 주요 Lean 4 증명 정리 (Phase 0–3)

### Phase 0 — 기반 타입 및 법령 정적 린터·커널 (`Types.lean`, `Linter/`)
- **공통 법령 타입 (`Types.lean`)**: `KRW`, `SignedKRW`, 법령 위계 `NormTier`(`law > presidentialDecree > ministerialRule > notice > ntsPractice`), 인용 메타데이터 `Citation`, 국세기본법 제86조 10원 미만 절사 `truncate10`.
  - 주요 정리: `truncate10_le`, `truncate10_mod_ten`
- **법령 XML 파서·정적 린터 (`linter/`, `Linter/Kernel.lean`)**: 국가법령정보 XML에서 조·항·호·목·부칙을 파싱하고 5종 결함(`DEAD_REFERENCE`, `UNCLOSED_PAREN`, `DUPLICATE_DESIGNATION`, `EXPIRED_SUNSET_REF`, `BROKEN_JUNYONG`)을 탐지하며, Lean 4 커널로 재검증되는 인증서(`.lean`)를 생성합니다.
  - 주요 정리: `isDeadRef_eq_true_iff`, `isDeadRef_of_not_active_or_repealed`, `hasDuplicateKey_cons_cons_same`, `isExpiredSunsetRef_of_mem`, `SampleCert.lean`의 `cert_0`~`cert_4`

### Phase 1 — 소득세 기본세율·근로소득 연말정산·신용카드 공제 (`Rates.lean`, `EarnedIncome.lean`, `Art126_2.lean`, `Settlement.lean`)
- **소득세법 제55조 기본세율 (`Rates.lean`)**: 8단계 누진단계 계산식(`basicTaxProgressive`)과 실무 속산표 계산식(`basicTaxQuickTable`)을 각각 정의하고, 모든 과세표준에 대한 완전 동치성과 단조성을 증명했습니다.
  - 주요 정리: `basicTax_eq_quickTable`, `basicTax_monotone`, `basicTax_zero`
- **근로소득공제·세액공제 (`EarnedIncome.lean`)**: 제47조 근로소득공제(한도 2,000만원), 제59조 근로소득세액공제(총급여 구간별 한도 체감), 제59조의2 자녀세액공제(2025년 개정 25만/55만/+40만).
  - 주요 정리: `earnedIncomeDeduction_le_cap`, `earnedIncomeDeduction_le_gross`, `earnedIncomeDeduction_monotone`, `earnedIncomeTaxCredit_le_cap`, `earnedIncomeTaxCredit_le_tax`, `childTaxCredit_monotone`
- **신용카드 등 소득공제 (`Art126_2.lean`)**: 최저사용금액(총급여 25%)의 낮은 공제율 순차 소진, 총급여 7,000만원 초과 시 도서·공연·체육시설 제외, 기본공제한도(300만/250만) 및 추가공제한도(300만/200만) 반영.
  - 주요 정리: `cardDeduction_zero_below_threshold`, `cardDeduction_le_total_cap`
- **연말정산 통합 파이프라인 (`Settlement.lean`)**: `computeYearEndSettlement` 및 4건의 원천징수영수증 실증 사례(`worked_example_low_income`, `worked_example_middle_income`, `worked_example_high_income`, `worked_example_card_overflow`).
  - 주요 정리: `determinedTax_le_calculatedTax`, `determinedTax_mod_ten`

### Phase 2 — 금융소득 비교과세·불변식·양도소득세·조특법 최저한세 파이프라인
- **금융소득 종합과세 비교과세 (`Art62.lean`)**: 소득세법 제62조 기준금액(2,000만원) 및 제1호(일반)·제2호(비교) 산출세액 중 큰 금액 적용 규정을 형식화하고, 단순 일반계산의 역전 반례와 제62조의 역전방지·단조성을 증명했습니다.
  - 주요 정리: `art62_no_reversal`, `naive_general_can_reverse`, `art62_monotone_financial`, `worked_example_21M_reversal_guarded`
- **연말정산 실무 불변식 (`Invariants.lean`)**:
  - 부양가족 소득요건 연쇄 실격 및 의료비 예외(`dependent_cascade_disqualification`, `dependent_medical_exempt_from_income_limit`)
  - 공제 중복배제 대칭 매트릭스(`doubleDip_symmetric`, `doubleDip_medical_creditCard`, `doubleDip_rent_jeonse_forbidden`) 및 실손보험금 차감(`netMedicalExpense_le_gross`)
  - 조특법 제95조의3 혼인세액공제 비불이익(`marriage_credit_non_penalty`) vs 가구합산 소득상한 혼인 페널티 반례(`household_cap_marriage_penalty_witness`)
- **부동산 양도소득세·고가주택 (`HighValueHome.lean`)**: 1세대 1주택 12억원 비과세·초과분 안분, 장기보유특별공제 표 1(최대 30%)·표 2(최대 80%, 3년 미만 보유 시 0%), 조정대상지역 다주택 장특공제 0%, 거주 2년 절벽을 증명했습니다.
  - 주요 정리: `oneHouse_exempt_below_12Eok`, `ltcdTable1_le_30`, `ltcdTable2_le_80`, `ltcdTable2_zero_below_3yr`, `regulated_multihome_zero_ltcd`, `ltcd_residence_cliff_witness`
- **조특법 중복배제·최저한세·FIFO 이월공제·농특세 (`MinimumTax.lean`)**: 제127조 중복배제(`prior_carryforward_coexists_with_exemption`), 제132조 최저한세 하한·보존 법칙, 제144조 이월공제 선입선출(FIFO) 보존·상한 법칙, 농어촌특별세 20% 상한을 증명했습니다.
  - 주요 정리: `amt_preserves_floor`, `amt_credit_conservation`, `fifo_conservation`, `fifo_used_le_cap`, `ruralDevelopmentTax_le_20pct`, `stcl_pipeline_worked_example`

### Phase 3 — 배치 실행기 & Python ↔ Lean 4 차분 테스트 (`Main.lean`, `diff_test/`)
- **Lean 4 배치 실행기 (`lean/Main.lean`)**: `--batch` 모드에서 `SETTLEMENT`, `ART62`, `CAPGAINS`, `AMT` 명령을 표준입력으로 받아 Lean 4 형식 모델을 직접 실행합니다.
- **차분 테스트 하니스 (`python/formalizelaw_kr/diff_test/`)**: `reference.py`의 독립 Python 참조 산식과 컴파일된 Lean 4 바이너리(`formalizelaw-kr-eval --batch`) 결과를 경계값·절벽 사례 + 무작위 가구 1,000건(모듈당 250건)에 대해 자동 교차 검증합니다.

---

## 실증 감사 보고서 (Empirical Audits)

- **대한민국 현행 세법 전수 린팅 감사 ([`docs/real_statute_audit.md`](docs/real_statute_audit.md))**:
  - 35개 현행 세법·3,347개 조문을 전수 린팅하여 5개 세법의 실질 불능참조(`DEAD_REFERENCE`) 6건 및 일몰 만료 인용(`EXPIRED_SUNSET_REF`)을 탐지하고, Lean 4 커널 인증서(`RealStatuteAuditCert.lean`)로 기계 검증했습니다.
- **외부 오픈소스 한국 세금 계산기 차분 감사 ([`docs/external_calculator_audit.md`](docs/external_calculator_audit.md))**:
  - `UpstageAI/korean-tax-calc-mcp` (5개 스위트×150건) 및 `pchuri/korean-capital-gains-tax-mcp` (2개 스위트×150건)를 Lean 4 평가기와 총 1,050건 교차 검증했습니다 (`python3 -m formalizelaw_kr.diff_test.external_audit`).
  - `pchuri`: 장특공제 표 1(10~40%)·표 2(거주기간 무시, 상한 52%) 오기, 다주택 중과 시 누진공제 누락 정액 과세 등 실질 결함(2025년 기준 86건, 2026년 기준 87건) 및 구법 단기세율(50%/40%, 5건) 탐지.
  - `UpstageAI`: `SETTLEMENT` 10원 절사 정규화 후 150/150 완전 일치, `ART62` 144/150 일치(음수 `other_base` 6건 미지원), `min_tax_adjust`의 최저한세 `won()` 반올림 vs `min_tax()` 버림 내부 불일치 1원 오차(22/150건) 탐지.
  - 양방향 검증으로 자체 `HighValueHome.lean`의 `ltcdTable2RatePct` 3년 미만 보유 가드 누락도 함께 발견·수정 및 증명(`ltcdTable2_zero_below_3yr`)했습니다.

---

## 발견된 법령 문제점 상세 보고서 (Statutory Findings)

각 개별 결함·모순·절벽(cliff)에 대한 원문 인용(`.cache/south-korea-law` 커밋 `a4b84a6f3a94939b27bc20080a3deeabceb3c9f7`) 및 Lean 4 검증 정리 링크입니다.

### A. 현행 세법 정적 결함 (`DEAD_REFERENCE` · `EXPIRED_SUNSET_REF`)
| 번호 | 대상 법령·조문 | 결함 요약 | Lean 4 증명 | 상세 보고서 |
| :---: | --- | --- | --- | --- |
| 01 | 소득세법 제14조제3항제8호다목 | 부재 조항 `제21조제1항제27호` 불능참조 (가상자산 유예 충돌) | `IncomeTaxAct.cert_0` | [`01-income-tax-art14-dead-ref-art21-27.md`](docs/findings/01-income-tax-art14-dead-ref-art21-27.md) |
| 02 | 조세특례제한법 제72조제2항 | 삭제된 조문 `제63조의3` 인용 | `STCL.cert_0` | [`02-stcl-art72-repealed-art63-3.md`](docs/findings/02-stcl-art72-repealed-art63-3.md) |
| 03 | 지방세특례제한법 제171조제1항·제2항 | 삭제된 호 `제103조제2항제3호` 중복 인용 (2건) | `LocalSTCL.cert_0`, `cert_1` | [`03-local-stcl-art171-repealed-art103-2-3.md`](docs/findings/03-local-stcl-art171-repealed-art103-2-3.md) |
| 04 | 자유무역협정(FTA)관세법 제9조제2항제1호 | `"같은 제38조의3제1항"` 단어 `"법"` 누락 오타 | `FTACustomsAct.cert_0` | [`04-fta-customs-art9-missing-word.md`](docs/findings/04-fta-customs-art9-missing-word.md) |
| 05 | 지방세기본법 제96조제8항 | `103조의19, 103조의34, 103조의41` 앞 `"제"` 접두사 3곳 누락 | `LocalTaxBasicAct.cert_0` | [`05-local-tax-basic-art96-missing-prefix.md`](docs/findings/05-local-tax-basic-art96-missing-prefix.md) |
| 06 | 조특법 제7조의4·제132조·제91조의24 / 지특법 제168조 | 일몰기한 경과 조항 참조 (`EXPIRED_SUNSET_REF` 350건 중 대표 7건) | `STCL.cert_1`~`5`, `LocalSTCL.cert_2`~`3` | [`06-expired-sunset-references.md`](docs/findings/06-expired-sunset-references.md) |

### B. 조세 산식 모순·경계 절벽 (`Tax Reversal & Cliffs`)
| 번호 | 대상 법령·조문 | 분석 요약 | Lean 4 증명 | 상세 보고서 |
| :---: | --- | --- | --- | --- |
| 07 | 소득세법 제62조 | 금융소득 2,000만 원 초과 시 세금 역전 모순 및 비교과세 패치 (2,100만 원 반례) | `naive_general_can_reverse`, `art62_no_reversal` | [`07-income-tax-art62-reversal.md`](docs/findings/07-income-tax-art62-reversal.md) |
| 08 | 소득세법 제89조·제95조 | 1세대 1주택 고가주택 2년 거주 장특공제 28%p 절벽 및 보유 3년 미만 0% 요건 | `ltcd_residence_cliff_witness`, `ltcdTable2_zero_below_3yr` | [`08-capital-gains-art95-ltcd-cliff.md`](docs/findings/08-capital-gains-art95-ltcd-cliff.md) |
| 09 | 소득세법 제50조·제59조의4 | 부양가족 소득 100만/500만 원 연쇄 실격 절벽(의료비 예외) 및 가구합산 혼인 페널티 | `dependent_cascade_disqualification`, `household_cap_marriage_penalty_witness` | [`09-settlement-dependent-and-marriage-cliffs.md`](docs/findings/09-settlement-dependent-and-marriage-cliffs.md) |

---

## 빠른 시작 (Quickstart)

### 1. Lean 4 빌드 및 실행기 확인
```bash
export PATH="$HOME/.elan/bin:$PATH"
cd lean
lake build
lake exe formalizelaw-kr-eval
# 출력: formalizelaw-kr-eval ready
```

### 2. 법령 XML 정적 린터 CLI (Phase 0/2)
```bash
PYTHONPATH=python python3 -m formalizelaw_kr.linter.cli \
  --xml data/fixtures/sample_tax_statute.xml \
  --ref-date 2026-11-30 \
  --json
```

### 3. Python ↔ Lean 4 차분 테스트 CLI (Phase 3)
```bash
PYTHONPATH=python python3 -m formalizelaw_kr.diff_test.harness --cases 1000
# 출력: Differential test complete: total=1000, matched=1000, mismatches=0
```

### 4. 전체 테스트 스위트 실행 (`pytest`)
```bash
PYTHONPATH=python python3 -m pytest python/tests -v
```
