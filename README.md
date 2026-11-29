# FormalizeLaw-KR

대한민국 법령의 조문·산식·규범 위계를 **Lean 4**로 형식 검증(Formal Verification)하고, 법령 데이터 기반 정합성 검사 및 차분 테스트(Differential Testing)를 수행하는 프로젝트입니다.  
초기 대상은 **한국 조세법령(`FormalizeLawKR.Tax`)**으로 시작하며, 향후 민법·상법·행정법 등 대한민국 전체 법령 체계로 확장 가능하도록 설계되었습니다.

## 아키텍처

```
Law XML (국가법령정보센터 조문·별표)
   │
   ▼
Linter / IR (Python `formalizelaw_kr`: 조문 파싱, 규범 위계·결함 린트, 중간표현 생성)
   │
   ▼
Lean 4 Proofs (`lean/FormalizeLawKR/`: 순수 Lean 4 표준 라이브러리 기반 형식 명세 및 정리 증명)
   │
   ▼
Differential Testing (Python ↔ `lake exe formalizelaw-kr-eval` 교차 검증)
```

- **`lean/`**: Mathlib 없이 순수 Lean 4 표준 라이브러리만 사용하여 빠르게 빌드되는 법령 형식 모델(`FormalizeLawKR`, 조세 분야는 `FormalizeLawKR.Tax` 하위 네임스페이스) 및 실행기(`formalizelaw-kr-eval`)
- **`python/`**: 법령 XML 파싱, IR 변환, 정적 린트 및 Lean 실행기와의 차분 테스트 하니스(`formalizelaw_kr`)

## 로드맵 (Phase 0–3)

- **Phase 0 — 기반 구축 (Foundation)**: 저장소 초기화, Lean 4(`elan`) 및 Python 개발 환경 구성, 공통 법령·규범 위계·금액 타입(`KRW`, `NormTier`, `Citation`, `truncate10`) 정의 및 스모크 테스트
- **Phase 1 — 핵심 조세법 모델링 (`FormalizeLawKR.Tax`)**: 종합소득세 과세표준·누진세율 구간, 10원 미만 절사, 기본공제 및 산출세액 계산식의 Lean 4 명세와 단조성·경계값 성질 증명
- **Phase 2 — 법령 파서 및 린터**: 국가법령정보 XML 파싱, 조문 참조·시행연도·규범 위계(`법률 > 대통령령 > 부령 > 고시 > 예규`) 린터 및 IR 생성
- **Phase 3 — 차분 테스트 및 법령 확장**: Python 참조 구현과 Lean 4 실행기 간 자동 차분 테스트 파이프라인 구축, 감면·공제 특례 및 타 법령 도메인으로의 모듈 확장
