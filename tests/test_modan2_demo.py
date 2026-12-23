"""One question, different data: the answer must follow the current diagnostic."""

import copy
import json
from pathlib import Path

import pytest

from appdocent import Docent

ROOT = Path(__file__).parent.parent
CASES = json.loads((ROOT / "tests/fixtures/modan2_states.json").read_text(encoding="utf-8"))["cases"]
QUESTION = "왜 자동으로 안 채워져?"


@pytest.fixture(scope="module")
def docent():
    return Docent.load(ROOT / "examples/modan2/source")


def ask(docent, case, question=QUESTION, **changes):
    state = copy.deepcopy(CASES[case]["state"]) | changes
    answer = docent.ask(question, state)
    return answer, answer.render(CASES[case]["names"].__getitem__)


def test_fewer_landmarks_names_the_object_and_says_insert(docent):
    answer, text = ask(docent, "fewer_landmarks")
    assert answer.kind == "answer"
    assert text.startswith("B의 랜드마크 칸은 11개로, 비교 기준인 A의 12개보다 적습니다.")
    assert "[결측 삽입]" in text
    assert [(a.id, a.ref) for a in answer.actions] == [("open_object", "local:2")]


def test_more_landmarks_suggests_insert_only_for_the_reference(docent):
    _, text = ask(docent, "more_landmarks")
    assert "13개로" in text and "많습니다" in text
    assert "B에 점이 더 찍혔다면 남는 점을 지우고" in text
    assert "A 쪽 그 자리에 [결측 삽입]" in text


def test_missing_everywhere_gives_the_displayed_number(docent):
    answer, text = ask(docent, "missing_everywhere")
    assert text.startswith("랜드마크 7번을 기록한 개체가 하나도 없어서")
    assert "결측 삽입" not in text
    assert not answer.actions


def test_one_missing_axis_is_not_called_a_missing_landmark(docent):
    _, text = ask(docent, "one_axis_missing_everywhere")
    assert "점 전체가 빠진 것은 아닐 수 있으니" in text


def test_too_few_recorded_uses_the_3d_minimum(docent):
    answer, text = ask(docent, "too_few_recorded_3d")
    assert text.startswith("C에 좌표가 모두 기록된 랜드마크는 2개입니다.")
    assert "3D" in text and "최소 3개" in text
    assert [(a.id, a.ref) for a in answer.actions] == [("open_object", "local:3")]


def test_several_objects_are_all_named(docent):
    _, text = ask(docent, "too_few_recorded_3d_many")
    assert "C, D" in text


def test_two_recorded_landmarks_are_enough_in_2d():
    assert CASES["two_recorded_2d"]["state"]["diagnostic"] is None


def test_situations_get_different_answers(docent):
    texts = [ask(docent, case)[1] for case in CASES if case != "two_recorded_2d"]
    assert len(set(texts)) == len(texts)


@pytest.mark.parametrize("changes", [{}, {"revision": 43}, {"dataset_ref": "local:4"}])
def test_without_a_current_diagnostic_it_asks(docent, changes):
    case = "fewer_landmarks" if changes else "complete"
    answer, text = ask(docent, case, **changes)
    assert answer.kind == "clarify"
    assert "어떤 경고가 나왔나요?" in text
    assert len(answer.options) == 3
    assert not answer.actions
    assert "11" not in text


@pytest.mark.parametrize(
    ("question", "topic"),
    [
        ("가운데 점을 빠뜨렸어", "insert_missing_row"),
        ("빈 동그라미는 내가 찍은 점이야?", "estimated_circle"),
        ("PCA만 하려는데 그룹이 꼭 필요해?", "pca_without_groups"),
        ("TPS에서 -999는 어떻게 처리해?", "tps_missing_sentinel"),
    ],
)
def test_other_questions_are_answered_despite_a_diagnostic(docent, question, topic):
    answer, text = ask(docent, "fewer_landmarks", question)
    assert (answer.kind, answer.topic) == ("answer", topic)
    assert "11개" not in text


@pytest.mark.parametrize("question", ["오늘 날씨 어때?", "이 결과를 논문에 써도 될까?", ""])
def test_out_of_scope_is_declined(docent, question):
    assert ask(docent, "fewer_landmarks", question)[0].kind == "unknown"


@pytest.mark.parametrize("case", [case for case in CASES if CASES[case]["state"]["diagnostic"]])
def test_answers_follow_the_app_language(docent, case):
    answer, text = ask(docent, case, ui_lang="en")
    assert answer.kind == "answer"
    assert text.isascii()


def test_questions_back_follow_the_app_language(docent):
    answer, text = ask(docent, "complete", ui_lang="en")
    assert all(part.isascii() for o in answer.options for part in (text, o.label, o.text))
    assert "[Insert Missing]" in answer.options[0].text
    assert ask(docent, "complete", "오늘 날씨 어때?", ui_lang="en")[1].isascii()


def test_a_language_without_translations_gets_english(docent):
    assert ask(docent, "fewer_landmarks", ui_lang="fr")[1] == ask(docent, "fewer_landmarks", ui_lang="en")[1]


def test_actions_the_app_does_not_offer_are_left_out(docent):
    assert not ask(docent, "fewer_landmarks", actions=[])[0].actions


@pytest.mark.parametrize(
    "question", ["분석이 왜 안 돼?", "분석이 왜 안 되는지 모르겠어", "PCA가 왜 안 돼", "Why can't I run the analysis?"]
)
@pytest.mark.parametrize(
    ("case", "start"),
    [
        ("fewer_landmarks", "랜드마크 개수가 개체마다 달라서 분석을 실행하지 않았습니다. B의 랜드마크 칸은 11개로"),
        ("more_landmarks", "랜드마크 개수가 개체마다 달라서 분석을 실행하지 않았습니다. B의 랜드마크 칸은 13개로"),
        ("missing_everywhere", "빠진 랜드마크를 추정할 수 없어서 분석을 실행하지 않았습니다. 랜드마크 7번"),
    ],
)
def test_a_refused_analysis_is_explained_by_its_cause_first(docent, case, start, question):
    answer, text = ask(docent, case, question)
    assert (answer.kind, answer.topic) == ("answer", "analysis_refused")
    assert text.startswith(start)


@pytest.mark.parametrize(
    "question", ["프린터가 안 돼", "CVA가 뭐야?", "PCA 결과를 어떻게 해석해?", "분석은 어떻게 해?"]
)
def test_other_questions_are_not_taken_for_a_refused_analysis(docent, question):
    assert ask(docent, "fewer_landmarks", question)[0].topic != "analysis_refused"
