"""Render docs/api.md from the package's public surface (``__all__``).

The API page is *generated*, like the profile catalog: signatures, dataclass
fields and docstrings are read from the code, so the page cannot drift from
it. Run after changing the public API::

    python examples/api_reference/render_api.py

Writes docs/api.md (repo root assumed two levels up); ``tests/test_docs_sync.py``
fails when the committed page is stale. Pure stdlib. Signatures are rebuilt
from the *source* with ``ast`` (never from evaluated annotations, whose repr
changed across Python versions), and modules that need an optional extra are
read with ``ast`` too — never imported.
"""
import ast
import dataclasses
import inspect
import os
import pkgutil
import re
import sys
from typing import Dict, List

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)

import revenue_model  # noqa: E402
from revenue_model import backtest  # noqa: E402
from revenue_model.backtest import metrics as bt_metrics  # noqa: E402

OUT = os.path.join(ROOT, "docs", "api.md")

_ROLE = re.compile(r":(?:func|meth|class|attr|mod|data):`~?([^`]+)`")

# module prefixes that only repeat the page's own section headers
_PREFIX = re.compile(
    r"\b(?:revenue_model|typing|driver|segment|model|monte_carlo|industry|suggest|"
    r"momentum|evidence|extractor|qesa_adapter|macro_revision|backtest)\.")

_SECTIONS = [
    ("`revenue_model`", list(revenue_model.__all__),
     lambda n: getattr(revenue_model, n)),
    ("`revenue_model.backtest`",
     list(backtest.__all__) + [f.__name__ for f in bt_metrics.ALL_METRICS.values()],
     lambda n: getattr(backtest, n, None) or getattr(bt_metrics, n)),
]

_trees: Dict[str, ast.Module] = {}
_sources: Dict[str, str] = {}


def _source(path: str) -> str:
    if path not in _sources:
        with open(path, encoding="utf-8") as f:
            _sources[path] = f.read()
    return _sources[path]


def _clean(text: str) -> str:
    """Make reST-ish docstring markup read as plain text."""
    text = inspect.cleandoc(text or "")
    text = _ROLE.sub(r"\1", text)
    return text.replace("``", "`")


def _short(text: str) -> str:
    """Source text with the package's own prefixes dropped."""
    return _PREFIX.sub("", text)


def _tree(path: str) -> ast.Module:
    if path not in _trees:
        _trees[path] = ast.parse(_source(path))
    return _trees[path]


def _top_level(path: str, name: str):
    """The module-level def / class / assignment node called ``name``."""
    for node in _tree(path).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) \
                and node.name == name:
            return node
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return node
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) \
                and node.target.id == name:
            return node
    return None


def _source_path(obj) -> str:
    try:
        path = inspect.getsourcefile(obj) or ""
    except TypeError:                                # typing constructs
        path = ""
    return path.replace("\\", "/")


def _own_doc(obj) -> str:
    """The docstring a class/function declares itself — dataclasses get a
    generated signature as __doc__ when they have none, constants inherit
    their type's; neither belongs on the page."""
    if inspect.isclass(obj) and dataclasses.is_dataclass(obj) \
            and (obj.__doc__ or "").startswith(obj.__name__ + "("):
        return ""
    if not (inspect.isclass(obj) or inspect.isfunction(obj)):
        return ""
    return _clean(inspect.getdoc(obj))


def _defining_module(name: str, obj) -> str:
    if inspect.ismodule(obj):
        return obj.__name__
    mod = getattr(obj, "__module__", None)
    if mod and not mod.startswith("typing"):        # Literal aliases live in typing
        return mod
    for m in sorted(sys.modules):
        mod = sys.modules[m]
        path = getattr(mod, "__file__", None)
        if (m.startswith("revenue_model.") and path and name in vars(mod)
                and _top_level(path, name) is not None):
            return m
    return "revenue_model"


def _render_arg(a: ast.arg, default: ast.expr = None) -> str:
    text = a.arg
    if a.annotation is not None:
        text += f": {ast.unparse(a.annotation)}"
    if default is not None:
        text += f" = {ast.unparse(default)}"
    return text


def _render_args(a: ast.arguments) -> str:
    """``(x: int, *args, y: str = '', **kw)`` — built by hand: ``ast.unparse``
    of an ``arguments`` node lost its parentheses in Python 3.14."""
    positional = a.posonlyargs + a.args
    defaults = [None] * (len(positional) - len(a.defaults)) + list(a.defaults)
    parts = [_render_arg(x, d) for x, d in zip(positional, defaults)]
    if a.posonlyargs:
        parts.insert(len(a.posonlyargs), "/")
    if a.vararg is not None:
        parts.append("*" + _render_arg(a.vararg))
    elif a.kwonlyargs:
        parts.append("*")
    parts += [_render_arg(x, d) for x, d in zip(a.kwonlyargs, a.kw_defaults)]
    if a.kwarg is not None:
        parts.append("**" + _render_arg(a.kwarg))
    return "(" + ", ".join(parts) + ")"


