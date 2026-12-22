# CLAUDE.md

AppDocent는 앱에 넣는 작은 오프라인 도움말 프레임워크다. 웹 서비스도 독립 실행 앱도 아니며, 현재는 데스크톱 쪽 규칙을 따른다. 첫 대상은 Modan2(PyQt5), 두 번째 후보는 Notavela다. 지금은 **초기 시제품**이다. 가상 진단으로 답하는 Python 엔진이 있고, Modan2 연결과 모델은 없다. 설계 기준은 [docs/Modan2_Embedded_Assistant_Plan.md](docs/Modan2_Embedded_Assistant_Plan.md)다.

세션을 시작하면 [HANDOFF.md](HANDOFF.md)와 [TODOs.md](TODOs.md)를 먼저 읽는다.

## 공통 가이드 (`.guides`)

새 저장소 규칙은 `.guides/new-repo.md`, Python 환경은 `.guides/python-env.md`, 코드 품질·CI·패키징은 `.guides/desktop/README.md`에 있다. `.guides`는 `../devdocs/guides`를 가리키는 로컬 상대 심볼릭 링크이고 gitignore되어 있다. 없거나 끊어졌으면 형제 devdocs 체크아웃이 없는 것이다. devdocs는 비공개이고 이 저장소는 공개이므로 **가이드를 여기에 커밋하지 않는다.**

## 구조

- `src/appdocent/`: 엔진. `state`(앱 상태), `bundle`(묶음 읽기·검증), `retrieval`(검색), `engine`(답변 결정), `build`(매뉴얼로 묶음 생성, `appdocent[build]` 필요).
- `examples/modan2/`: Modan2용 주제 원본(`source/`)과 질문 세트. Modan2에 연결할 때 주제 원본은 그쪽 저장소로 옮긴다.
- `docs/`: 설계와 계획. 현재 유효한 내용만 유지한다. 앱과의 약속은 [docs/state-format.md](docs/state-format.md).
- `devlog/`: 작업 기록과 결정의 이유. 파일명 규칙과 색인은 [devlog/README.md](devlog/README.md).
- `HANDOFF.md`: 현재 상태만. 지난 일은 devlog로 옮긴다.
- `TODOs.md`: 남은 일만. 끝난 항목은 지운다.

## 환경

Python 3.12, 가상환경은 `~/venv/AppDocent`(저장소 안에 `.venv`를 만들지 않는다). 설치는 `uv pip install`을 쓰고, 명령은 `~/venv/AppDocent/bin/python`으로 실행한다.

```bash
uv pip install --python ~/venv/AppDocent/bin/python -e '.[dev]'
~/venv/AppDocent/bin/python -m pytest -q
uvx ruff==0.15.22 check . && uvx ruff==0.15.22 format --check .
~/venv/AppDocent/bin/python -m appdocent build ../Modan2 examples/modan2/source --out docent_bundle
~/venv/AppDocent/bin/python -m appdocent eval docent_bundle examples/modan2/dev_questions.json
# 매뉴얼이 바뀌어 build가 실패하면, 해당 주제를 다시 검토한 뒤 --accept로 새 해시를 기록한다
# Modan2의 진단 함수로 테스트용 상태를 다시 만든다 (HOME은 반드시 빈 임시 폴더)
HOME=$(mktemp -d) PYTHONDONTWRITEBYTECODE=1 /home/<user>/venv/Modan2/bin/python examples/modan2/make_states.py ../Modan2
```

## 설계에서 지킬 것

- 실행 모듈은 Qt에 의존하지 않는다. 앱별 화면과 진단 수집은 앱 쪽 어댑터에 둔다.
- 실행 모듈의 언어는 대상 앱을 따른다. Modan2용은 Python이다. 앱 사이에는 도움말 묶음 형식, ONNX 모델, 테스트 사례를 공유한다.
- 실행 모듈은 지금 표준 라이브러리만 쓴다. 필요해지면 Modan2용은 numpy, scipy, ONNX Runtime까지만 허용한다. ONNX Runtime은 모델을 쓸 때만 필요하다. 문서 해석 도구는 `appdocent[build]`에만 넣는다.
- 매뉴얼 내용을 모델 가중치에 외우게 하지 않는다. 검수 주제(1층)나 매뉴얼 절(2층)을 근거로 답한다.
- 묶음 생성 중에는 언어모델 호출과 학습을 하지 않는다. 같은 입력이면 같은 결과가 나와야 한다.
- 실행 중 네트워크를 쓰지 않으며, 앱 데이터를 자동으로 고치지 않는다.
- 시험과 질문 합성에는 공개 문서와 가상 데이터만 쓴다. 실제 표본 자료는 넣지 않는다.

## 작업 규칙

- 문서와 devlog는 한국어, `README.md`와 커밋 메시지는 영어로 쓴다.
- 의미 있는 작업 단위마다 그때그때 devlog를 쓰고 색인에 추가한다. 사용자 결정은 말한 그대로 인용한다.
- 추정과 측정을 구분해 적는다.
- 검색 기준은 `dev_questions.json`에만 맞춘다. `check_questions.json`의 실패를 보고 고치지 않는다. 고쳤다면 새 확인용 질문을 쓴다.
- 커밋, push, 릴리스는 사용자가 요청할 때만 한다.
- 비밀값은 gitignore된 `.env`에만 둔다. 공개 저장소이므로 로컬 기록이나 개인정보를 커밋하지 않는다.
- Modan2 쪽 변경은 형제 저장소 `../Modan2`에서 그 저장소의 `CLAUDE.md`를 따른다.
