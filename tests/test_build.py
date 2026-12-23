"""Building a bundle from a small manual, and answering from it."""

import json

import pytest

pytest.importorskip("docutils")
pytest.importorskip("polib")

from appdocent import Bundle, BundleError, Docent
from appdocent.__main__ import main
from appdocent.build import BuildError, build, read_sections

MANUAL = """\
Guide
=====

.. contents::

Viewers
-------

.. _flat-viewer:

2D Viewer
~~~~~~~~~

Press **Zoom In** or use :kbd:`Ctrl++` to enlarge the picture:

1. Open the object
2. Turn the wheel

   - slowly

.. note::
   See :ref:`flat-viewer` and :ref:`the other one <solid-viewer>`.

.. code-block:: python

   zoom(2)

.. _solid-viewer:

3D Viewer
~~~~~~~~~

Drag to rotate the model.

===== =======
Key   Action
===== =======
R     Rotate
===== =======

Backup
------

Copy the folder to keep a backup.
"""
KOREAN = {
    "Guide": "안내서",
    "Viewers": "뷰어",
    "2D Viewer": "2D 뷰어",
    "Press **Zoom In** or use :kbd:`Ctrl++` to enlarge the picture:": "**확대** 를 누르거나 :kbd:`Ctrl++` 로 그림을 키웁니다:",
    "Open the object": "객체를 엽니다",
    "Turn the wheel": "휠을 돌립니다",
    "See :ref:`flat-viewer` and :ref:`the other one <solid-viewer>`.": ":ref:`flat-viewer` 와 :ref:`다른 것 <solid-viewer>` 을 보세요.",
    "Backup": "백업",
}
SECTION = "guide/viewers/2d-viewer"
STATE = {"format": 1, "app": "demo", "ui_lang": "ko", "dataset_ref": "x", "revision": 1}


@pytest.fixture
def app(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/guide.rst").write_text(MANUAL, encoding="utf-8")
    entries = "".join(
        f"msgid {json.dumps(k)}\nmsgstr {json.dumps(v, ensure_ascii=False)}\n\n" for k, v in KOREAN.items()
    )
    header = 'msgid ""\nmsgstr "Content-Type: text/plain; charset=utf-8\\n"\n\n'
    (tmp_path / "docs/guide.po").write_text(header + entries, encoding="utf-8")
    source = tmp_path / "source"
    source.mkdir()
    files = {
        "manifest.json": {
            "format": 1,
            "app": "demo",
            "manual": {"docs": ["docs/guide.rst"], "lang": "ko", "po": "docs/{doc}.po"},
            "messages": {name: {"en": name} for name in ("unknown", "which_topic", "manual")},
        },
        "topics.json": {
            "diagnostics": {},
            "topics": [
                {
                    "id": "wheel",
                    "title": {"en": "Wheel"},
                    "examples": ["휠이 안 돌아가"],
                    "sources": [{"id": SECTION}],
                    "text": {"en": "Wheel answer"},
                }
            ],
        },
        "terms.json": {},
        "synonyms.json": {"zoom": ["확대", "키우", "zoom"]},
    }
    for name, data in files.items():
        (source / name).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return tmp_path


@pytest.fixture
def bundle(app):
    build(app, app / "source", app / "out", accept=True)
    return app / "out"


def test_sections_keep_structure_and_pair_languages(app):
    sections, report = read_sections(app, ["docs/guide.rst"], "ko", "docs/{doc}.po")
    assert [s["id"] for s in sections] == [SECTION, "guide/viewers/3d-viewer", "guide/backup"]
    blocks = sections[0]["blocks"]
    assert blocks[0]["text"] == {
        "en": "Press Zoom In or use Ctrl++ to enlarge the picture:",
        "ko": "확대 를 누르거나 Ctrl++ 로 그림을 키웁니다:",
    }
    assert [(b.get("marker"), b.get("depth", 0)) for b in blocks[1:4]] == [("1.", 1), ("2.", 1), ("-", 2)]
    assert blocks[4]["note"] == "note"
    assert blocks[4]["text"] == {"en": "See 2D Viewer and the other one.", "ko": "2D 뷰어 와 다른 것 을 보세요."}
    assert blocks[5] == {"kind": "code", "text": {"en": "zoom(2)"}}
    assert [b["text"]["en"] for b in sections[1]["blocks"]] == [
        "Drag to rotate the model.",
        "Key | Action",
        "R | Rotate",
    ]
    assert "guide: slowly" in report.untranslated
    assert "guide: Open the object" not in report.untranslated


def test_same_input_gives_the_same_bundle(app, bundle):
    build(app, app / "source", app / "again")
    assert {p.name: p.read_bytes() for p in bundle.iterdir()} == {
        p.name: p.read_bytes() for p in (app / "again").iterdir()
    }


def test_a_changed_manual_section_needs_review_again(app, bundle, capsys):
    path = app / "docs/guide.rst"
    path.write_text(path.read_text(encoding="utf-8").replace("Turn the wheel", "Press the wheel"), encoding="utf-8")
    with pytest.raises(BuildError, match="changed since it was reviewed"):
        build(app, app / "source", None)
    assert main(["build", str(app), str(app / "source"), "--check"]) == 1
    assert "wheel" in capsys.readouterr().err
    build(app, app / "source", None, accept=True)
    build(app, app / "source", None)


def test_a_change_elsewhere_does_not(app, bundle):
    path = app / "docs/guide.rst"
    path.write_text(path.read_text(encoding="utf-8").replace("Copy the folder", "Zip the folder"), encoding="utf-8")
    build(app, app / "source", None)


def test_manual_answer_quotes_the_section_in_the_app_language(bundle):
    answer = Docent.load(bundle).ask("2D 뷰어에서 확대하려면?", STATE)
    assert (answer.kind, answer.section, answer.sources) == ("manual", SECTION, (SECTION,))
    assert answer.blocks[0].text.startswith("확대 를 누르거나")
    # Not translated yet: shown in the manual's own language rather than dropped.
    assert answer.blocks[3].text == "slowly"
    assert not answer.actions


def test_topic_comes_before_the_manual(bundle):
    assert Docent.load(bundle).ask("휠이 안 돌아가요", STATE).topic == "wheel"


def test_section_title_shows_where_it_is(bundle):
    assert Docent.load(bundle).section_title(SECTION, "ko") == "안내서 > 뷰어 > 2D 뷰어"


def test_damaged_bundle_is_rejected(bundle):
    with (bundle / "sections.jsonl").open("a", encoding="utf-8") as f:
        f.write("\n")
    with pytest.raises(BundleError, match="damaged"):
        Bundle.load(bundle)
