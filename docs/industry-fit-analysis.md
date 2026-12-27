# Industry-Fit Analysis — Where Driver Trees Work, and Where They Break

> The flagship methodology document. The NVIDIA demo proves the thesis on real
> U.S. equity data; this document generalizes it into a practitioner's framework
> for *when* a driver tree is the right tool, when it isn't, and what to do
> instead.
>
> **Executable since v0.16**: the matrix below is now code —
> `revenue_model.industry` ships 10 mechanism profiles (fit classes, per-driver
> forecast defaults, industry checks, and the weak-fit scenario redirect). See
> [`examples/industry_demo/`](../examples/industry_demo/).
>
> 中文要点见文末 **中文摘要** 小节。

Most revenue-forecasting tools sell you on accuracy. This one sells you on
**where it is accurate, and just as importantly, where it isn't**. The honest
answer turns out to be more useful than a confident wrong one.

The central claim, proven two ways below:

> **A driver tree's accuracy is a property of the *industry's growth mechanism*,
> not of the formula.** It is excellent where growth continues its history, and
> structurally unreliable where a regime shift breaks that history — and no
> amount of trend-fitting closes the second gap, because the future is simply
> not in the training data.

---

## 1. The core claim

Driver-based (bottom-up) forecasting decomposes revenue into a product of
measurable factors:

```
segment_revenue = market_base × penetration × share × price
```

The method is internally sound — *if* each factor is independently forecastable
from its own history. That "if" does all the work. It holds cleanly for mature,
trend-driven industries and breaks for event-driven ones. The mistake is to
treat the method as universally right or universally wrong; it is neither. It is
**conditional**, and the condition is whether the industry's growth mechanism is
trend-extrapolatable.

Two natural experiments, one per market, make this unmistakable.

---

## 2. Industry-fit matrix

| Fit | Growth mechanism | Examples | Driver tree verdict |
|---|---|---|---|
| **Strong** | Secular trend — factors continue their history | Consumer electronics, semiconductors, auto parts, branded pharma | Use it; back-test will be tight |
| **Adapt** | Structured but different math | SaaS (`MAU × ARPU`), Ads (`traffic × eCPM`), Subscriptions (`churn × ARPU`) | Use the *form*, swap the factors |
| **Weak / avoid** | Event- or cycle-driven | Commodities (steel, shipping), Financials (balance-sheet driven), Resources (reserve-constrained), **regime-shift tech** | Point-forecast will fail; jump to scenarios |

The bottom row is not a condemnation — it is a redirect. For those industries the
honest move is not a more clever trend, it is the scenario framework in §4.

---

## 3. NVIDIA: one company, two verdicts

The NVIDIA demo (`examples/nvda_demo/`) is the strongest possible test, because
it removes every confounder: **the same company, the same fiscal years, the same
driver tree, the same engine, the same extrapolation rule.** The only thing that
differs between the two segments is the industry's growth mechanism.

Trained on FY2019-FY2023, hold-out FY2024-FY2025 (the AI breakout)
(`python examples/nvda_demo/backtest_nvda.py`; sMAPE = |actual − forecast| ÷
mean(|actual|, |forecast|), the library's `revenue_model.backtest.metrics.smape`
on its 0–200% scale):

| Segment | Industry type | Hold-out sMAPE | FY2025 error |
|---|---|---|---|
| **Gaming** | mature, trend | **2.0%** | +4% |
| **Data Center** | AI regime shift | **119.9%** | **−84%** (actual \$115B vs forecast \$18B) |

A 60× error gap on the *same formula*. Gaming is a trend market — GPU shipments,
attach rates, and ASPs all continue their history, so the tree lands within 4%.
Data Center is a paradigm shift — the post-ChatGPT acceleration is not in any
pre-2024 trend, so extrapolation under-predicts by 6×.

