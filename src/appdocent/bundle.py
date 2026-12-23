"""Load a help bundle and reject one whose answers could not be rendered."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

FORMAT = 1
PLACEHOLDER = re.compile(r"\{(ui:)?([^{}]+)\}")

_FIELD_CHECKS = {
    "ref": lambda v: isinstance(v, str),
    "refs": lambda v: isinstance(v, list) and bool(v) and all(isinstance(i, str) for i in v),
    "int": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "ints": lambda v: isinstance(v, list) and bool(v) and all(isinstance(i, int) for i in v),
}


class BundleError(ValueError):
    """The bundle is missing something its answers need."""


class Bundle:
    def __init__(
        self, manifest: dict, topics: list[dict], diagnostics: dict, terms: dict, synonyms: dict, sections: list[dict]
    ):
        self.manifest = manifest
        self.topics = topics
        self.diagnostics = diagnostics
        self.terms = terms
        self.synonyms = synonyms
        self.sections = {s["id"]: s for s in sections}
        self._validate()

    @classmethod
    def load(cls, path: str | Path) -> Bundle:
        root = Path(path)
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        for name, digest in manifest.get("files", {}).items():
            file = root / name
            if not file.exists() or hashlib.sha256(file.read_bytes()).hexdigest() != digest:
                raise BundleError(f"{name} is missing or damaged")
        topics, terms, synonyms = (
            json.loads((root / name).read_text(encoding="utf-8"))
            for name in ("topics.json", "terms.json", "synonyms.json")
        )
        # The reviewed source of a bundle has no sections yet; ``build`` adds them.
        path = root / "sections.jsonl"
        lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
        sections = [json.loads(line) for line in lines]
        return cls(manifest, topics["topics"], topics["diagnostics"], terms, synonyms, sections)

    def term(self, name: str, lang: str) -> str:
        """A UI name as the app shows it; the source name when untranslated."""
        return self.terms[name].get(lang, name)

    def accepts(self, diagnostic_id: str, values: dict[str, Any]) -> bool:
        """Whether the values carry every field this bundle declares for the diagnostic."""
        fields = self.diagnostics.get(diagnostic_id)
        if fields is None:
            return False
        return all(name in values and _field_ok(kind, values[name]) for name, kind in fields.items())

    def _validate(self) -> None:
        if self.manifest.get("format") != FORMAT:
            raise BundleError(f"unsupported bundle format {self.manifest.get('format')!r}; expected {FORMAT}")
        for name in ("unknown", "which_topic", "manual"):
            self._check_text("manifest", self.manifest["messages"][name], {})
        seen = set()
        for topic in self.topics:
            where = topic["id"]
            if where in seen:
                raise BundleError(f"duplicate topic {where!r}")
            seen.add(where)
            if self.sections and any(s["id"] not in self.sections for s in topic["sources"]):
                raise BundleError(f"{where}: a source names a section that is not in the bundle")
            if not topic.get("examples") or not topic.get("sources"):
                raise BundleError(f"{where}: a topic needs examples and sources")
            if not all(isinstance(words, list) and words for words in topic.get("needs", [])):
                raise BundleError(f"{where}: needs must be lists of words")
            self._check_text(where, topic["title"], {})
            if ("text" in topic) == ("cases" in topic):
                raise BundleError(f"{where}: a topic needs either text or cases")
            if "text" in topic:
                self._check_text(where, topic["text"], {})
                continue
            for case in topic["cases"]:
                when = case["when"]
                fields = self.diagnostics.get(when["diagnostic"])
                if fields is None:
                    raise BundleError(f"{where}: undeclared diagnostic {when['diagnostic']!r}")
                for name, value in when.get("values", {}).items():
                    if not isinstance(fields.get(name), list) or value not in fields[name]:
                        raise BundleError(f"{where}: {name}={value!r} is not a declared choice")
                self._check_text(where, case["text"], fields)
                action = case.get("action")
                if action and fields.get(action["ref"]) != "ref":
                    raise BundleError(f"{where}: action target {action['ref']!r} is not a ref field")
            self._check_text(where, topic["ask"]["text"], {})
            for option in topic["ask"]["options"]:
                self._check_text(where, option["label"], {})
                self._check_text(where, option["text"], {})

    def _check_text(self, where: str, text: dict[str, str], fields: dict) -> None:
        # English is what an app language without a translation falls back to.
        if not isinstance(text, dict) or not text.get("en"):
            raise BundleError(f"{where}: a text needs one version per language, English included")
        for is_term, name in PLACEHOLDER.findall("\n".join(text.values())):
            if is_term and name not in self.terms:
                raise BundleError(f"{where}: unknown UI term {name!r}")
            if not is_term and name not in fields:
                raise BundleError(f"{where}: unknown value {name!r}")


def _field_ok(kind: str | list, value: Any) -> bool:
    return value in kind if isinstance(kind, list) else _FIELD_CHECKS[kind](value)
