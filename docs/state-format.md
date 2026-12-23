# 앱 상태 형식 v1

앱이 질문과 함께 AppDocent에 넘기는 상태다. 두 저장소 사이의 약속이므로, 호환되지 않게 바꿀 때는 `format`을 올린다. Modan2의 `feature/appdocent-diagnostics` 브랜치가 이 형식으로 상태를 만든다. 아직 병합하지 않았다.

```json
{
  "format": 1,
  "app": "modan2",
  "ui_lang": "ko",
  "dataset_ref": "local:3",
  "revision": 42,
  "diagnostic": {
    "id": "landmark_count_mismatch",
    "source": "general_analysis",
    "dataset_ref": "local:3",
    "revision": 42,
    "values": {
      "object_ref": "local:2",
      "reference_ref": "local:1",
      "expected": 12,
      "found": 11,
      "direction": "fewer"
    }
  },
  "actions": ["open_object"]
}
```

| 필드 | 필수 | 뜻 |
|---|---|---|
| `format` | 예 | 형식 버전. 지금은 1 |
| `app`, `ui_lang` | 예 | 앱 이름, 화면 표시 언어. 답변, UI 명칭, 매뉴얼 인용을 이 언어로 보여 주고, 없으면 영어로 보여 준다 |
| `dataset_ref`, `revision` | 아니요 | **지금** 열려 있는 대상과 데이터 변경 번호 |
| `diagnostic` | 아니요 | 마지막으로 기록한 진단. 없으면 `null` |
| `actions` | 아니요 | 앱이 지금 실행할 수 있는 동작 |

## 규칙

- **진단에는 기록한 시점의 `dataset_ref`와 `revision`을 넣는다.** 현재 값과 하나라도 다르면 AppDocent가 진단을 쓰지 않고 되묻는다.
- **표본 이름을 넘기지 않는다.** 참조만 넘기고, 앱이 `answer.render(name_of)`로 표시 직전에 이름을 채운다. 좌표와 이미지도 넘기지 않는다.
- **번호는 화면에 보이는 번호(1부터)로 바꿔서 넘긴다.** AppDocent는 변환하지 않는다.
- **같은 대상이 검사를 모두 통과하면 앱이 그 대상의 진단을 지운다.** 지우지 않아도 변경 번호가 같으면 AppDocent는 그 진단을 계속 쓴다.
- `revision`은 앱을 켤 때마다 다시 시작해도 된다. 그 경우 진단도 저장하지 않아야 한다.
- `source`는 진단을 기록한 검사의 이름이다. Modan2는 `general_analysis`와 `analysis_run`을 쓴다. AppDocent는 지금 이 값으로 답을 바꾸지 않는다.
- 형식이 틀리면 `StateError`를 낸다. 묶음이 모르는 진단이거나 필요한 값이 빠졌으면 오류를 내지 않고 진단이 없는 것처럼 되묻는다.
- 답에는 질문 당시의 `dataset_ref`와 `revision`이 들어 있다. 앱은 답을 표시하기 전과 동작을 실행하기 전에 현재 값과 비교한다.

## 답의 종류

| `kind` | 앱이 할 일 |
|---|---|
| `answer` | 검수된 답. `render(name_of)`로 표시하고 `actions`를 버튼으로 보여 준다 |
| `manual` | 매뉴얼 인용. `section_title`과 `blocks`를 그대로 보여 준다. 앱 상태를 쓰지 않으며 동작 버튼이 없다. `options`는 함께 볼 만한 절이다 |
| `clarify` | 되묻기. `options`를 고를 수 있게 보여 준다 |
| `unknown` | 근거 없음. 매뉴얼 열기를 제공한다 |

사용자가 고른 `option`에 `topic`이 있으면 `answer_topic`, `section`이 있으면 `quote_section`을 부른다.

## Modan2 진단

진단마다 필요한 값은 묶음의 `topics.json`에 선언한다.

| `id` | 값 |
|---|---|
| `landmark_count_mismatch` | `object_ref`, `reference_ref`(비교 기준. 랜드마크가 있는 첫 개체이며, 데이터셋의 첫 개체와 다를 수 있다), `expected`, `found`, `direction`: `fewer` 또는 `more` |
| `unimputable_landmarks` | `landmarks`(화면 번호), `coverage`: 모든 좌표가 빠졌으면 `whole`, 일부 축만 빠졌으면 `partial` |
| `unfittable_objects` | `object_refs`, `first_object_ref`, `recorded`(개체별 개수), `required`, `dimension`, `offenders`: `one` 또는 `many` |

값을 만드는 참고 구현은 [examples/modan2/make_states.py](../examples/modan2/make_states.py)의 `diagnose`다. 실제 어댑터에서 `find_unfittable_objects`를 부를 때는 Modan2의 기존 코드처럼 `MdDatasetOps`의 개체 목록을 써야 한다. 참고 구현은 곡선이 없는 가상 데이터만 다룬다.
