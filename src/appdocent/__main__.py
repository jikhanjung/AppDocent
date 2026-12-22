"""Command line: ``python -m appdocent check|ask|eval``."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .engine import Docent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="appdocent")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="validate a help bundle")
    check.add_argument("bundle", type=Path)
    ask = commands.add_parser("ask", help="answer one question")
    ask.add_argument("bundle", type=Path)
    ask.add_argument("question")
    ask.add_argument("--state", type=Path, required=True, help="JSON file with the app state")
    evaluate = commands.add_parser("eval", help="count questions matched to the expected topic")
    evaluate.add_argument("bundle", type=Path)
    evaluate.add_argument("questions", type=Path, help='JSON: {set: {topic id or "unknown": [question, ...]}}')
    args = parser.parse_args(argv)

    docent = Docent.load(args.bundle)
    if args.command == "check":
        print(f"ok: {len(docent.bundle.topics)} topics")
        return 0
    if args.command == "eval":
        _evaluate(docent, json.loads(args.questions.read_text(encoding="utf-8")))
        return 0
    answer = docent.ask(args.question, json.loads(args.state.read_text(encoding="utf-8")))
    print(f"[{answer.kind}] {answer.render()}")
    for option in answer.options:
        print(f"  - {option.label}" + (f": {option.text}" if option.text else ""))
    for action in answer.actions:
        print(f"  > {action.id} {action.ref}")
    for source in answer.sources:
        print(f"  * {source['file']}: {source['section']}")
    return 0


def _evaluate(docent: Docent, sets: dict[str, dict[str, list[str]]]) -> None:
    state = {"format": 1, "app": docent.bundle.manifest["app"], "ui_lang": "ko"}
    for name, topics in sets.items():
        totals = {"in scope": [0, 0], "out of scope": [0, 0]}
        for expected, questions in topics.items():
            total = totals["out of scope" if expected == "unknown" else "in scope"]
            for question in questions:
                answer = docent.ask(question, state)
                got = answer.topic or answer.kind
                total[0] += got == expected
                total[1] += 1
                if got != expected:
                    print(f"  {name}: {question!r} -> {got}, expected {expected}")
        print(f"{name}: " + ", ".join(f"{k} {ok}/{n}" for k, (ok, n) in totals.items()))


if __name__ == "__main__":
    raise SystemExit(main())