def _function_sig(name: str, node: ast.FunctionDef) -> str:
    text = f"{name}{_render_args(node.args)}"
    if node.returns is not None:
        text += f" -> {ast.unparse(node.returns)}"
    return _short(text)


def _class_lines(name: str, obj, node: ast.ClassDef) -> List[str]:
    """``class Name(fields...)`` plus one line per dataclass field, both from
    the class body's own annotation nodes."""
    if not dataclasses.is_dataclass(obj):
        bases = ", ".join(ast.unparse(b) for b in node.bases)
        return [f"class {name}({bases})" if bases else f"class {name}"]
    body = {n.target.id: n for n in node.body
            if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name)}
    params, fields = [], []
    for f in dataclasses.fields(obj):
        n = body.get(f.name)
        typ = _short(ast.unparse(n.annotation)) if n is not None else str(f.type)
        default = ""
        if n is not None and n.value is not None:
            default = " = " + _short(ast.unparse(n.value))
        elif n is None and f.default is not dataclasses.MISSING:
            default = f" = {f.default!r}"
        params.append(f"{f.name}: {typ}{default}")
        fields.append(f"  {f.name}: {typ}{default}")
    return [f"class {name}({', '.join(params)})", *fields]


def _entry(name: str, obj) -> List[str]:
    """One API entry — signature, dataclass fields, docstring — in a text
    block so no docstring markup is ever rendered as broken Markdown."""
    if inspect.ismodule(obj):                        # e.g. backtest.metrics
        return [f"#### `{name}`", "",
                f"Module — its functions are listed below under `{obj.__name__}`.", ""]
    lines: List[str] = [f"#### `{name}`", "", "```text"]
    path = _source_path(obj)
    if not path:                                     # constants carry no source
        mod = sys.modules.get(_defining_module(name, obj))
        path = (getattr(mod, "__file__", "") or "").replace("\\", "/")
    node = _top_level(path, name) if path else None
    if inspect.isclass(obj) and isinstance(node, ast.ClassDef):
        lines += _class_lines(name, obj, node)
    elif inspect.isfunction(obj) and isinstance(node, ast.FunctionDef):
        lines.append(_function_sig(name, node))
    else:
        # constants: verbatim source (the same on every Python); long literals
        # are cut to their first lines with a pointer to the definition
        value = ""
        if node is not None and node.value is not None:
            value = ast.unparse(node.value)
            if len(value) > 100:
                segment = ast.get_source_segment(_source(path), node.value) or value
                rows = segment.split("\n")
                value = "\n".join(rows[:6]) if len(rows) > 12 else segment
                if len(rows) > 12:
                    where = os.path.relpath(path, ROOT).replace(os.sep, "/")     # one separator on every OS
                    value += f"\n    ... ({len(rows)} lines in total, see {where})"
        lines.append(_short(f"{name} = {value}"))
    doc = _own_doc(obj)
    if doc:
        lines += ["", doc]
    lines += ["```", ""]
    return lines


def _module_blurb(path: str) -> str:
    """First line of a module's docstring, read without importing it."""
    doc = ast.get_docstring(_tree(path))
    return _clean(doc.strip().split("\n")[0]) if doc else ""


def render() -> str:
    out: List[str] = [
        "# API reference",
        "",
        "*Generated from `__all__` — run `examples/api_reference/render_api.py`"
        " after changing the public API; the page never drifts from code.*",
        "",
        "Signatures, dataclass fields and docstrings are read from the package"
        " itself. The core (`driver`, `segment`, `model`, `monte_carlo`,"
        " `industry`, `suggest`, `momentum`, `backtest`) is pure stdlib;"
        " everything else sits behind an optional extra.",
        "",
    ]
    covered = set()
    for title, names, get in _SECTIONS:
        out += [f"## {title}", ""]
        by_module: Dict[str, List[str]] = {}
        for name in names:
            obj = get(name)
            by_module.setdefault(_defining_module(name, obj), []).append(name)
        for mod, mod_names in by_module.items():
            covered.add(mod)
            out += [f"### `{mod}`", ""]
            for name in mod_names:
                out += _entry(name, get(name))
    out += ["## Other modules", "",
            "Behind optional extras; not re-exported from the package root.", ""]
    for info in sorted(pkgutil.iter_modules(revenue_model.__path__), key=lambda i: i.name):
        full = f"revenue_model.{info.name}"
        if info.ispkg or full in covered:
            continue
        path = os.path.join(ROOT, "revenue_model", info.name + ".py")
        blurb = _module_blurb(path)
        out.append(f"- **`{full}`**" + (f" — {blurb}" if blurb else ""))
    out.append("")
    return "\n".join(out)


def main() -> None:
    text = render()
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"wrote {OUT} ({len(text.splitlines())} lines)")


if __name__ == "__main__":
    main()
