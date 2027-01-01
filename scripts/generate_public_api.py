"""Regenerate or check the additive public API index against the installed package."""

from __future__ import annotations

import argparse
import dataclasses
import enum
import importlib
from importlib.metadata import version
import inspect
import json
from pathlib import Path
import tomllib

from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "docs/public-api.json"
NOTES = ROOT / "docs/public-api-notes.json"
EMPTY = inspect.Parameter.empty


def annotation(value):
    if value is EMPTY:
        return None
    if isinstance(value, str):
        return value
    return inspect.formatannotation(value)


def default_text(value):
    if value is EMPTY:
        return None
    if isinstance(value, enum.Enum):
        return f"{type(value).__name__}.{value.name}"
    return repr(value)


def signature_data(obj):
    sig = inspect.signature(obj)
    # For Pydantic constructor fields, use the class's original declarations
    # to avoid dependency/Python-version differences in resolved typing reprs.
    declared = inspect.get_annotations(obj, eval_str=False) if inspect.isclass(obj) and issubclass(obj, BaseModel) else {}
    params = []
    parts = []
    positional_only = sum(p.kind == p.POSITIONAL_ONLY for p in sig.parameters.values())
    star = False
    for i, p in enumerate(sig.parameters.values(), 1):
        if p.kind == p.KEYWORD_ONLY and not star:
            parts.append("*")
            star = True
        prefix = "*" if p.kind == p.VAR_POSITIONAL else "**" if p.kind == p.VAR_KEYWORD else ""
        if p.kind == p.VAR_POSITIONAL:
            star = True
        a, d = annotation(declared.get(p.name, p.annotation)), default_text(p.default)
        params.append({"name": p.name, "kind": p.kind.name, "annotation": a,
                       "default": d, "required": p.default is EMPTY and not prefix})
        parts.append(prefix + p.name + (f": {a}" if a is not None else "") +
                     (f" = {d}" if d is not None else ""))
        if i == positional_only:
            parts.append("/")
    ret = annotation(sig.return_annotation)
    display = "(" + ", ".join(parts) + ")" + (f" -> {ret}" if ret else "")
    return {"signature": display, "parameters": params, "return_annotation": ret}


def describe(module, name, notes, package_dir):
    obj = getattr(module, name)
    if name == "ArrayLike" and module.__name__ == "sdmodeler.queueing":
        details = {"kind": "type_alias", "implementation": "../queueing/_inputs.py",
                   "alias": str(obj), "signature": None, "parameters": None,
                   "return_annotation": None}
    else:
        implementation = "../" + Path(inspect.getsourcefile(obj)).resolve().relative_to(package_dir).as_posix()
        if inspect.isclass(obj) and issubclass(obj, enum.Enum):
            details = {"kind": "enum", "enum_values": {k: v.value for k, v in obj.__members__.items()},
                       "signature": None, "parameters": None, "return_annotation": None}
        elif inspect.isclass(obj) and issubclass(obj, BaseException):
            details = {"kind": "exception", "signature": None, "parameters": None,
                       "return_annotation": None, "base_classes": [b.__name__ for b in obj.__bases__]}
        else:
            kind = ("configuration" if inspect.isclass(obj) and issubclass(obj, BaseModel)
                    else "dataclass" if dataclasses.is_dataclass(obj)
                    else "function" if inspect.isfunction(obj) else "class")
            details = {"kind": kind, **signature_data(obj)}
        details["implementation"] = implementation
    return {**details, **notes}


def generate():
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    notes = json.loads(NOTES.read_text(encoding="utf-8"))
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    if version("sdmodeler") != project["version"]:
        raise ValueError("Install the checkout version of sdmodeler before generating the index")
    package = importlib.import_module("sdmodeler")
    package_dir = Path(package.__file__).resolve().parent
    index["package_version"] = project["version"]
    index["python_requires"] = project["requires-python"]
    for entry in index["modules"]:
        module = importlib.import_module(entry["module"])
        exports = list(module.__all__)
        if len(exports) != len(set(exports)):
            raise ValueError(f"Duplicate export in {module.__name__}")
        if set(exports) != set(notes[module.__name__]):
            raise ValueError(f"Scientific notes must match exports in {module.__name__}")
        entry["exports"] = exports
        entry["symbols"] = {name: describe(module, name, notes[module.__name__][name], package_dir)
                            for name in exports}
    if set(notes) != {entry["module"] for entry in index["modules"]}:
        raise ValueError("Notes must cover exactly the indexed namespaces")
    return index


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if the committed index is stale")
    args = parser.parse_args()
    expected = generate()
    if args.check:
        if json.loads(INDEX.read_text(encoding="utf-8")) != expected:
            parser.exit(1, "Public API index is stale; review and run scripts/generate_public_api.py\n")
        print("Public API index matches source-derived metadata and curated notes.")
    else:
        INDEX.write_text(json.dumps(expected, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
