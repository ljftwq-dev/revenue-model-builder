"""The offline demos run, and the README's headline numbers are what they print.

The README's sMAPE figures are produced by two example scripts. Those once
carried a private, un-halved sMAPE, so the README read half the library's own
metric without anyone noticing. This module runs the offline demos and checks
the printed figures against the READMEs, and checks the generated profile
catalog against a fresh render, so neither can drift from the code again.

Demos that write files next to themselves (the Luxun xlsx, the chart PNG),
need a key or the network are not run here.
"""
import importlib.util
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _run(*rel):
    env = dict(os.environ, PYTHONUTF8="1")
    proc = subprocess.run([sys.executable, "-X", "utf8",
                           os.path.join(ROOT, *rel)], cwd=ROOT, env=env,
                          capture_output=True, text=True, encoding="utf-8",
                          timeout=180)
    assert proc.returncode == 0, f"{rel} failed\n{proc.stderr[-1500:]}"
    return proc.stdout


def _readme(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def _smapes(output):
    return [float(x) for x in re.findall(r"^\s+sMAPE: ([\d.]+)%", output, flags=re.M)]


def test_nvda_demos_run_offline():
    _run("examples", "nvda_demo", "build_model.py")          # historical build
    out = _run("examples", "nvda_demo", "backtest_nvda.py")   # hold-out
    assert "sMAPE = revenue_model.backtest.metrics.smape" in out   # names its metric


def test_readme_headline_is_what_the_nvda_backtest_prints():
    gaming, data_center = _smapes(_run("examples", "nvda_demo", "backtest_nvda.py"))
    assert gaming < data_center
    for doc in ("README.md", "README-zh.md"):
        text = _readme(doc)
        assert f"{gaming:.1f}%" in text, (doc, gaming)
        assert f"{data_center:.0f}%" in text, (doc, data_center)


def test_readme_profile_default_number_is_what_the_industry_demo_prints():
    gaming, data_center = _smapes(_run("examples", "industry_demo", "industry_demo.py"))
    assert gaming < data_center
    for doc in ("README.md", "README-zh.md"):
        assert f"{gaming:.1f}% sMAPE" in _readme(doc) or \
            f"sMAPE {gaming:.1f}%" in _readme(doc), doc


def test_profile_catalog_is_up_to_date():
    spec = importlib.util.spec_from_file_location(
        "render_catalog",
        os.path.join(ROOT, "examples", "profile_catalog", "render_catalog.py"))
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    with open(os.path.join(ROOT, "docs", "profile-catalog.md"), encoding="utf-8") as f:
        page = f.read().replace("\r\n", "\n")
    assert page == generator.render()
