# HANDOFF

_2026-12-23 기준_

- **단계**: 초기 시제품. 가상 진단에 따라 주제 6개에 답하고(그중 `analysis_refused`는 문구 검수 전), 나머지는 매뉴얼 절을 인용한다. Modan2에는 별도 브랜치에서만 연결했다. 모델과 CI는 없다.
- **설계**: [계획서 v0.6](docs/Modan2_Embedded_Assistant_Plan.md), [상태 형식 v1](docs/state-format.md).
- **코드**: `src/appdocent/`, 테스트 69개 통과. `build`로 Modan2 매뉴얼 190개 절을 묶는다.
- **검색**: 확인용 질문에서 첫 답이 맞음 14/24, 틀린 답 0/24, 범위 밖 거절 9/10. 매뉴얼과 낱말이 다르면 모른다고 답한다.
- **Modan2**: 진단 기록, 변경 번호, 질문 패널이 브랜치 `feature/appdocent-diagnostics`(`e7f9233`, 0.2.3 기준)에 있다. origin에 push했고 병합은 하지 않았다. 사용자가 써 본 뒤 정한다. 시작 언어 버그 수정은 `main`에 병합됐다(PR #128, `dbf1830`). 릴리스는 아직이다. 주제 검수는 `334f153`(0.2.1) 기준이다.

## 주의할 점

- `~/venv/Modan2`는 이 저장소의 소스를 바로 쓴다(`-e` 설치). 엔진이나 주제를 고치면 Modan2의 `appdocent_bundle/`을 다시 만든다.
- 기준 점수는 개발용 문항이 80개일 때 맞춘 값이다. `check_questions.json`은 한 번 썼으니, 검색을 고친 뒤에는 새 확인용 질문이 필요하다.
- `make_states.py`는 빈 임시 폴더를 `HOME`으로 줘야 실행된다. Modan2를 불러오면 설정 폴더가 생기기 때문이다.
- 계획서의 데모 상황 A~D(2장)와 비교 실험 A~D(4장)는 서로 다른 것이다.
- 계획서의 Modan2 링크는 `main`의 줄 번호를 가리키므로 어긋날 수 있다.

다음 일은 [TODOs.md](TODOs.md), 지난 일은 [devlog/](devlog/README.md).
