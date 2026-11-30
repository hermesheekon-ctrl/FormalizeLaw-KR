# FormalizeLaw-KR

[![Lean 4.36.0](https://img.shields.io/badge/Lean-v4.36.0-blue.svg)](https://lean-lang.org/)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Zero sorry](https://img.shields.io/badge/Proofs-0%20sorry%20%7C%200%20axiom-brightgreen.svg)](#구현-모듈-및-주요-lean-4-증명-정리-phase-03)

대한민국 법령의 조문 구조·조세 산식·규범 위계·입법 결함을 **Lean 4**로 형식 검증(Formal Verification)하고, 법령 정적 린트(Static Linting) 및 Python ↔ Lean 4 차분 테스트(Differential Testing)를 수행하는 오픈소스 프로젝트입니다.

> **English Abstract:** *FormalizeLaw-KR* is an open-source formal verification and static auditing framework for Korean legislation built in pure **Lean 4.36** (zero `sorry`, zero `axiom`, no Mathlib dependency) paired with a Python static linter, direct `law.go.kr` statute fetcher, Lean certificate generator, and 2,000-case differential testing harness. Covering Korean tax law (**35 tax laws × 3 tiers = 89 statutes + 14 external ministry statutes = 103 statutes, 12,740 articles**) and financial/capital markets law (**14 financial statutes, 2,909 articles**), it proves statutory invariants across 10+ legal domains and mechanically certifies confirmed enacted legislative defects directly from official `www.law.go.kr` texts.

---

## 핵심 실증 결과 (Key Empirical Highlights)

### 1. 국가법령정보센터(`www.law.go.kr`) 현행 세법 35개·3,348개 조문 전수 감사 ([`docs/real_statute_audit.md`](docs/real_statute_audit.md))
법제처 국가법령정보센터(`https://www.law.go.kr`, 기준일 `2026-11-30`)로부터 국세·관세·지방세 **35개 법률(총 3,348개 조문: 현행 3,082 · 삭제 266)**의 공식 현행 본문을 직접 수집·파싱하여 전수 점검했습니다.

| 분류 | 건수 | 핵심 내용 | Lean 4 커널 증명 (`RealStatuteAuditCert.lean`) |
| --- | ---: | --- | --- |
| **확정 삭제 조항 불능참조** (`DEAD_REFERENCE`) | **3건** | 이미 `삭제`된 조문·호를 현행 조문이 계속 인용 (`조세특례제한법 제72조제2항 → 제63조의3`, `지방세특례제한법 제171조제1항·제2항 → 제103조제2항제3호` 2곳) | `STCL.cert_0`, `LocalSTCL.cert_0`, `LocalSTCL.cert_1` |
| **경미한 자구·표기 오기** (`DRAFTING_TYPO`) | **5건** | 실체 조문은 모두 현행 유효하며 실질 해석 모호성 없음 (`FTA 관세특례법 제9조` 1건, `지방세기본법 제96조` 3건, `지방세특례제한법 제168조` 1건) | *비결함 경고로 분리 (인증서 제외)* |
| **일몰기한 경과 참조** (`EXPIRED_SUNSET_REF`) | **354건 중 3건 인증** | 10년 이월공제(`조특법 제144조`)·사후관리(`제12조의3`·`제104조의25`)·기존 가입자 비과세 유지(`제91조의22` 청년도약계좌) 등 **합리적 존치**를 제외하고, 2013~2018년 만료 장기 정비 검토 대상 3건만 인증 | `STCL.cert_1` (`제7조의2`), `LocalSTCL.cert_2` (`제103조`), `LocalSTCL.cert_3` (`제109조`) |

*(참고: `소득세법 제48조제1항제2호` 수식 이미지 대체텍스트(`alt`)의 괄호 중복 1건은 웹 접근성 메타데이터 표기 사항으로 입법 오류가 아니므로 제외했습니다.)*

### 2. 전(全) 조세·관세 3단 위계(89개 법령) + 타 부처 14대 법률 = 103개 법령·12,740개 조문 입체 감사 ([`docs/cross_statute_audit.md`](docs/cross_statute_audit.md), [`docs/full_3tier_and_external_audit.md`](docs/full_3tier_and_external_audit.md))
대한민국 조세·관세 **35개 법률 전체와 현행 시행령(29개)·시행규칙(25개) 등 89개 조세·관세 법령(8,357개 조문)**에 더해, 조세 법령에서 1,533회 인용되는 **타 부처 비(非)조세 14대 핵심 법률(4,383개 조문)**까지 총 **103개 법령 · 12,740개 조문**의 상위법·타법·내부 상호참조 무결성을 전수 점검하고 **28개 Lean 4 커널 인증서**([`CrossStatuteCert.lean`](lean/FormalizeLawKR/Linter/CrossStatuteCert.lean) 15개 + [`FullTax3TierCert.lean`](lean/FormalizeLawKR/Linter/FullTax3TierCert.lean) 13개)로 기계 증명했습니다.

- **조문·호 이동 및 접두어 오기 (최우선)**: `종부세법 시행규칙 제4조의9 → 제4조의7제3항제3호`(조문이동 미반영), `관세법 시행규칙 제27조의2 → 제78조`(`"영"` 누락), `지특법 시행규칙 제8조의2 → 법 제80조의3제3항`, `조특법 시행령 제104조의7 → 이 법 제144조`, `소득세법 시행규칙 제45조 → 법 제35조제1항제2호`, `법인세법 시행규칙 제82조 → 제50조의3제10·11항`.
- **타 부처 법률·구(舊)법 불능참조 및 시행일 미동기화**: `소득세법 시행규칙 제79조 → 주택법 제80조의2`(2016 전부개정 폐지), `자산재평가법 제26조 → 상법 제452조`(2011 삭제), `조특법 시행령 제106조의4 → 조세범처벌법 제11조의2·제12조의3`(2010 전부개정 전 구 조문), `부가세법 시행령 제105조 → 관세법 제41조`(삭제), `조특법 시행령 제104조의2 → 법 제104조의5`(2027-01-01 유예 미동기화) 등.

### 3. 자본시장법 및 연관 금융법 14개 법령·2,909개 조문 감사 ([`docs/capital_markets_audit.md`](docs/capital_markets_audit.md))
`자본시장과 금융투자업에 관한 법률` 3단 계층(법률·시행령·시행규칙, 1,214개 조문)과 연관 금융법(`외부감사법` 3단, `금융회사지배구조법` 2단, `금융소비자보호법` 2단, `전자증권법` 2단, `상법` 2단 — 총 **14개 법령 · 2,909개 조문**)을 전수 감사해 **16개 조항 · 20건의 확정 결함**을 [`CapitalMarketsCert.lean`](lean/FormalizeLawKR/Linter/CapitalMarketsCert.lean)(19개 정리)으로 커널 증명했습니다.

- `자본시장법 제335조의5제5항 → 제335조의2제2항`(`제335조의3제2항` 오기), `제165조의12·제340조 → 상법 삭제조문 4건`, `시행령 제280조 → 법 제258조제1항제8호`(항 오기), `시행령 제3조의2 → 법 제4조제1항제2호`(2026.2.3. 삭제), `전자증권법 시행령 제40조 → 제5조제10항`(`제4조제10항` 오기), **`외감법 시행규칙 제2조` `④`항 번호 중복(`DUPLICATE_DESIGNATION`)** 등.

### 4. 외부 오픈소스 한국 세금 계산기 1,050건 차분 감사 ([`docs/external_calculator_audit.md`](docs/external_calculator_audit.md))
`UpstageAI/korean-tax-calc-mcp` (5개 스위트×150건 = 750건) 및 `pchuri/korean-capital-gains-tax-mcp` (2개 스위트×150건 = 300건)를 컴파일된 Lean 4 평가기(`formalizelaw-kr-eval --batch`)와 총 **1,050건** 교차 검증했습니다.

- **`pchuri/korean-capital-gains-tax-mcp`**: 장특공제 표 1(10~40%)·표 2(거주기간 무시, 상한 52%) 오기, 다주택 중과 시 누진공제 누락 정액 과세 등 실질 결함(2025년 기준 86건, 2026년 기준 87건) 및 구법 단기세율(50%/40%, 5건) 탐지.
- **`UpstageAI/korean-tax-calc-mcp`**: `SETTLEMENT` 10원 절사 정규화 후 **150/150 완전 일치**, `ART62` 144/150 일치(음수 `other_base` 6건 미지원), `min_tax_adjust`의 최저한세 `won()` 반올림 vs `min_tax()` 버림 내부 불일치 1원 오차(22/150건) 탐지.
- **양방향 검증을 통한 자체 버그 발견·수정**: 교차 검증 과정에서 우리 Lean 모델 `HighValueHome.lean`의 `ltcdTable2RatePct`에도 **보유기간 3년 미만 0% 가드 누락**이 있음을 함께 발견·수정하고 `ltcdTable2_zero_below_3yr` 정리로 영구 증명했습니다.

---

## 현행 세법 감사 및 조세 산식 분석 보고서 (Statutory Audit & Structural Findings)

모든 보고서는 공식 국가법령정보센터(`www.law.go.kr`, 2026-11-30 기준) 현행 원문 발췌와 대응하는 Lean 4 정리를 포함합니다.

### 종합 감사 보고서
- **현행 세법 35개 법률 법령정비 검토 총괄 보고서**: [`docs/real_statute_audit.md`](docs/real_statute_audit.md)
- **9대 세법 3단 계층(27개 법령·5,052개 조문) 입체 참조 무결성 검토 보고서**: [`docs/cross_statute_audit.md`](docs/cross_statute_audit.md)
- **전(全) 조세·관세 3단 위계(89개) + 타 부처 14대 법률 = 103개 법령·12,740개 조문 감사 보고서**: [`docs/full_3tier_and_external_audit.md`](docs/full_3tier_and_external_audit.md)
- **자본시장법 및 연관 금융법 14개 법령·2,909개 조문 감사 보고서**: [`docs/capital_markets_audit.md`](docs/capital_markets_audit.md)
- **성문법과 법문 밖 실무 규범(예규·통칙·심판례·판례) 괴리 분석 보고서**: [`docs/normative_gap_and_precedents.md`](docs/normative_gap_and_precedents.md)
- **외부 한국 세금 계산기 1,050건 차분 감사 보고서**: [`docs/external_calculator_audit.md`](docs/external_calculator_audit.md)

### 법령정비·자구·일몰 검토 보고서 (01–05)
| 번호 | 대상 법령·조문 | 검토 요약 | Lean 4 증명 (`RealStatuteAuditCert.lean`) | 상세 보고서 |
| :---: | --- | --- | --- | --- |
| 01 | 조세특례제한법 제72조제2항 | **확정 삭제 조문 불능참조**: 삭제된 `제63조의3` 인용 | `STCL.cert_0` | [`01-stcl-art72-repealed-art63-3.md`](docs/findings/01-stcl-art72-repealed-art63-3.md) |
| 02 | 지방세특례제한법 제171조제1항·제2항 | **확정 삭제 호 불능참조**: 삭제된 `제103조제2항제3호` 중복 인용 (2건) | `LocalSTCL.cert_0`, `LocalSTCL.cert_1` | [`02-local-stcl-art171-repealed-art103-2-3.md`](docs/findings/02-local-stcl-art171-repealed-art103-2-3.md) |
| 03 | 자유무역협정(FTA)관세법 제9조제2항제1호 | **경미한 자구 오기**: `"같은 [법] 제38조의3제1항"` 중 `"법"` 누락 (`관세법 제38조의3제1항` 현행 유효) | *제외 (경미한 자구 오기)* | [`03-fta-customs-art9-missing-word.md`](docs/findings/03-fta-customs-art9-missing-word.md) |
| 04 | 지방세기본법 제96조제8항 · 지특법 제168조제4항 | **경미한 표기 오기**: `103조의19, 103조의34, 103조의41`(3곳) 및 `114조`(1곳) 앞 `"제"` 누락 | *제외 (경미한 자구 오기)* | [`04-local-tax-basic-art96-missing-prefix.md`](docs/findings/04-local-tax-basic-art96-missing-prefix.md) |
| 05 | 조특법 제7조의4·제132조·제91조의24 / 지특법 제168조 | **일몰기한 경과 참조 구분**: 합리적 존치(10년 이월공제·청년도약계좌) vs 장기 정비 검토 대상 3건 선별 인증 | `STCL.cert_1`, `LocalSTCL.cert_2`, `LocalSTCL.cert_3` | [`05-expired-sunset-references.md`](docs/findings/05-expired-sunset-references.md) |

### 조세·자본시장 산식 역전·경계 절벽 분석 보고서 (06–16)
| 번호 | 대상 법령·조문 | 분석 요약 | Lean 4 증명 | 상세 보고서 |
| :---: | --- | --- | --- | --- |
| 06 | 소득세법 제62조 | 금융소득 2,000만 원 초과 시 단순 일반과세의 세금 역전 반례(2,100만 원) 및 제62조 비교과세 역전방지 증명 | `naive_general_can_reverse`, `art62_no_reversal` | [`06-income-tax-art62-reversal.md`](docs/findings/06-income-tax-art62-reversal.md) |
| 07 | 소득세법 제89조·제95조 | 1세대 1주택 고가주택 2년 거주 장특공제 28%p 절벽 및 보유 3년 미만 0% 요건 | `ltcd_residence_cliff_witness`, `ltcdTable2_zero_below_3yr` | [`07-capital-gains-art95-ltcd-cliff.md`](docs/findings/07-capital-gains-art95-ltcd-cliff.md) |
| 08 | 소득세법 제50조·제59조의4 | 부양가족 소득 100만/500만 원 연쇄 실격 절벽(의료비 예외) 및 가구합산 혼인 페널티 | `dependent_cascade_disqualification`, `household_cap_marriage_penalty_witness` | [`08-settlement-dependent-and-marriage-cliffs.md`](docs/findings/08-settlement-dependent-and-marriage-cliffs.md) |
| 09 | 소득세법 시행령 제154조제3항·제155조 | 겸용주택 12억 원 경계 상가분 과세전환 절벽 및 일시적·혼인합가(10년) 2주택 특례 | `mixedUse_deemed_all_residential_below_12Eok`, `mixedUse_12eok_cliff_witness` | [`09-mixed-use-home-12eok-cliff.md`](docs/findings/09-mixed-use-home-12eok-cliff.md) |
| 10 | 상속세 및 증여세법 제13조·제21조·제26조·제28조 | 5단계 누진·속산표 동치, 일괄공제(5억) 최적 경계, 10년 사전증여 합산·공제한도 | `ihTax_eq_quickTable`, `lump_sum_optimal_when_other_le_300M`, `prior_gift_bracket_push_witness` | [`10-inheritance-gift-aggregation.md`](docs/findings/10-inheritance-gift-aggregation.md) |
| 11 | 부가가치세법 제40조·제69조·시행령 제81조 | 공통매입세액 면세비율 5%(500만 원) 1원 절벽 및 간이과세 4,800만 원 납부면제 1원 절벽 | `exempt_ratio_5pct_cliff_witness`, `simplified_48M_cliff_witness` | [`11-vat-simplified-and-mixed-supply-cliffs.md`](docs/findings/11-vat-simplified-and-mixed-supply-cliffs.md) |
| 12 | 법인세법 제13조·제25조·제55조 | 2026 현행 4단계 누진(10~25%)·속산표 동치, 중소(100%) vs 일반(80%) 이월결손금 격차, 기업업무추진비 한도 | `citTax_eq_quickTable`, `sme_vs_non_sme_loss_cliff_witness`, `businessPromoLimit_monotone_revenue` | [`12-cit-loss-carryforward-and-rates.md`](docs/findings/12-cit-loss-carryforward-and-rates.md) |
| 13 | 종합부동산세법 제8조·제9조·제10조 | 12억/9억 기본공제, 7단계 누진세율, 고령자·장기보유 80% 합산 한도, 150% 세부담 상한 | `cret_combinedCredit_le_80pct`, `cret_burdenCap_preserves_150pct` | [`13-comprehensive-real-estate-tax.md`](docs/findings/13-comprehensive-real-estate-tax.md) |
| 14 | 국세기본법 제47조의2~제48조 · 국조법 제22조 | 무신고·과소신고 가산세 및 수정/기한후신고 감면 단조감소, 과소자본 2:1/6:1 손금불산입 | `amended_reduction_antitone`, `thinCap_le_totalInterest`, `thinCap_2x_vs_6x_witness` | [`14-basic-tax-penalties-and-thincap.md`](docs/findings/14-basic-tax-penalties-and-thincap.md) |
| 15 | 자본시장법 제133조·제147조·제172조·제429조의2 | 5% 대량보유 보고, 6개월·10인·5% 의무공개매수, 6개월 단기매매차익 반환, 과징금 2배/40억 상한 | `initial5Pct_cliff_witness`, `tenderOffer_counterparty_cliff_witness`, `shortSwing_zero_beyond_6months` | [`15-capital-markets-disclosure-and-tender-offer.md`](docs/findings/15-capital-markets-disclosure-and-tender-offer.md) |
| 16 | 자본시장법 시행령 제11조·제120조 · 상법 제542조의8·11 | 공모 50인 문턱, 2026 소액공모 30억 원 미만 한도, 대규모 상장법인(자산 2조) 지배구조 3대 의무 | `publicOffering_50_cliff_witness`, `smallOffering_cliff_witness`, `auditCommittee_2T_cliff_witness` | [`16-capital-markets-subordinate-and-issuance.md`](docs/findings/16-capital-markets-subordinate-and-issuance.md) |

---

## 아키텍처 (Architecture)

```text
Official `law.go.kr` HTML / Open Law XML / Corpus Markdown
   │
   ▼
Python Static Linter & CertGen (`python/formalizelaw_kr/linter/`)
   ├─ `law.go.kr` 공식 본문 직접 수집·HTML 파싱 (`law_go_kr.py`)
   ├─ 조문 구조 파싱 + 6종 정적 검사 (DEAD_REFERENCE · UNCLOSED_PAREN ·
   │   DUPLICATE_DESIGNATION · EXPIRED_SUNSET_REF · BROKEN_JUNYONG · DRAFTING_TYPO)
   └─ Lean 4 커널 검증 인증서(`SampleCert.lean`, `RealStatuteAuditCert.lean`) 생성
   │
   ▼
Lean 4 Formalization & Kernel Proofs (`lean/FormalizeLawKR/`)
   ├─ Mathlib 없는 순수 Lean 4.36 표준 라이브러리 기반 (`sorry`/`admit`/`axiom` 0건)
   └─ `formalizelaw-kr-eval --batch` 배치 실행기 (`lean/Main.lean`)
   │
   ▼
Python ↔ Lean 4 Differential Testing (`python/formalizelaw_kr/diff_test/`)
   ├─ 자체 참조 모델 교차 검증 (`harness.py`, 경계값 + 무작위 가구 1,000건)
   └─ 외부 오픈소스 세금 계산기 감사 (`external_audit.py`, 1,050건)
```

---

## 디렉토리 구조

```text
.
├── LICENSE                                 # MIT License + 저작권법 제7조 법령 원문 안내
├── README.md
├── data/
│   └── fixtures/
│       ├── clean_tax_statute.xml           # 결함 0건 정상 세법 XML 픽스처
│       └── sample_tax_statute.xml          # 5종 결함 포함 세법 XML 픽스처
├── docs/
│   ├── real_statute_audit.md               # 공식 law.go.kr 35개 세법·3,348개 조문 법령정비 총괄 보고서
│   ├── cross_statute_audit.md              # 9대 세법 3단 계층 27개 법령·5,052개 조문 입체 참조 무결성 보고서
│   ├── external_calculator_audit.md        # 외부 계산기 2종 1,050건 차분 감사 보고서
│   └── findings/                           # 01–10 법령정비·조세산식 검토 보고서
├── lean/
│   ├── lean-toolchain                      # leanprover/lean4:v4.36.0
│   ├── lakefile.toml
│   ├── Main.lean                           # CLI 및 `--batch` 차분 테스트 실행기
│   ├── FormalizeLawKR.lean
│   └── FormalizeLawKR/
│       ├── Types.lean                      # KRW, SignedKRW, NormTier, Citation, truncate10
│       ├── Linter/
│       │   ├── Kernel.lean                 # Lean 4 법령 린트 커널 & 건전성 정리
│       │   ├── SampleCert.lean             # 샘플 XML 5종 결함 기계검증 인증서
│       │   ├── RealStatuteAuditCert.lean   # 현행 세법 감사 트리아지 6개 정리 인증서
│       │   └── CrossStatuteCert.lean       # 9대 세법 3단 계층 10대 결함군 15개 정리 인증서
│       └── Tax/
│           ├── IncomeTax/
│           │   ├── Rates.lean              # 소득세법 제55조 기본세율(누진식 = 속산표 동치)
│           │   ├── EarnedIncome.lean       # 제47조 근로소득공제, 제59조·제59조의2 세액공제
│           │   ├── Settlement.lean         # 근로소득 연말정산 통합 파이프라인 & 실증 사례
│           │   ├── Art62.lean              # 제62조 금융소득 종합과세 비교과세 & 역전방지
│           │   └── Invariants.lean         # 부양가족 연쇄실격, 중복배제 매트릭스, 혼인 페널티
│           ├── CapitalGains/
│           │   ├── HighValueHome.lean      # 제89조·제95조·제103조 1세대1주택 12억·장특공제
│           │   └── MultiHomeAndMixedUse.lean # 시행령 제154조③·제155조①⑤ 겸용주택·2주택 특례
│           ├── Inheritance/
│           │   └── GiftAggregation.lean    # 상증세법 제13조·제21조·제26조·제28조 합산과세·공제한도
│           └── STCL/
│               ├── Art126_2.lean           # 조특법 제126조의2 신용카드 등 사용금액 소득공제
│               └── MinimumTax.lean         # 제127조 중복배제, 제132조 최저한세, 제144조 FIFO, 농특세
└── python/
    ├── pyproject.toml
    ├── formalizelaw_kr/
    │   ├── __init__.py
    │   ├── linter/                         # 공식 law.go.kr 수집기, XML/코퍼스/3단 계층 파서, 정적 린터, 인증서 생성기
    │   │   ├── xml_parser.py
    │   │   ├── law_go_kr.py
    │   │   ├── checks.py
    │   │   ├── certgen.py
    │   │   ├── corpus_audit.py
    │   │   ├── cross_statute.py
    │   │   └── cli.py
    │   └── diff_test/                      # 독립 Python 참조 구현, 차분 테스트, 외부 감사
    │       ├── reference.py
    │       ├── harness.py
    │       └── external_audit.py
    └── tests/
        ├── test_smoke.py
        ├── test_linter.py
        ├── test_law_go_kr.py
        ├── test_corpus_audit.py
        ├── test_cross_statute.py
        ├── test_diff_harness.py
        └── test_external_audit.py
```

---

## 구현 모듈 및 주요 Lean 4 증명 정리 (Phase 0–3)

- **기반 타입 및 법령 정적 린터·커널 (`Types.lean`, `Linter/Kernel.lean`)**: `KRW`, `SignedKRW`, 규범 위계 `NormTier`, 국세기본법 제86조 10원 미만 절사(`truncate10_le`, `truncate10_mod_ten`), 린트 커널 건전성 정리(`isDeadRef_eq_true_iff`, `hasDuplicateKey_cons_cons_same`, `isExpiredSunsetRef_of_mem`).
- **소득세 기본세율·연말정산·신용카드 (`Rates.lean`, `EarnedIncome.lean`, `Art126_2.lean`, `Settlement.lean`)**: 누진계산식과 속산표의 완전 동치성(`basicTax_eq_quickTable`), 단조성(`basicTax_monotone`), 각 공제 상한 정리(`earnedIncomeDeduction_le_cap`, `earnedIncomeTaxCredit_le_cap`, `cardDeduction_le_total_cap`), 결정세액 10원 절사(`determinedTax_mod_ten`).
- **금융소득 비교과세·실무 불변식 (`Art62.lean`, `Invariants.lean`)**: 비교과세 역전방지(`art62_no_reversal`, `naive_general_can_reverse`), 부양가족 연쇄 실격 및 의료비 예외(`dependent_cascade_disqualification`, `dependent_medical_exempt_from_income_limit`), 중복배제 대칭성(`doubleDip_symmetric`), 혼인 페널티 반례(`household_cap_marriage_penalty_witness`).
- **양도소득세·조특법 최저한세·FIFO (`HighValueHome.lean`, `MultiHomeAndMixedUse.lean`, `MinimumTax.lean`)**: 1세대 1주택 12억 비과세(`oneHouse_exempt_below_12Eok`), 장특공제 표 1·표 2 상한 및 3년 미만 0%(`ltcdTable1_le_30`, `ltcdTable2_le_80`, `ltcdTable2_zero_below_3yr`), 거주 2년 절벽(`ltcd_residence_cliff_witness`), 겸용주택 12억 절벽(`mixedUse_deemed_all_residential_below_12Eok`, `mixedUse_12eok_cliff_witness`), 일시적·혼인합가 10년 2주택 특례(`isTempTwoHouseExempt`, `isMarriageTwoHouseExempt`), 최저한세 하한·보존(`amt_preserves_floor`, `amt_credit_conservation`), FIFO 이월공제 보존(`fifo_conservation`).
- **상속세 및 증여세 (`Inheritance/GiftAggregation.lean`)**: 5단계 누진세율과 속산표 동치성(`ihTax_eq_quickTable`), 과세표준 단조성(`ihTax_monotone`), 일괄공제(5억) 최적 경계(`lump_sum_optimal_when_other_le_300M`), 10년 사전증여 합산 및 공제한도 제약(`credit_applied_le_gross`, `prior_gift_bracket_push_witness`).
- **3단 계층 교차 감사 인증서 (`Linter/CrossStatuteCert.lean`)**: 9대 세법 27개 법령(법률·시행령·시행규칙) 입체 참조 무결성 감사에서 확인된 10대 핵심 결함군에 대한 15개 Lean 4 커널 인증서.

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

### 2. 법령 XML 정적 린터 CLI
```bash
PYTHONPATH=python python3 -m formalizelaw_kr.linter.cli \
  --xml data/fixtures/sample_tax_statute.xml \
  --ref-date 2026-11-30 \
  --json
```

### 3. 국가법령정보센터(`www.law.go.kr`) 실시간 35개 세법 전수 감사 CLI (권장)
```bash
PYTHONPATH=python python3 -m formalizelaw_kr.linter.law_go_kr \
  --all-tax-laws \
  --cache-dir .cache/law-go-kr \
  --ref-date 2026-11-30
# 특정 법률만 지정: --laws 소득세법 조세특례제한법 [--json]
```

*(참고) 기존 제3자 코퍼스 비교용 CLI (`south-korea-law` 로컬 클론 필요):*
```bash
PYTHONPATH=python python3 -m formalizelaw_kr.linter.corpus_audit \
  --corpus .cache/south-korea-law \
  --ref-date 2026-11-30 \
  --json
```

### 4. Python ↔ Lean 4 차분 테스트 CLI (14개 전 도메인 · 2,000건)
```bash
PYTHONPATH=python python3 -m formalizelaw_kr.diff_test.harness --cases 2000
# 출력: Differential test complete: total=2000, matched=2000, mismatches=0
```

### 5. 전체 테스트 스위트 실행 (`pytest`)
```bash
PYTHONPATH=python python3 -m pytest python/tests -v
```

---

## 로드맵 (Roadmap)

`Types.lean`의 `NormTier`·`Citation`과 `Linter/Kernel.lean`의 정적 감사 인프라는 세법에 종속되지 않도록 설계되어 있어, 향후 다음 법 영역으로 확장이 가능합니다.

- **근로기준법·노동관계법령**: 연장·야간·휴일 가산수당 중복할증, 연차휴가 비례·월할 산식, 주휴수당 경계 조건 형식화
- **민법·상법**: 법정이자·지연손해금, 상속분·유류분 산정(대습상속·기여분), 주주총회 의결정족수·주식매수청구권 계산
- **행정법·사회보장법**: 행정기본법·국민건강보험법·국민연금법의 기간·시효·급여 산식 및 법령 간 준용(`준용`) 그래프 정합성 검증
- **시행령·시행규칙 계층 연결**: `NormTier` 위계를 활용한 법률 → 대통령령 → 부령 위임입법 누락·충돌 검증

---

## 한계 및 면책 조항 (Limitations & Disclaimer)

1. **고시·예규·통칙·판례 및 별표·서식 미포함**: 본 프로젝트의 법령 감사 및 형식 모델은 `법률`·`대통령령(시행령)`·`부령(시행규칙)`의 조문 본문과 일부 부칙을 대상으로 하며, 국세청·기획재정부·행정안전부의 고시·훈령·예규·기본통칙, 대법원·헌법재판소 판례, 지방자치단체 조례, 별표·별지 서식 내부 규정은 포괄하지 않습니다.
2. **27개 외 타 부처 소관 법령 인용 미검증**: 「민법」, 「상법」, 「자본시장과 금융투자업에 관한 법률」, 「근로기준법」 등 점검 대상 세법 목록(35개 법률 / 9대 세법 27개 3단 법령) 외의 타 부처 소관 법령 조문 인용(`「타법」 제N조`)은 외부 조문 색인 부재로 존재 여부를 검증하지 않았습니다.
3. **미형식화 세목 및 개별 특례**: 현재 Lean 4 세법 형식 모델(`FormalizeLawKR.Tax.*`)은 종합소득세 연말정산·금융소득 비교과세·부동산 양도소득세(1세대 1주택·겸용주택·2주택 특례)·상속세 합산과세·조특법 최저한세·FIFO에 집중되어 있으며, 부가가치세·취득세·재산세·종합부동산세·법인세 일반 손익조정 및 개별 조특법 감면 요건 전체는 형식화되어 있지 않습니다.
4. **자연어 → Lean 4 명세 격차 (Translation / Modeling Gap)**: Lean 4는 우리가 작성한 형식 모델 내부의 수학적·논리적 성질을 커널 수준에서 완벽히 증명하지만, **대한민국 법령의 자연어 조문이 해당 형식 모델로 누락 없이 번역되었는지 여부**는 기계적으로 증명할 수 없으며 법률·세무 전문가의 검토에 의존합니다.
5. **불확정 개념 및 실질과세 원칙 해석 한계**: 세법상 불확정 개념("정당한 사유", "부당한 행위", "경제적 실질" 등), `국세기본법 제14조` 실질과세 원칙, 부당행위계산부인, 부칙 경과규정에 따른 사실관계별 예외 판단은 정형적 형식검증 범위를 벗어납니다.
6. **비자문 면책 (Not Legal or Tax Advice)**: 본 저장소의 코드, 증명, 감사 보고서는 **연구·소프트웨어 검증·입법 품질 분석 목적의 오픈소스 산출물**이며, 어떠한 경우에도 법률 자문이나 세무 대리·신고 지침을 구성하지 않습니다. 실제 세무 신고 및 법적 판단은 반드시 세무사·변호사 등 전문가와 관할 세무관서의 확인을 거치시기 바랍니다.
