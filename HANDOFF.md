# HANDOFF

_2026-12-22 기준_

- **단계**: 계획. 실행 코드, 학습된 모델, 테스트, CI가 없다.
- **설계**: [계획서 v0.4](docs/Modan2_Embedded_Assistant_Plan.md). 매뉴얼을 근거로 쓰는 검색(RAG) 구조, Modan2 내장·빌드 방식, ONNX Runtime 사용까지 정했다.
- **환경**: `~/venv/AppDocent`(Python 3.12), 의존성 없음.
- **Modan2**: 아직 아무것도 바꾸지 않았다. 코드 조사는 `334f153` 기준이며 실험용 커밋은 고정하지 않았다.

## 주의할 점

- 계획서의 데모 상황 A~D(2장)와 비교 실험 A~D(4장)는 서로 다른 것이다.
- 계획서의 Modan2 링크는 `main`의 줄 번호를 가리키므로 어긋날 수 있다.

다음 일은 [TODOs.md](TODOs.md), 지난 일은 [devlog/](devlog/README.md).
