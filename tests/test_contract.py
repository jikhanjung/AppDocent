"""What the engine accepts from an app and from a bundle."""

import copy
import json
from pathlib import Path

import pytest

from appdocent import Bundle, BundleError, Docent, State, StateError
from appdocent.__main__ import main

ROOT = Path(__file__).parent.parent
BUNDLE = ROOT / "examples/modan2/source"
STATE = json.loads((ROOT / "tests/fixtures/modan2_states.json").read_text(encoding="utf-8"))["cases"][
    "fewer_landmarks"
]["state"]


@pytest.mark.parametrize(
    "change",
    [{"format": 2}, {"app": None}, {"revision": "42"}, {"revision": True}, {"diagnostic": {"id": "x"}}],
)
def test_malformed_state_is_rejected(change):
    with pytest.raises(StateError):
        State.from_dict(STATE | change)


@pytest.mark.parametrize("change", [{"id": "added_in_a_newer_app"}, {"values": {"expected": 12}}])
def test_a_diagnostic_the_bundle_cannot_use_is_ignored(change):
    state = STATE | {"diagnostic": STATE["diagnostic"] | change}
    assert Docent.load(BUNDLE).answer_topic("missing_not_estimated", state).kind == "clarify"


def test_object_names_are_not_treated_as_placeholders():
    answer = Docent.load(BUNDLE).answer_topic("missing_not_estimated", STATE)
    assert answer.render(lambda _: "{found}").startswith("{found}의 랜드마크 칸은 11개")


def broken(edit):
    bundle = Bundle.load(BUNDLE)
    topics = copy.deepcopy(bundle.topics)
    edit(topics[0])
    return Bundle(bundle.manifest, topics, bundle.diagnostics, bundle.terms, bundle.synonyms, [])


@pytest.mark.parametrize(
    "edit",
    [
        lambda t: t["cases"][0].update(text={"en": "{nothing}"}),
        lambda t: t["cases"][0].update(text={"en": "{ui:No Such Button}"}),
        lambda t: t["cases"][0]["when"].update(diagnostic="nothing"),
        lambda t: t["cases"][0]["when"].update(values={"direction": "sideways"}),
        lambda t: t["cases"][0].update(action={"id": "open_object", "ref": "found"}),
        lambda t: t["cases"][0].update(text={"ko": "영어 없음"}),
        lambda t: t["cases"][0]["text"].update(ko="{nothing}"),
        lambda t: t.update(sources=[]),
        lambda t: t.update(id="estimated_circle"),
    ],
)
def test_broken_bundle_is_rejected(edit):
    with pytest.raises(BundleError):
        broken(edit)


def test_command_line(tmp_path, capsys):
    path = tmp_path / "state.json"
    path.write_text(json.dumps(STATE), encoding="utf-8")
    assert main(["check", str(BUNDLE)]) == 0
    assert main(["ask", str(BUNDLE), "왜 자동으로 안 채워져?", "--state", str(path)]) == 0
    assert "local:2의 랜드마크 칸은 11개" in capsys.readouterr().out
    assert main(["eval", str(BUNDLE), str(ROOT / "examples/modan2/dev_questions.json")]) == 0
    assert "covered: first" in capsys.readouterr().out
