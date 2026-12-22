"""Turn an app's manual and reviewed topics into a help bundle.

Needs the ``build`` extra (docutils, polib). The app itself never imports this module.
The result depends only on the inputs: no model calls, no timestamps, no network.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import polib
from docutils import nodes
from docutils.core import publish_doctree
from docutils.parsers.rst import roles

from .bundle import Bundle

SOURCE_LANG = "en"
SETTINGS = {
    "report_level": 5,
    "halt_level": 5,
    "file_insertion_enabled": False,
    "raw_enabled": False,
    "syntax_highlight": "none",
    "_disable_config": True,
}
_ROLE_TARGET = re.compile(r"^(.*?)\s*<([^<>]+)>$", re.DOTALL)
_LABEL = re.compile(r"^\.\. _([^:`]+):\s*\n\s*\n?(?=(\S.*)\n([=\-~^])\3{2,}\s*$)", re.MULTILINE)


class BuildError(RuntimeError):
    """The bundle would be wrong or out of date."""


@dataclass
class Report:
    sections: int = 0
    messages: int = 0
    untranslated: list[str] = field(default_factory=list)


def _squash(text: str) -> str:
    return " ".join(text.split())


class _Manual:
    """Reads one language pair at a time, resolving Sphinx cross-references to text."""

    def __init__(self, root: Path, docs: list[str], lang: str | None, po_pattern: str | None):
        self.docs = {Path(d).stem: (root / d).read_text(encoding="utf-8") for d in docs}
        self.catalog: dict[str, dict[str, str]] = {}
        if lang and po_pattern:
            for stem in self.docs:
                po = polib.pofile(str(root / po_pattern.format(doc=stem)))
                self.catalog[stem] = {_squash(e.msgid): e.msgstr for e in po if e.msgstr and not e.fuzzy}
        self.labels: dict[str, tuple[str, str]] = {}
        for stem, text in self.docs.items():
            for match in _LABEL.finditer(text):
                self.labels[match[1].strip()] = (stem, match[2])
            title = re.search(r"^(\S.*)\n=+\s*$", text, re.MULTILINE)
            if title:
                self.labels[f"doc:{stem}"] = (stem, title[1])
        self.translating = False

    def install_roles(self) -> None:
        def cross_reference(role, rawtext, text, lineno, inliner, options=None, content=None):
            match = _ROLE_TARGET.match(text)
            if match:
                return [nodes.inline(rawtext, match[1])], []
            key = f"doc:{text.strip('/')}" if role == "doc" else text
            stem, title = self.labels.get(key, (None, text))
            if self.translating and stem:
                title = self.catalog.get(stem, {}).get(_squash(title), title)
            return [nodes.inline(rawtext, title)], []

        def plain(role, rawtext, text, lineno, inliner, options=None, content=None):
            return [nodes.literal(rawtext, text)], []

        for name in ("ref", "doc"):
            roles.register_local_role(name, cross_reference)
        for name in ("kbd", "menuselection", "guilabel", "file", "command", "class", "func", "meth", "mod"):
            roles.register_local_role(name, plain)

    def parse(self, text: str) -> nodes.document:
        self.install_roles()
        return publish_doctree(text, settings_overrides=SETTINGS)

    def translate(self, stem: str, raw: str) -> str | None:
        found = self.catalog.get(stem, {}).get(_squash(raw))
        if found is None:
            return None
        self.translating = True
        try:
            # Parse as a line block, so that a leading "1." or "-" stays text.
            tree = self.parse("| " + _squash(found))
        finally:
            self.translating = False
        return _plain(tree)


def _slug(title: str) -> str:
    # Not docutils' make_id: it drops leading digits, so "2D Viewer" and "3D Viewer" collide.
    return re.sub(r"\W+", "-", title.lower()).strip("-")


def _plain(node: nodes.Node) -> str:
    """Visible text. A reference docutils cannot resolve keeps its name, not its markup."""
    parts = []
    for text in node.findall(nodes.Text):
        value = text.astext()
        if isinstance(text.parent, nodes.problematic):
            value = re.sub(r"`([^`<]*?)\s*(?:<[^>]*>)?`_{0,2}", r"\1", value)
        if not isinstance(text.parent, nodes.system_message) and not _inside(text, nodes.system_message):
            parts.append(value)
    return _squash("".join(parts))


def _inside(node: nodes.Node, kind: type) -> bool:
    while node.parent is not None:
        node = node.parent
        if isinstance(node, kind):
            return True
    return False


class _SectionReader:
    def __init__(self, manual: _Manual, stem: str, lang: str | None, report: Report):
        self.manual, self.stem, self.lang, self.report = manual, stem, lang, report

    def texts(self, node: nodes.Node) -> dict[str, str]:
        result = {SOURCE_LANG: _plain(node)}
        if self.lang and result[SOURCE_LANG]:
            self.report.messages += 1
            translated = self.manual.translate(self.stem, node.rawsource)
            if translated is None:
                self.report.untranslated.append(f"{self.stem}: {result[SOURCE_LANG]}")
            else:
                result[self.lang] = translated
        return result

    def blocks(self, node: nodes.Node, depth: int = 0, marker: str | None = None) -> list[dict]:
        out: list[dict] = []

        def add(kind: str, text: dict[str, str]) -> None:
            nonlocal marker
            if text[SOURCE_LANG]:
                block = {"kind": kind, "text": text}
                if depth:
                    block["depth"] = depth
                if marker:
                    block["marker"] = marker
                    marker = None
                out.append(block)

        for child in node.children:
            if isinstance(child, nodes.section):
                continue
            if isinstance(child, nodes.paragraph):
                add("text", self.texts(child))
            elif isinstance(child, nodes.literal_block):
                add("code", {SOURCE_LANG: child.astext()})
            elif isinstance(child, nodes.bullet_list | nodes.enumerated_list):
                start = child.get("start", 1)
                for number, item in enumerate(child.children, start):
                    bullet = f"{number}." if isinstance(child, nodes.enumerated_list) else "-"
                    out += self.blocks(item, depth + 1, bullet)
            elif isinstance(child, nodes.definition_list):
                for item in child.children:
                    for part in item.children:
                        if isinstance(part, nodes.term):
                            add("term", self.texts(part))
                        elif isinstance(part, nodes.definition):
                            out += self.blocks(part, depth + 1)
            elif isinstance(child, nodes.table):
                for row in child.findall(nodes.row):
                    cells = [[self.texts(p) for p in entry.findall(nodes.paragraph)] for entry in row.children]
                    langs = [SOURCE_LANG] + ([self.lang] if self.lang else [])
                    add(
                        "row",
                        {lg: " | ".join(" ".join(p.get(lg, p[SOURCE_LANG]) for p in c) for c in cells) for lg in langs},
                    )
            elif isinstance(child, nodes.Admonition):
                kind = child.tagname
                out += [b | {"note": kind} for b in self.blocks(child, depth)]
            elif isinstance(child, nodes.block_quote | nodes.line_block):
                out += self.blocks(child, depth + 1)
        return out


def read_sections(root: Path, docs: list[str], lang: str | None, po_pattern: str | None) -> tuple[list[dict], Report]:
    """Every heading that has text of its own, with the headings above it as its path."""
    manual, report = _Manual(root, docs, lang, po_pattern), Report()
    sections: list[dict] = []
    for doc in docs:
        stem = Path(doc).stem
        reader = _SectionReader(manual, stem, lang, report)
        tree = manual.parse(manual.docs[stem])

        def visit(node, ids, titles, doc=doc, stem=stem, reader=reader):
            title_node = node.next_node(nodes.title, descend=True)
            title = reader.texts(title_node)
            path = [*titles, title]
            here = [*ids, _slug(title[SOURCE_LANG])] if ids else [stem]
            blocks = reader.blocks(node)
            if blocks:
                sections.append({"id": "/".join(here), "file": doc, "path": path, "blocks": blocks})
            for child in node.children:
                if isinstance(child, nodes.section):
                    visit(child, here, path)

        # docutils promotes a lone top heading to the document title.
        visit(tree, [], [])
    seen: set[str] = set()
    for section in sections:
        if section["id"] in seen:
            raise BuildError(f"two sections share the id {section['id']!r}")
        seen.add(section["id"])
        section["sha"] = _sha(json.dumps([_source_only(b) for b in section["blocks"]], ensure_ascii=False))
    report.sections = len(sections)
    return sections, report


def _source_only(block: dict) -> dict:
    return block | {"text": block["text"][SOURCE_LANG]}


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def stale_sources(topics: list[dict], sections: list[dict]) -> list[str]:
    """Topic sources whose manual section is gone or no longer what was reviewed."""
    current = {s["id"]: s["sha"] for s in sections}
    problems = []
    for topic in topics:
        for source in topic["sources"]:
            sha = current.get(source["id"])
            if sha is None:
                problems.append(f"{topic['id']}: no section {source['id']!r}")
            elif sha != source.get("sha"):
                problems.append(f"{topic['id']}: section {source['id']!r} changed since it was reviewed")
    return problems


def build(app_root: Path, source: Path, out: Path | None, accept: bool = False) -> Report:
    """Write the bundle to ``out``, or only check it when ``out`` is None."""
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    manual = manifest.pop("manual")
    sections, report = read_sections(app_root, manual["docs"], manual.get("lang"), manual.get("po"))

    topics = json.loads((source / "topics.json").read_text(encoding="utf-8"))
    if accept:
        current = {s["id"]: s["sha"] for s in sections}
        for entry in (e for t in topics["topics"] for e in t["sources"]):
            if entry["id"] in current:
                entry["sha"] = current[entry["id"]]
        (source / "topics.json").write_text(_dump(topics), encoding="utf-8")
    problems = stale_sources(topics["topics"], sections)
    if problems:
        raise BuildError("\n".join(problems))

    files = {
        "topics.json": _dump(topics),
        "sections.jsonl": "".join(json.dumps(s, ensure_ascii=False) + "\n" for s in sections),
    }
    for name in ("terms.json", "synonyms.json"):
        files[name] = _dump(json.loads((source / name).read_text(encoding="utf-8")))
    manifest["app_commit"] = _commit(app_root)
    manifest["files"] = {name: hashlib.sha256(text.encode("utf-8")).hexdigest() for name, text in files.items()}
    Bundle(
        manifest, topics["topics"], topics["diagnostics"], json.loads(files["terms.json"]),
        json.loads(files["synonyms.json"]), sections,
    )  # fmt: skip
    if out is not None:
        out.mkdir(parents=True, exist_ok=True)
        for name, text in {**files, "manifest.json": _dump(manifest)}.items():
            (out / name).write_text(text, encoding="utf-8", newline="\n")
    return report


def _dump(data) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def _commit(root: Path) -> str | None:
    result = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None
