# jikhanjung 002: 저장소 기본 환경

2026-12-22. 사용자: "devdocs repo 확인해서 현재 이 repo 에 맞게 환경 세팅해줘. devlog 등."

devdocs의 새 저장소 체크리스트와 Python 환경 규칙을 적용했다.

## 한 일

- `.gitignore`, `CLAUDE.md`, `HANDOFF.md`, `TODOs.md`, `devlog/`를 만들고 `README.md`에 링크를 넣었다.
- `.guides` 상대 심볼릭 링크를 걸었다. gitignore되어 있어 저장소에는 들어가지 않는다.
- uv로 Python 3.12 가상환경 `~/venv/AppDocent`를 만들었다. Modan2 CI와 같은 Python 버전이다. 의존성은 아직 넣지 않았다.

## 적용하지 않은 것

- 웹 배포 등급, 배포 스크립트, 모바일 항목: 해당 없음.
- 브랜드 식별자: 독립 실행 앱이 아니라 앱에 들어가는 라이브러리라 지금은 필요 없다.
- CI와 `pyproject.toml`: 코드가 생길 때 만든다.
- `LICENSE`: 사용자가 정해야 한다. 공개 저장소이고 Modan2 배포본에 들어갈 예정이라 첫 wheel 전에 필요하다.
