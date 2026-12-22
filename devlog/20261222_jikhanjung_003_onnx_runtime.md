# jikhanjung 003: 대상 앱별 언어와 ONNX Runtime

2026-12-22. [계획서](../docs/Modan2_Embedded_Assistant_Plan.md)를 v0.4로 고쳤다.

## 결정

사용자: "이 프로젝트는 web 은 아니고 desktop 이라기에도 좀 애매한데, 어쨌거나 현재로서는 desktop 에 가깝겠지. 타겟이 되는 프로젝트에 따라 사용하는 언어는 달라야 할 것이고. 지금은 Modan2 니까 onnx 를 파이썬에서 사용하면 되겠네. 그리고 onnx runtime 넣어도 괜찮을 것 같아."

- 데스크톱 쪽 가이드를 따른다.
- 실행 모듈은 대상 앱의 언어로 만들고, 도움말 묶음 형식, ONNX 모델, 테스트 사례를 공유한다.
- v0.3의 "numpy로 직접 추론하는 방식을 먼저 시험한다"는 취소하고 ONNX Runtime을 쓴다.

## 측정

PyPI의 onnxruntime 1.32.0, Python 3.12 wheel. 압축 / 압축 해제 크기.

- Windows x64: 16.7MB / 50.5MB
- Linux x64: 27.8MB / 75.7MB
- macOS arm64: 22.5MB / 83.2MB

라이선스는 MIT, numpy 조건은 1.21.6 이상이다. protobuf, flatbuffers, packaging에 의존한다. PyInstaller 배포본 크기와 추론 속도는 아직 재지 않았다.

## 크기 목표 변경

기존 목표는 런타임을 포함해 설치 크기 증가 30MB 이하였다. 런타임만으로 넘기 때문에, 30MB 한도를 도움말 묶음에만 적용하고 런타임은 따로 기록하도록 바꿨다. 이 기준은 사용자의 결정에 맞춰 작업자가 제안한 것이다.