This mirrors the earlier Luxun (立讯精密) result from v0.5.0: the consumer
electronics driver tree at a **−0.1%** hold-out error vs automotive at **−51%**
(Leoni acquisition; signed errors from experiment 1 of
`examples/backtest_demo/backtest_luxun.py`, not sMAPE). One
A-share industrial, one U.S. mega-cap — the pattern holds across markets.

> **Insight:** when the same method gives 2% on one segment and 120% on another
> of the *same company*, the variable is unambiguous. It is the segment, not the
> model. Blaming the model here would be like blaming a thermometer for a fever.

---

## 4. What to do when growth is event-driven

Point forecasting from history is the wrong tool under a regime shift. Replace
it with **uncertainty management** — five techniques, ordered from cheapest to
richest. `revenue-model-builder` supports the first directly and the third by
API.

**1. Scenario analysis.** Stop asking "what is the number?" and ask "what range
could it take, and what triggers each branch?" Build Bear / Base / Bull with
explicit trigger conditions. The demo's close-out does exactly this: a wide
Monte Carlo over honestly-uncertain Data Center drivers produces a distribution
whose Bull tail (P90) captures the actual FY2024-FY2025 breakout — the point
forecast collapsed, the scenario band framed the truth.

```python
from revenue_model import (Driver, Segment, BASE, PENETRATION, SHARE, PRICE,
                           simulate_segment, scenarios)

seg = Segment("AI accelerators",
              base=Driver("accelerator shipments", BASE, {2025: 3.0}),
              penetration=Driver("penetration", PENETRATION, {2025: 1.0}),
              share=Driver("share", SHARE, {2025: 0.85}),
              price=Driver("GPU ASP", PRICE, {2025: 15000.0}))
driver_ranges = {"accelerator shipments": (3.0, 12.0),   # honest C-grade
                 "share": (0.78, 0.95), "GPU ASP": (9000, 22000)}
mc = simulate_segment(seg, 2025, driver_ranges, n=5000, seed=0)
bear, base, bull = scenarios(mc)   # P10, median, P90 — straight from the distribution
```

*(The runnable demo — Data Center, FY2024–25 — is
`python examples/nvda_demo/backtest_nvda.py`.)*

**2. Leading-indicator monitoring.** Track the *drivers of the drivers* — the
upstream signals (capex commitments, order books, capacity announcements) that
telegraph a regime shift before it hits revenue. Pair with change-point
detection or Bayesian structural time series.

**3. S-curves / Bass diffusion.** When adoption follows a saturation path, a
logistic or Bass model beats a blind trend. The library ships
`Driver(...).fit_trend(...).extrapolate(...)` with a `logistic` option precisely
for S-curve adoption; use a prior industry's curve (e.g. cloud build-out) as a
template for the next one (AI accelerators).

**4. Causal / counterfactual reasoning.** Model the *mechanism* — the chain from
trigger to revenue — rather than fitting the historical pattern. "If hyperscaler
capex rises 40%, accelerator shipments rise X" is a causal claim you can stress
test, not a coefficient you extrapolate.

**5. Bayesian updating.** Under genuine uncertainty, start with an expert prior
and update it as the event unfolds. The first two quarters of a breakout are
worth more than five years of pre-breakout history; Bayesian updating lets the
model *learn* the shift instead of denying it.

> **Rule:** under a regime shift, point prediction is a category error. Switch
> to scenarios (bound it), leading indicators (anticipate it), S-curves (shape
> it), causal models (explain it), or Bayesian updating (learn it). The honest
> framework picks the right one instead of hiding behind a trend line.

---

## 5. Why revenue-model-builder chooses honesty

Most forecasting codebases report a number and a confidence interval and stop.
This one treats uncertainty as a first-class citizen, in four concrete ways:

- **ABC data grading** — every driver value carries a credibility tag (A =
  official filing, B = third-party industry data, C = estimate). A reviewer sees
  at a glance which columns are facts and which are guesses. The NVIDIA demo's
  Data Center drivers are *almost all C-grade* — and that is reflected openly in
  `data/sources.md`, not hidden.
