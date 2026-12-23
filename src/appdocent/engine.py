"""Turn a question and an app state into a reviewed answer."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .bundle import PLACEHOLDER, Bundle
from .retrieval import ExampleIndex, SectionIndex, normalize
from .state import State

# Set on examples/modan2/dev_questions.json, preferring no answer to a wrong one.
MIN_SCORE = 0.15
MIN_MARGIN = 0.03
MIN_SECTION_SCORE = 0.15
# A topic yields to a manual section that fits the question clearly better.
MIN_TOPIC_TO_SECTION = 0.75
MAX_RELATED = 2


@dataclass(frozen=True)
class Option:
    label: str
    text: str | None = None
    topic: str | None = None
    section: str | None = None


@dataclass(frozen=True)
class Block:
    """One paragraph, list item, table row or code sample quoted from the manual."""

    kind: str
    text: str
    depth: int = 0
    marker: str | None = None
    note: str | None = None


@dataclass(frozen=True)
class Action:
    id: str
    ref: str


@dataclass(frozen=True)
class Answer:
    """``kind`` is "answer", "manual", "clarify" or "unknown".

    A "manual" answer quotes ``section`` in ``blocks``, unedited; ``options`` then holds
    other sections that may fit. It never uses the app state.

    ``dataset_ref`` and ``revision`` are those of the state asked about. The app
    compares them with its current ones before showing the answer or running an action.
    """

    kind: str
    template: str
    topic: str | None = None
    section: str | None = None
    blocks: tuple[Block, ...] = ()
    values: dict[str, Any] | None = None
    ref_fields: frozenset[str] = frozenset()
    options: tuple[Option, ...] = ()
    actions: tuple[Action, ...] = ()
    sources: tuple[str, ...] = ()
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
        self._examples = ExampleIndex({t["id"]: t["examples"] for t in bundle.topics}, bundle.synonyms)
        self._manual = SectionIndex(_section_texts(bundle.sections.values()), bundle.synonyms)

    @classmethod
    def load(cls, path: str | Path) -> Docent:
        return cls(Bundle.load(path))

    def ask(self, question: str, state: State | dict[str, Any]) -> Answer:
        if not isinstance(state, State):
            state = State.from_dict(state)
        where = {"dataset_ref": state.dataset_ref, "revision": state.revision}
        messages = self.bundle.manifest["messages"]
        lang = state.ui_lang

        ranked = [(key, score) for key, score in self._examples.rank(question) if self._may_ask(key, question)]
        manual = self._manual.rank(question)
        needed = max(MIN_SCORE, MIN_TOPIC_TO_SECTION * manual[0][1] if manual else 0.0)
        if not ranked or ranked[0][1] < needed:
            found = [key for key, score in manual if score >= MIN_SECTION_SCORE]
            if not found:
                return Answer("unknown", _in(messages["unknown"], lang), **where)
            return self.quote_section(found[0], state, related=found[1 : 1 + MAX_RELATED])
        near = [key for key, score in ranked if score >= MIN_SCORE and ranked[0][1] - score < MIN_MARGIN]
        if len(near) > 1:
            options = tuple(Option(_in(self._topics[key]["title"], lang), topic=key) for key in near[:3])
            return Answer("clarify", _in(messages["which_topic"], lang), options=options, **where)
        return self.answer_topic(ranked[0][0], state)

    def _may_ask(self, topic_id: str, question: str) -> bool:
        """Whether the question has a word from each group in the topic's ``needs``, if it has any.

        For a topic whose wording is common to unrelated questions, such as "why does it not work".
        """
        text = normalize(question)
        needs = self._topics[topic_id].get("needs", ())
        return all(any(normalize(word) in text for word in words) for words in needs)

    def answer_topic(self, topic_id: str, state: State | dict[str, Any]) -> Answer:
        """Answer a known topic, such as one the user picked from the options."""
        if not isinstance(state, State):
            state = State.from_dict(state)
        topic = self._topics[topic_id]
        common = {
            "topic": topic_id,
            "sources": tuple(s["id"] for s in topic["sources"]),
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

    def quote_section(self, section_id: str, state: State | dict[str, Any], related: list[str] = ()) -> Answer:
        """Quote a manual section, such as one the user picked from the options."""
        if not isinstance(state, State):
            state = State.from_dict(state)
        lang = state.ui_lang
        blocks = tuple(
            Block(b["kind"], _in(b["text"], lang), b.get("depth", 0), b.get("marker"), b.get("note"))
            for b in self.bundle.sections[section_id]["blocks"]
        )
        return Answer(
            "manual",
            _in(self.bundle.manifest["messages"]["manual"], lang),
            section=section_id,
            blocks=blocks,
            options=tuple(Option(self.section_title(key, lang), section=key) for key in related),
            sources=(section_id,),
            dataset_ref=state.dataset_ref,
            revision=state.revision,
        )

    def section_title(self, section_id: str, lang: str) -> str:
        """The headings down to a section, such as "User Guide > Preferences > General"."""
        return " > ".join(_in(title, lang) for title in self.bundle.sections[section_id]["path"])

    def _terms(self, text: dict[str, str], state: State) -> str:
        def fill(match) -> str:
            return self.bundle.term(match[2], state.ui_lang) if match[1] else match[0]

        return PLACEHOLDER.sub(fill, _in(text, state.ui_lang))


def _in(text: dict[str, str], lang: str) -> str:
    return text.get(lang) or text["en"]


def _section_texts(sections) -> list[tuple[str, str, str]]:
    """Each section once per language, so either one can match a mixed question."""
    texts = []
    for section in sections:
        for lang in sorted({lang for title in section["path"] for lang in title}):
            title = _in(section["path"][-1], lang)
            above = [_in(t, lang) for t in section["path"][1:-1]]
            body = [_in(b["text"], lang) for b in section["blocks"] if b["kind"] != "code"]
            texts.append((section["id"], title, "\n".join(above + body)))
    return texts
