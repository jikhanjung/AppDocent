"""The state an app passes with a question. See docs/state-format.md."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

FORMAT = 1


class StateError(ValueError):
    """The app passed a state that does not follow the format."""


@dataclass(frozen=True)
class Diagnostic:
    id: str
    source: str
    dataset_ref: str
    revision: int
    values: dict[str, Any]


@dataclass(frozen=True)
class State:
    app: str
    ui_lang: str
    dataset_ref: str | None = None
    revision: int | None = None
    diagnostic: Diagnostic | None = None
    actions: tuple[str, ...] = field(default=())

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> State:
        if not isinstance(data, dict):
            raise StateError("state must be an object")
        if data.get("format") != FORMAT:
            raise StateError(f"unsupported state format {data.get('format')!r}; expected {FORMAT}")
        diagnostic = data.get("diagnostic")
        return cls(
            app=_get(data, "app", str),
            ui_lang=_get(data, "ui_lang", str),
            dataset_ref=_get(data, "dataset_ref", str, optional=True),
            revision=_get(data, "revision", int, optional=True),
            diagnostic=None if diagnostic is None else _diagnostic(diagnostic),
            actions=tuple(_get(data, "actions", list, optional=True) or ()),
        )

    def current_diagnostic(self) -> Diagnostic | None:
        """The diagnostic, unless the data changed after it was recorded."""
        d = self.diagnostic
        if d is None or d.dataset_ref != self.dataset_ref or d.revision != self.revision:
            return None
        return d


def _diagnostic(data: Any) -> Diagnostic:
    if not isinstance(data, dict):
        raise StateError("diagnostic must be an object")
    return Diagnostic(
        id=_get(data, "id", str),
        source=_get(data, "source", str),
        dataset_ref=_get(data, "dataset_ref", str),
        revision=_get(data, "revision", int),
        values=_get(data, "values", dict),
    )


def _get(data: dict[str, Any], key: str, kind: type, optional: bool = False) -> Any:
    value = data.get(key)
    if value is None and optional:
        return None
    if not isinstance(value, kind) or isinstance(value, bool):
        raise StateError(f"{key!r} must be {kind.__name__}, got {value!r}")
    return value
