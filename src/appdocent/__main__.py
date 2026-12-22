"""Command line: ``python -m appdocent build|check|ask|eval``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .bundle import BundleError
from .engine import Answer, Docent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="appdocent")
    commands = parser.add_subparsers(dest="command", required=True)

    build = commands.add_parser("build", help="make a help bundle from an app's manual and reviewed topics")
    build.add_argument("app_root", type=Path, help="the app's repository")
    build.add_argument("source", type=Path, help="directory with the reviewed topics")
    target = build.add_mutually_exclusive_group(required=True)
    target.add_argument("--out", type=Path, help="directory to write the bundle to")
    target.add_argument("--check", action="store_true", help="only report problems")
    build.add_argument(
        "--accept", action="store_true", help="record the manual sections as reviewed in their current form"
    )

    check = commands.add_parser("check", help="validate a help bundle")
    check.add_argument("bundle", type=Path)

    ask = commands.add_parser("ask", help="answer one question")
    ask.add_argument("bundle", type=Path)
    ask.add_argument("question")
    ask.add_argument("--state", type=Path, required=True, help="JSON file with the app state")

    evaluate = commands.add_parser("eval", help="score a question set")
    evaluate.add_argument("bundle", type=Path)
    evaluate.add_argument("questions", type=Path, help='JSON: [{"q": question, "expect": [topic or section id, ...]}]')
    args = parser.parse_args(argv)

    try:
        return _COMMANDS[args.command](args)
    except BundleError as error:
        print(error, file=sys.stderr)
        return 1


def _build(args: argparse.Namespace) -> int:
    # Imported here: the build extra is not installed with the app.
    from .build import BuildError, build

    try:
        report = build(args.app_root, args.source, args.out, accept=args.accept)
    except BuildError as error:
        print(error, file=sys.stderr)
        return 1
    for message in report.untranslated:
        print(f"untranslated: {message}", file=sys.stderr)
    print(f"{report.sections} sections, {report.messages} messages, {len(report.untranslated)} untranslated")
    return 0


def _check(args: argparse.Namespace) -> int:
    bundle = Docent.load(args.bundle).bundle
    print(f"ok: {len(bundle.topics)} topics, {len(bundle.sections)} sections")
    return 0


def _ask(args: argparse.Namespace) -> int:
    docent = Docent.load(args.bundle)
    answer = docent.ask(args.question, json.loads(args.state.read_text(encoding="utf-8")))
    print(f"[{answer.kind}] {answer.render()}")
    for block in answer.blocks:
        print("  " * (block.depth + 1) + (f"{block.marker} " if block.marker else "") + block.text)
    for option in answer.options:
        print(f"  ? {option.label}" + (f": {option.text}" if option.text else ""))
    for action in answer.actions:
        print(f"  > {action.id} {action.ref}")
    for source in answer.sources:
        print(f"  * {source}")
    return 0


def _given(answer: Answer) -> list[str]:
    """What the answer leads to, best first."""
    keys = [answer.topic or answer.section] + [o.topic or o.section for o in answer.options]
    return [key for key in keys if key]


def _eval(args: argparse.Namespace) -> int:
    docent = Docent.load(args.bundle)
    state = {"format": 1, "app": docent.bundle.manifest["app"], "ui_lang": "ko"}
    first = listed = wrong = declined = covered = outside = 0
    for entry in json.loads(args.questions.read_text(encoding="utf-8")):
        answer = docent.ask(entry["q"], state)
        given, expect = _given(answer), entry["expect"]
        # Asking which topic was meant is not a wrong answer, but it is not a first hit either.
        led = given[0] if given and (answer.topic or answer.section) else None
        if expect:
            covered += 1
            first += led in expect
            listed += any(key in expect for key in given)
            wrong += led is not None and led not in expect
            ok = led in expect
        else:
            outside += 1
            ok = answer.kind == "unknown"
            declined += ok
        if not ok:
            print(f"  {entry['q']!r} -> {', '.join(given) or answer.kind}")
    print(f"covered: first {first}/{covered}, among options {listed}/{covered}, wrong {wrong}/{covered}")
    print(f"outside: declined {declined}/{outside}")
    return 0


_COMMANDS = {"build": _build, "check": _check, "ask": _ask, "eval": _eval}

if __name__ == "__main__":
    raise SystemExit(main())
