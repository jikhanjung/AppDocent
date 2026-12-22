# HANDOFF

_2026-12-22 기준_

- **단계**: 초기 시제품. 가상 진단으로 한 가지 데모 질문에 답한다. Modan2 연결, 모델, CI는 없다.
- **설계**: [계획서 v0.5](docs/Modan2_Embedded_Assistant_Plan.md), [상태 형식 v1](docs/state-format.md).
- **코드**: `src/appdocent/`, 테스트 36개 통과. 주제는 5개.
- **검색**: 개발용 질문에서 답이 있는 질문 38/50, 범위 밖 질문 13/20. 범위 밖 질문에 틀린 답을 하는 문제가 남아 있다.
- **Modan2**: 아무것도 바꾸지 않았다. `334f153`(0.2.1)에 고정해 검수했다.

## 주의할 점

- `engine.py`의 기준 점수와 `retrieval.py`의 동의어 가중치는 임시값이다.
- `make_states.py`는 빈 임시 폴더를 `HOME`으로 줘야 실행된다. Modan2를 불러오면 설정 폴더가 생기기 때문이다.
- 계획서의 데모 상황 A~D(2장)와 비교 실험 A~D(4장)는 서로 다른 것이다.
- 계획서의 Modan2 링크는 `main`의 줄 번호를 가리키므로 어긋날 수 있다.

다음 일은 [TODOs.md](TODOs.md), 지난 일은 [devlog/](devlog/README.md).
