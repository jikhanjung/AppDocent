"""Turn a question and an app state into a reviewed answer."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .bundle import PLACEHOLDER, Bundle
from .retrieval import Index
from .state import State

# Provisional: to be set on the development questions, not on the unit tests.
MIN_SCORE = 0.15
MIN_MARGIN = 0.03


@dataclass(frozen=True)
class Option:
    label: str
    text: str | None = None
    topic: str | None = None


@dataclass(frozen=True)
class Action:
    id: str
    ref: str


@dataclass(frozen=True)
class Answer:
    """``kind`` is "answer", "clarify" or "unknown".

    ``dataset_ref`` and ``revision`` are those of the state asked about. The app
    compares them with its current ones before showing the answer or running an action.
    """

    kind: str
    template: str
    topic: str | None = None
    values: dict[str, Any] | None = None
    ref_fields: frozenset[str] = frozenset()
    options: tuple[Option, ...] = ()
    actions: tuple[Action, ...] = ()
    sources: tuple[dict[str, str], ...] = ()
    dataset_ref: str | None = None
    revision: int | None = None

    def render(self, name_of: Callable[[str], str] = str) -> str:
        """Fill in values; ``name_of`` turns an object ref into its display name."""

        def fill(match) -> str:
            name = match[2]
            value = (self.values or {})[name]
            items = value if isinstance(value, list) else [value]
            return ", ".join(name_of(i) if name in self.ref_fields else str(i) for i in items)

        return PLACEHOLDER.sub(fill, self.template)


class Docent:
    def __init__(self, bundle: Bundle):
        self.bundle = bundle
        self._topics = {t["id"]: t for t in bundle.topics}
        self._index = Index({t["id"]: t["examples"] for t in bundle.topics}, bundle.synonyms)

    @classmethod
    def load(cls, path: str | Path) -> Docent:
        return cls(Bundle.load(path))

    def ask(self, question: str, state: State | dict[str, Any]) -> Answer:
        if not isinstance(state, State):
            state = State.from_dict(state)
        where = {"dataset_ref": state.dataset_ref, "revision": state.revision}
        messages = self.bundle.manifest["messages"]

        ranked = self._index.rank(question)
        if not ranked or ranked[0][1] < MIN_SCORE:
            return Answer("unknown", messages["unknown"], **where)
        near = [key for key, score in ranked if score >= MIN_SCORE and ranked[0][1] - score < MIN_MARGIN]
        if len(near) > 1:
            options = tuple(Option(self._topics[key]["title"], topic=key) for key in near[:3])
            return Answer("clarify", messages["which_topic"], options=options, **where)
        return self.answer_topic(ranked[0][0], state)

    def answer_topic(self, topic_id: str, state: State | dict[str, Any]) -> Answer:
        """Answer a known topic, such as one the user picked from the options."""
        if not isinstance(state, State):
            state = State.from_dict(state)
        topic = self._topics[topic_id]
        common = {
            "topic": topic_id,
            "sources": tuple(topic["sources"]),
            "dataset_ref": state.dataset_ref,
            "revision": state.revision,
        }
        if "text" in topic:
            return Answer("answer", self._terms(topic["text"], state), **common)

        diagnostic = state.current_diagnostic()
        if diagnostic and self.bundle.accepts(diagnostic.id, diagnostic.values):
            fields = self.bundle.diagnostics[diagnostic.id]
            for case in topic["cases"]:
                when = case["when"]
                if when["diagnostic"] != diagnostic.id:
                    continue
                if any(diagnostic.values[k] != v for k, v in when.get("values", {}).items()):
                    continue
                action = case.get("action")
                actions = ()
                if action and action["id"] in state.actions:
                    actions = (Action(action["id"], diagnostic.values[action["ref"]]),)
                return Answer(
                    "answer",
                    self._terms(case["text"], state),
                    values=diagnostic.values,
                    ref_fields=frozenset(k for k, kind in fields.items() if kind in ("ref", "refs")),
                    actions=actions,
                    **common,
                )
        ask = topic["ask"]
        options = tuple(Option(self._terms(o["label"], state), self._terms(o["text"], state)) for o in ask["options"])
        return Answer("clarify", self._terms(ask["text"], state), options=options, **common)

    def _terms(self, text: str, state: State) -> str:
        def fill(match) -> str:
            return self.bundle.term(match[2], state.ui_lang) if match[1] else match[0]

        return PLACEHOLDER.sub(fill, text)