- **A structural residual line** — penetration is never back-solved to force the
  segments to tie to the total. The gap stays visible, so the model never lies
  about its own completeness.
- **A certainty pyramid** — forecast inputs are ranked by how knowable they are,
  and the most certain inputs drive the forecast, not the most convenient ones.
- **Back-testing that exposes limits** — the library's own hold-out tests
  *publish* where it fails (2% on Gaming, 120% on Data Center), instead of only
  reporting where it succeeds.

The payoff is not pessimism. It is that a user of the model never gets
ambushed: they know exactly where to trust it and where to override it.

---

## 6. A practitioner's decision guide

```
Is the industry's growth a continuation of history?
│
├─ YES (mature, trend-driven) ─────► driver tree, point-forecast, back-test to confirm
│                                     (consumer electronics, semis, auto parts, pharma)
│
├─ STRUCTURED but different math ──► driver tree with swapped factors
│                                     (SaaS: MAU×ARPU, Ads: traffic×eCPM)
│
└─ NO (event / cycle / regime) ────► scenarios + leading indicators
                                      (commodities, financials, AI-inflection tech)
```

Three practical rules of thumb:

1. **Back-test before you trust.** If a one-year hold-out gives >50% sMAPE across
   methods (0–200% scale), the industry is telling you it is not
   trend-extrapolatable. Listen.
2. **Grade your inputs.** A model is only as honest as its weakest-tagged column.
   If everything is C-grade, the wide scenario band is the deliverable, not the
   point forecast.
3. **Report the boundary, not just the center.** A forecast that says "Base \$18B,
   Bull \$115B, and here is why they differ" is more useful than one that says
   "\$18B" with a false sense of precision.

---

## 6a. Why financials are weak-fit: the sell-side teaching consensus

Classifying banks and insurers as *weak-fit for driver trees* is not this
project's invention — it codifies what sell-side teaching has converged on.

- **The teaching lineage**: the standard FIG (financial institutions group)
  modeling courses — Mergers & Inquisitions / Breaking Into Wall Street
  ("banks are modeled differently: balance-sheet-first, not
  revenue-first"), and edbodmer's FIG materials — all teach the same
  decomposition: model *loans/deposits and the interest-earning asset
  stack* first, drive NIM spreads off the **forward policy-rate curve**,
  and build revenue as NII + fees. Units × price × market-share trees are
  structurally the wrong shape: the "price" (net yield) is a policy
  variable, not a company-controlled lever, and the balance sheet is a
  credit-cycle variable, not a trend.
- **The engine independently re-derived it (Track B, FY2025 test)**: on a
  hand-built JPM net-interest-income tree the engine warned, *before the
  test year opened*, to "anchor the yield to the forward policy-rate curve
  and treat balance-sheet growth as a credit-cycle variable, not a trend."
  The point forecast then missed by +43% (yield mean-reverted toward its
  long-run target — structurally wrong for a rate-path asset) while the
  wide-band Monte Carlo placed the actual $95.4B at P46. The redirect was
  the forecast ([full protocol](profile-validation.md) §3).
- **The Chinese-perspective note**: A-share bank research uses the same
  two-wheel decomposition — 规模（生息资产扩张）× 息差（NIM，由 LPR 与
  存款利率传导决定）— with 非息收入（中收）as the third line. 息差 here
  is even more explicitly a policy variable (LPR repricing schedules),
  reinforcing the classification: the honest model anchors the spread to
  the rate path and runs scenarios, exactly the weak-fit redirect.

---

## 6b. From thresholds to citations (v0.18)

The profile checks above encode analyst heuristics — "ARPU compounding
above 10%/yr is rare", "ad load above 30% hits the UX cap". True, but
*unsourced*: the reader has to trust the authors. v0.18 anchors the
growth-side checks in Aswath Damodaran's free industry dataset (January 2026
update, trailing data through 2025Q3, ~96 US industries): each of the nine
mechanism profiles carries a `Benchmark` quartile band per metric — the
cluster's revenue 5y CAGR and the analyst-expected next-2y growth — with the
industry list, firm count, vintage, and data grade (B: annual hand update)
stored inside the band.

