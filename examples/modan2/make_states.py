"""Run Modan2's own checks on made-up data and save the resulting states.

Run with Modan2's environment. HOME must point at a throwaway directory, because
importing Modan2 creates its settings directory there:

    HOME=$(mktemp -d) /home/<user>/venv/Modan2/bin/python examples/modan2/make_states.py ../Modan2

``diagnose`` is also the reference for the adapter that Modan2 will need.
"""

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "tests" / "fixtures" / "modan2_states.json"
DATASET, REVISION = "local:3", 42


def specimen(id_, name, count, dimension=2, gaps=()):
    """An object with ``count`` landmark rows; ``gaps`` holds (row, axis or None)."""
    rows = [[float(i * (d + 1) % 7 + id_ / 10) for d in range(dimension)] for i in range(count)]
    for row, axis in gaps:
        for d in range(dimension) if axis is None else [axis]:
            rows[row][d] = None
    return SimpleNamespace(id=id_, object_name=name, landmark_list=rows)


def ref(obj):
    return f"local:{obj.id}"


def diagnose(model, objects, dimension):
    """The same checks, in the same order, as Modan2's general analysis gate."""
    mismatch = model.find_landmark_count_mismatch(objects)
    if mismatch is not None:
        obj, expected, found = mismatch
        return "landmark_count_mismatch", {
            "object_ref": ref(obj),
            "reference_ref": ref(objects[0]),
            "expected": expected,
            "found": found,
            "direction": "fewer" if found < expected else "more",
        }
    rows = model.find_unimputable_landmarks(objects)
    if rows:
        whole = all(o.landmark_list[r][d] is None for r in rows for o in objects for d in range(dimension))
        return "unimputable_landmarks", {
            "landmarks": [r + 1 for r in rows],
            "coverage": "whole" if whole else "partial",
        }
    unfittable = model.find_unfittable_objects(objects, dimension)
    if unfittable:
        return "unfittable_objects", {
            "object_refs": [ref(o) for o, _ in unfittable],
            "first_object_ref": ref(unfittable[0][0]),
            "recorded": [n for _, n in unfittable],
            "required": dimension,
            "dimension": dimension,
            "offenders": "one" if len(unfittable) == 1 else "many",
        }
    return None


def datasets():
    def full(count=12, dimension=2, **override):
        names = ["A", "B", "C", "D", "E"]
        return [specimen(i + 1, n, count, dimension, **override.get(n, {})) for i, n in enumerate(names)]

    fewer, more = full(), full()
    fewer[1] = specimen(2, "B", 11)
    more[1] = specimen(2, "B", 13)
    short = {"gaps": [(i, None) for i in range(2, 8)]}
    return {
        "fewer_landmarks": (fewer, 2),
        "more_landmarks": (more, 2),
        "missing_everywhere": (full(**{n: {"gaps": [(6, None)]} for n in "ABCDE"}), 2),
        "one_axis_missing_everywhere": (full(**{n: {"gaps": [(6, 1)]} for n in "ABCDE"}), 2),
        "too_few_recorded_3d": (full(8, 3, C=short), 3),
        "too_few_recorded_3d_many": (full(8, 3, C=short, D=short), 3),
        "two_recorded_2d": (full(8, 2, C=short), 2),
        "complete": (full(), 2),
    }


def main():
    modan2 = Path(sys.argv[1]).resolve()
    if os.listdir(Path.home()):
        sys.exit("HOME must be an empty throwaway directory; see the module docstring")
    sys.path.insert(0, str(modan2))
    import MdModel

    commit = subprocess.check_output(["git", "-C", str(modan2), "rev-parse", "HEAD"], text=True).strip()
    pinned = json.loads((HERE / "bundle" / "manifest.json").read_text(encoding="utf-8"))["app_commit"]
    if commit != pinned:
        sys.exit(f"Modan2 is at {commit}, but the bundle was reviewed against {pinned}")

    topics = json.loads((HERE / "bundle" / "topics.json").read_text(encoding="utf-8"))["topics"]
    for source in (s for t in topics for s in t["sources"]):
        lines = (modan2 / source["file"]).read_text(encoding="utf-8").splitlines()
        if not any(a == source["section"] and len(set(b)) == 1 and len(b) >= len(a) for a, b in zip(lines, lines[1:])):
            sys.exit(f"no section {source['section']!r} in {source['file']}")

    cases = {}
    for name, (objects, dimension) in datasets().items():
        found = diagnose(MdModel, objects, dimension)
        state = {
            "format": 1,
            "app": "modan2",
            "ui_lang": "ko",
            "dataset_ref": DATASET,
            "revision": REVISION,
            "diagnostic": found
            and {
                "id": found[0],
                "source": "general_analysis",
                "dataset_ref": DATASET,
                "revision": REVISION,
                "values": found[1],
            },
            "actions": ["open_object"],
        }
        cases[name] = {"names": {ref(o): o.object_name for o in objects}, "state": state}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({"modan2_commit": commit, "cases": cases}, ensure_ascii=False, indent=2)
    OUT.write_text(text + "\n", encoding="utf-8")
    print(f"wrote {len(cases)} states to {OUT}")


if __name__ == "__main__":
    main()
