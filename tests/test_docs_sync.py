"""Docs that restate facts about the code are checked against the code.

The READMEs and the docs landing page quote the CLI surface and the extras by
hand; both rotted once (4 of 15 subcommands listed, a long-stale test count).
These tests make the hand-written restatement fail loudly when it drifts.
"""
import importlib.util
import re
from pathlib import Path

import pytest

from revenue_model.__main__ import build_parser

ROOT = Path(__file__).resolve().parents[1]

_CLI_MENTION = "`python -m revenue_model --help`"


def _subcommand_names():
    for action in build_parser()._actions:
        choices = getattr(action, "choices", None)
        if isinstance(choices, dict) and "build" in choices:
            return set(choices)
    raise AssertionError("subcommand parser not found")


def _extras():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    section = text.split("[project.optional-dependencies]", 1)[1]
    section = section.split("\n[", 1)[0]
    return set(re.findall(r"^(\w+)\s*=", section, flags=re.M))


def _cli_paragraphs(text):
    """Every paragraph (blank line / closing fence bounded) citing the CLI."""
    out, start = [], 0
    while True:
        i = text.find(_CLI_MENTION, start)
        if i < 0:
            return out
        out.append(re.split(r"\n\s*\n|```", text[i:], maxsplit=1)[0])
        start = i + len(_CLI_MENTION)


@pytest.mark.parametrize("doc", ["README.md", "README-zh.md", "docs/index.md"])
def test_cli_subcommands_match_parser(doc):
    text = (ROOT / doc).read_text(encoding="utf-8")
    cmds = _subcommand_names()
    paragraphs = _cli_paragraphs(text)
    assert paragraphs, f"{doc} no longer mentions the CLI entry point"
    full_listings = 0
    for para in paragraphs:
        counts = re.findall(r"(\d+)\s+(?:subcommands|个子命令)", para)
        assert counts, para
        assert all(int(c) == len(cmds) for c in counts), (doc, para, len(cmds))
        listed = {t for t in re.findall(r"`([^`]+)`", para) if t in cmds}
        full_listings += listed == cmds
    assert full_listings, f"{doc}: no paragraph lists every subcommand {sorted(cmds)}"
    # older brace-list style, if it ever comes back, must stay a subset too
    for group in re.findall(r"python -m revenue_model \{([^}]*)\}", text):
        listed = {t.strip() for t in group.split(",")}
        assert listed <= cmds, (doc, sorted(listed - cmds))


@pytest.mark.parametrize("doc", ["README.md", "README-zh.md"])
def test_readme_install_lines_name_real_extras(doc):
    text = (ROOT / doc).read_text(encoding="utf-8")
    extras = _extras()
    assert extras, "pyproject.toml: no optional-dependencies found"
    named = set()
    for group in re.findall(r"revenue-model-builder\[([\w,]+)\]", text):
        named.update(group.split(","))
    assert named, f"{doc}: no extras install line found"
    assert named <= extras, sorted(named - extras)


def _extra_requirements(name):
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    section = text.split("[project.optional-dependencies]", 1)[1].split("\n[", 1)[0]
    match = re.search(rf"^{name}\s*=\s*\[(.*?)\]", section, flags=re.M | re.S)
    assert match, f"extra [{name}] not found"
    return match.group(1)


def test_portal_extra_carries_fastapi_form_dependencies():
    """FastAPI refuses to build the app (file-upload route) without
    python-multipart: the extra that pulls fastapi in must pull it too."""
    reqs = _extra_requirements("portal")
    assert "fastapi" in reqs
    assert "python-multipart" in reqs


def test_docs_index_links_every_nav_page():
    """The landing page used to link three of the site's pages; every page in
    ``mkdocs.yml``'s nav must be reachable from it."""
    nav = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    targets = re.findall(r":\s*(\S+\.md)\s*$", nav, flags=re.M)
    index = (ROOT / "docs" / "index.md").read_text(encoding="utf-8")
    missing = [t for t in targets if t != "index.md" and f"]({t})" not in index]
    assert len(targets) > 1 and not missing, missing


def test_api_reference_is_up_to_date():
    """docs/api.md is generated from ``__all__`` — regenerate it with
    ``python examples/api_reference/render_api.py`` after changing the API.
    It is source-derived, so the page is the same on every Python version."""
    spec = importlib.util.spec_from_file_location(
        "render_api", ROOT / "examples" / "api_reference" / "render_api.py")
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    page = (ROOT / "docs" / "api.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    assert page == generator.render()
    assert not re.search(r"(?<![\w/])[A-Za-z]:[\\/]|site-packages|/home/", page)  # no machine paths
    assert page.count("\n#### `") >= 80
