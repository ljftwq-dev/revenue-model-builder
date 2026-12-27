# revenue-model-builder

A **bottom-up revenue forecasting framework** — turn a driver tree
(`market_base × penetration × share × price`) into an **auditable** revenue
model that aligns to reported totals via a structural residual line. Core
engine has **zero third-party dependencies** (pure Python stdlib), including
the Monte Carlo + sensitivity layer.

:material-github: [Source on GitHub](https://github.com/ljftwq-dev/revenue-model-builder)
&nbsp;·&nbsp; :material-package-variant: `pip install revenue-model-builder`

---

## Why

Most open-source finance tooling covers **trading / backtesting**
(zipline, backtrader, QuantLib) or **DCF valuation**. **Driver-based revenue
forecasting** — decomposing revenue into `base × penetration × share × price`,
what sell-side analysts and PE associates actually do — has almost no
open-source presence. This project is a minimal, runnable encoding of that
workflow, with the math enforced in code rather than left to a prompt.

## Core idea

```
segment_revenue = market_base × penetration × share × price
total_revenue   = Σ(segments) + residual          # residual absorbs un-modeled biz
```

The design encodes five hard-won modeling rules — a **structural residual**
that absorbs un-modeled business, **A/B/C data grading** for traceability,
**incremental** (not growth-rate) penetration forecasts, a **certainty
pyramid** for prioritizing forecast inputs, and a **history-first** workflow.

## Quick start

```python
from revenue_model import Driver, Segment, RevenueModel, BASE, PENETRATION, SHARE, PRICE

seg = Segment(
    name="cockpit-domestic",
    base=Driver("China passenger car sales", BASE, {2022: 22.0, 2023: 23.0},
                level="A", unit="million units", source="CAAM"),
    penetration=Driver("DMS penetration", PENETRATION, {2022: 0.04, 2023: 0.06},
                       level="B", unit="fraction", source="research institute"),
    share=Driver("market share", SHARE, {2022: 0.10, 2023: 0.12},
                 level="C", unit="fraction", source="estimate"),
    price=Driver("ASP", PRICE, {2022: 600, 2023: 620},
                 level="C", unit="yuan", source="benchmark"),
)
model = RevenueModel("DemoCo", [seg], total_revenue={2022: 110.0, 2023: 215.0})

for r in model.validate_all():
    print(r.year, f"segments={r.segment_sum:.1f}", f"residual={r.residual:.1f}", r.warnings)
```

!!! tip "CLI"
    Once installed: `python -m revenue_model --help` lists the 15 subcommands — the model commands (`build`, `simulate`, `excel`, `docx`, `extract`), the market adapters (`tushare`, `sec`, `akshare`) and the information layer (`tenq`, `matrix`, `cards`, `chain`, `news`, `webcast`, `portal`).

## Documentation

- :material-api: **[API Reference](api.md)** — every public class, function and constant, generated from the code
- :material-frequently-asked-questions: **[FAQ](faq.md)** — the sMAPE scale, where the README's numbers come from, the `KeyError` on a mistyped range, and more
- :material-scale-balance: **[Design Principles](design-principles.md)** — the five hard-won modeling rules (residual, ABC grading, incremental penetration, certainty pyramid, history-first)
- :material-chart-line: **[Industry Fit Analysis](industry-fit-analysis.md)** — where driver trees work and where they break (the NVDA natural experiment)
- :material-book-open-variant: **[Profile Catalog](profile-catalog.md)** — the 10 industry profiles, generated from the registry
- :material-test-tube: **[Profile Validation (results)](profile-validation.md)** · [proposal](proposal-profile-validation.md) — the pre-registered 244-company out-of-sample test
- :material-newspaper-variant-outline: **[News-Impact Validation](news-impact-validation.md)** — do 8-K events predict revenue? (a published null)
- :material-robot-outline: **[Auto-Pipeline Cookbook](auto-pipeline.md)** · [proposal](proposal-auto-pipeline.md) — one call from raw segment data to a report
- :material-file-document-outline: **[Segment Extraction Proposal](proposal-segment-extraction.md)** — annual-report → segment skeleton pipeline
- :material-layers-outline: **[Information-Layer Proposal](proposal-information-layer.md)** — evidence cards and gates
- :material-lightbulb-outline: **[Research Notes — Revenue Factor](research-notes-revenue-factor.md)**
- :material-chart-timeline-variant: **Design plans** — [Stochastic Revenue (v0.2→v0.3)](plans/2026-07-28-stochastic-revenue-design.md) · [Information-Layer Codification (v0.21b)](plans/2026-09-13-information-layer-codification-design.md)

## Uncertainty

Turn point forecasts into **distributions** and find out **which assumption
matters most** — pure stdlib, no numpy. Monte Carlo reads the drivers off the
segment, so extend them first (industry defaults here), then hand it the
honest low/high band per driver *name*:

```python
from revenue_model import forecast_segment, simulate_segment, tornado

seg.industry = "consumer_electronics"                # tag → default extrapolations
fc = forecast_segment(seg, [2024, 2025])             # drivers extended (C-grade)
mc = simulate_segment(fc, 2024, {"market share": (0.10, 0.18)}, n=20000, seed=0)
print(mc.median, mc.percentiles["p5"], mc.percentiles["p95"])
for item in tornado(fc, 2024, {"market share": (0.10, 0.18)}):
    print(item.driver, item.swing)                   # revenue impact, ranked
```

`simulate_model(model, year, ranges, ...)` does the same for the sum over
segments; a key that matches no driver raises `KeyError` instead of being
ignored.

## Backtesting

How accurate is the forecast, really? The `backtest` extra runs **honest
out-of-sample** evaluation — seven methods (Naive / Linear / CAGR / Damped /
DecelCAGR / Holt / ARIMA), pure-stdlib metrics (`sMAPE` as the headline:
`|actual − forecast| ÷ mean(|actual|, |forecast|)`, 0–200% scale, robust
across company sizes), and real A-share data via the `data` extra (akshare,
CSV-cached). Across ten companies spanning six growth regimes, the adaptive
methods of the original five-method battery (Holt / ARIMA) win all ten at
~14% sMAPE.

The finding sharpens the framework's positioning: on revenue **totals**,
statistics wins — but the **driver decomposition** uniquely *locates structure*
(which segment rides a trend vs a one-off event like Luxun's 2025 Leoni
acquisition, invisible to any aggregate method). See
[`examples/backtest_demo/`](https://github.com/ljftwq-dev/revenue-model-builder/tree/main/examples/backtest_demo).

---

*Research / education tool, not investment advice. See
[DISCLAIMER](https://github.com/ljftwq-dev/revenue-model-builder/blob/main/DISCLAIMER.md).*
