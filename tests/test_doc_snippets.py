"""Every Python code block in the living docs actually runs.

Three snippets were broken when this test was written (a Monte Carlo call for
a year the drivers did not cover, a lookup of a segment the quickstart never
creates, an API that never shipped). Pages are discovered, not listed: every
``docs/*.md`` with a ````python`` block plus both READMEs. Each page's blocks
run in order in one fresh interpreter with the repo root as cwd — so they
must stay offline — and a ````text`` block placed right after a ````python``
block is the expected stdout, compared verbatim.

``docs/plans/`` are dated design records, not documentation of the shipped
API, and are left out on purpose.
"""
import os
import re
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
FENCE = re.compile(r"^```(\w*)\n(.*?)^```", re.S | re.M)


def _text(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def _blocks(path):
    return [(m.group(1), m.group(2)) for m in FENCE.finditer(_text(*path.split("/")))]


PAGES = ["README.md", "README-zh.md"] + [
    f"docs/{name}" for name in sorted(os.listdir(DOCS))
    if name.endswith(".md") and "```python" in _text("docs", name)
]


@pytest.mark.parametrize("page", PAGES)
def test_python_blocks_run(page):
    blocks = _blocks(page)
    code = "\n\n".join(f"# ---- block {i}\n{body}"
                       for i, (lang, body) in enumerate(blocks, 1) if lang == "python")
    env = dict(os.environ, PYTHONUTF8="1")
    proc = subprocess.run([sys.executable, "-X", "utf8", "-c", code], cwd=ROOT, env=env,
                          capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert proc.returncode == 0, f"{page}: a python block raised\n{proc.stderr[-1500:]}"
    # a ```text block directly after a ```python block = expected stdout
    for (lang, _body), (next_lang, next_body) in zip(blocks, blocks[1:]):
        if lang == "python" and next_lang == "text":
            assert proc.stdout.strip() == next_body.strip(), (
                f"{page}: the shown output no longer matches what the code prints")
