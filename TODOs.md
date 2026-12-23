# TODOs

끝난 항목은 지운다.

## 사용자가 정할 것

- 라이선스. 첫 wheel을 배포하기 전에 필요하다.

## AppDocent

- 검수 주제를 5개에서 30개로 늘린다.
- 모른다고 답할 때, 점수가 낮은 후보라도 "혹시 이 중에 있나요?"로 보여 줄지 정한다.
- 최종 평가용 200문항을 따로 쓴다. 개발용 질문과 섞지 않는다.
- 실험 A·B 평가, 그 결과를 보고 C 진행.
- C를 채택하면 Modan2의 세 플랫폼 잠금 파일과 `THIRD-PARTY-NOTICES.md`에 ONNX Runtime을 추가하고, PyInstaller 배포본에서 크기를 잰다.
- 테스트와 ruff를 돌리는 CI.
- 계획서의 데모 상황과 비교 실험이 둘 다 A~D인 것을 구분되게 바꾼다.

## Modan2 연결

- `feature/appdocent-diagnostics` 브랜치의 push와 병합 여부를 정한다. 병합한 뒤 배포하려면 `appdocent` wheel, 의존성, `build.py`를 정해야 한다.
- 한국어로 설정해도 시작 화면이 영어로 나오는 버그(`MdAppSetup._load_translations`).
- Object의 한국어 용어를 정한다. 화면은 "개체", 매뉴얼은 "객체"다.
- 랜드마크가 기준보다 **많은** 개체에도 "Insert Missing"을 권하는 경고 문구를 고칠지 검토한다. 첫 개체가 틀린 쪽일 수도 있어서, 문구만 나누는 것으로는 부족하다.