`benchmark_warnings()` then reads softly:

> last-3y revenue CAGR **+50%/yr** sits ABOVE the industry band
> **10%–11%/yr** (P50 10%; cluster: Semiconductor, Semiconductor Equip
> (97 firms); 5-yr revenue CAGR band, 2026-01, grade B) — beating the
> industry needs a story (share gains, pricing power, a new segment); carry it
> into the driver tree explicitly, don't let the trend imply it.

The read is deliberately a *3-year* CAGR — a late breakout must not be
diluted by older years — set against a *5-year* band, so it is a recency
signal rather than a like-for-like test; the warning names both horizons.
`benchmark_warnings(..., cagr_window=5)` gives the like-for-like read when
the history is long enough.

In-band → silence; out-of-band → one line per side, citation inside the
text; the heuristic checks stay as the backstop layer for profiles and
metrics without external benchmarks (`regime_shift_tech` is deliberately
unanchored — an AI inflection has no industry history to appeal to).

The bands cannot rot: `python -m revenue_model.damodaran_adapter verify`
re-fetches the free dataset (stdlib-only, 30-day disk cache), re-computes
every cluster band, and diffs it against the shipped literals — exit 0 on
match, drift lines plus upstream-vs-shipped vintage on mismatch. Verified
live against the January 2026 update: 96 industries parsed, all 18 bands
match. Run it each January when Damodaran refreshes.

---

## The differentiator

The market is saturated with projects that advertise accuracy. Almost none use a
real, recognizable company to honestly demonstrate **the boundary of their own
method** — where it is sharp (Gaming, 2%) and where it goes dull (Data Center,
120%), and what to do in the dull region. That honesty is the product. A model
that admits "I don't know, but here is the range and the trigger" beats one that
prints a confident number and is wrong by 6×.

---

## 中文摘要

- **核心论点**：driver tree（自下而上收入分解）的准确性取决于**行业增长机制是否可趋势外推**，而非公式本身。趋势延续型行业（消费电子/半导体）极准，事件驱动型（AI 爆发/收购/周期）结构性失效——而任何趋势拟合都无法弥补后者，因为未来不在训练数据里。
- **NVDA 实证**：同一公司、同一公式、同一年份——Gaming sMAPE **2.0%**（趋势准），Data Center sMAPE **120%**（AI 爆发崩，真实 \$115B vs 预测 \$18B；sMAPE 取库内定义 |实际−预测| ÷ mean(|实际|,|预测|)，0–200% 刻度）。60 倍差距，变量只有行业。
- **行业适配性**：契合（趋势型）/ 改造（SaaS·MAU×ARPU、广告·流量×eCPM）/ 不契合（周期品、金融、资源、范式跳变科技）。金融归不契合档有卖方教学共识背书（M&I/BIWS/edbodmer 的 FIG 体系：资产负债表优先、息差锚政策利率曲线）——v0.16.1 验证实验中 JPM 树的引擎警告与 MC 覆盖独立复现了该共识。
- **事件驱动怎么办**：点预测注定错，改用 5 招——情景分析（Bear/Base/Bull + 触发条件）、领先指标监测、S 曲线/Bass 扩散、因果推理、贝叶斯更新。
- **为什么 rmb 选择诚实**：ABC 数据分级 + 结构性 residual + certainty pyramid + 回测主动暴露局限——把不确定性当一等公民，让用户永远不被模型"突袭"。
- **差异化**：市面上几乎没有用真实美股案例诚实论证 driver tree 边界的方法论。多数项目只吹"多准"，rmb 敢说"哪里准、哪里崩、崩了怎么办"——这才是有用的。
