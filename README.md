# AppDocent

*Every application deserves a docent.*

AppDocent is a proposed framework for building small, offline assistants that explain how to use an application. The host app provides the current screen and any relevant diagnostics. The assistant uses that context to find a verified explanation and offer a useful next step.

**Status** — Early prototype. A small Python engine answers one demo question from made-up Modan2 diagnostics. It is not connected to Modan2, and no model has been trained.

## Try it

```bash
pip install -e '.[dev]'
pytest
python -m appdocent check examples/modan2/bundle
python -m appdocent eval examples/modan2/bundle examples/modan2/dev_questions.json
```

## First experiment

[Modan2](https://github.com/jikhanjung/Modan2), a desktop application for geometric morphometrics, will be the first host. The pilot asks a single question across several datasets.

> Why can't Modan2 estimate my missing landmarks?

A specimen with a skipped landmark row needs different guidance from a dataset where every specimen lacks the same landmark. The assistant should explain the relevant diagnosis, offer to open the affected specimen when possible, and ask for clarification when the evidence is incomplete.

## What we will measure

- Compare text retrieval with and without application state.
- Test whether a small language model improves answers to Korean and mixed Korean–English questions.
- Measure answer accuracy, response time, and installed size on a CPU-only desktop. The initial target is 30 MB or less for the help bundle, including model weights. ONNX Runtime is measured separately.

## Documentation

- [Modan2 실험 및 개발 계획 (한국어)](docs/Modan2_Embedded_Assistant_Plan.md)
- [App state format (Korean)](docs/state-format.md)
- [Development log (Korean)](devlog/README.md)
- [Current state](HANDOFF.md) and [open items](TODOs.md) (Korean)
- [Contributor and agent instructions](CLAUDE.md) (Korean)
