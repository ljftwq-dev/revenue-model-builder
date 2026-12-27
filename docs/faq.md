# FAQ — the questions this project keeps raising

Short answers, each with the command or the code that shows it. The Python
blocks on this page are executed by the test-suite
(`tests/test_doc_snippets.py`), so they cannot go stale.

## Why is my sMAPE twice (or half) what another tool prints?

Two definitions circulate under the name. This library uses

`|actual − forecast| ÷ ((|actual| + |forecast|) / 2)`,

the one on Wikipedia and in Hyndman & Koehler (2006); it runs from 0 to 200%.
The other drops the `/ 2` and runs from 0 to 100% — exactly half. Until the
2026-12 review the example scripts carried the un-halved variant while the
library had the other, so every headline built on the demos read half the
library's own metric (Gaming "1.0%" was 2.0% by `revenue_model.backtest.metrics.smape`).

```python
from revenue_model.backtest.metrics import smape          # 0–200% scale

def unhalved(a, f):                                       # the 0–100% variant
    return abs(a - f) / (abs(a) + abs(f))

actual, forecast = [100.0, 115.2], [150.0, 18.4]
print(round(100 * smape(actual, forecast), 1),
      round(100 * sum(unhalved(a, f) for a, f in zip(actual, forecast)) / 2, 1))
```

```text
92.5 46.2
```

Every number this project publishes is on the library definition.

## What does a 120% sMAPE mean?

That the scale runs to 200%, not 100%. A forecast of zero against a positive
actual (or the reverse) scores 200%. Data Center's 119.9% comes from
FY2024 ($16.9B extrapolated vs $47.5B actual) and FY2025 ($18.4B vs $115.2B).

## Where do the README's numbers come from?

| The README says | Produced by |
|---|---|
| Gaming 2.0% / Data Center 120% sMAPE | `python examples/nvda_demo/backtest_nvda.py` (prints 2.0% and 119.9%) |
| profile-default hold-out 6.0% sMAPE | `python examples/industry_demo/industry_demo.py` (6.0% and 115.9%) |
| SBUX 0.7% vs 3.6%, META 4.6% vs 6.7%, NVDA Gaming 3.0% vs 10.9% | `examples/profile_validation/data/track_b_results.txt` — the September 2026 record, un-halved sMAPE |
| 244 companies, 8 methods, pooled median sMAPE by fit class | `examples/profile_validation/data/battery_results.csv`, summarised by `analyze_battery.py` |
| warnings 2/2, false alarms 0/4, Monte Carlo P10–P90 coverage | the warning ledger in `data/track_b_results.txt` |
| Holt / ARIMA ~14% sMAPE on ten A-share names | `python examples/backtest_demo/backtest_ten_companies.py` (cached CSVs, no network, ~7 s) |
| 15 CLI subcommands | `python -m revenue_model --help` |

`tests/test_examples.py` runs the first two commands and checks their output
against the READMEs.

## Why does `simulate_segment` / `tornado` raise `KeyError` on my ranges?

`ranges` is keyed by driver **name**. A key that matches no driver used to be
ignored silently — the driver stayed fixed and the result looked like a tight
distribution — so it now raises. `ranges={}` is the explicit "no uncertainty"
request.

```python
from revenue_model import (Driver, Segment, BASE, PENETRATION, SHARE, PRICE,
                           simulate_segment)

seg = Segment("cockpit",
              base=Driver("car sales", BASE, {2025: 24.0}),
              penetration=Driver("DMS pen", PENETRATION, {2025: 0.08}),
              share=Driver("market share", SHARE, {2025: 0.12}),
              price=Driver("ASP", PRICE, {2025: 589.0}))
try:
    simulate_segment(seg, 2025, {"marktet share": (0.10, 0.18)})    # a typo
except KeyError as e:
    print("KeyError:", e)
```

Monte Carlo reads the drivers off the segment, so they must cover the year:
extend them first with `forecast_segment` or the `Driver.extrapolate_*`
methods.

## Why did `forecast_segment` change a year I had filled in by hand?

It no longer does (fixed in the Unreleased entry). Before, a driver that
covered only *some* target years was re-extrapolated over the whole window by
the `trend` default, and the hand value was overwritten. Now the defaults fill
only the years a driver does not cover yet and continue from the latest known
year before each gap:

```python
from revenue_model import (Driver, Segment, BASE, PENETRATION, SHARE, PRICE,
                           forecast_segment)

seg = Segment("stores", industry="retail_store",
              base=Driver("stores", BASE,
                          {2022: 100.0, 2023: 110.0, 2024: 120.0, 2025: 200.0}),
              penetration=Driver("mix", PENETRATION, {2022: 1.0, 2023: 1.0, 2024: 1.0}),
              share=Driver("co-owned", SHARE, {2022: 1.0, 2023: 1.0, 2024: 1.0}),
              price=Driver("sales per store", PRICE, {2022: 1.0, 2023: 1.0, 2024: 1.0}))
fc = forecast_segment(seg, [2025, 2026])
print(fc.base.values[2025], round(fc.base.values[2026], 1))
```

```text
200.0 210.0
```

The hand-filled 2025 survives; 2026 is the store-count trend fitted through
history *and* the hand value.

## Why does a band warning read "last-3y revenue CAGR" against a "5-yr" band?

`benchmark_warnings` reads a 3-year CAGR on purpose — a late breakout must not
be diluted by older years — and compares it with the 5-year Damodaran band.
That is a recency signal, not a like-for-like test, and the warning now says
so. For a like-for-like read when the history is long enough, call
`segment_warnings(seg, history_end=2024, cagr_window=5)`.

Pass `history_end` whenever you call it after `forecast_segment`; otherwise
the forecast years are read as history.

## Can I reproduce the published validation?

- **Track A** (244 companies): `python run_battery.py` in
  `examples/profile_validation/` needs the network (SEC XBRL) and statsmodels
  (~4 min); the stored `battery_results.csv` and `analysis_summary.txt` are
  what `docs/profile-validation.md` quotes.
- **Track B** (six trees): `run_track_b.py` runs offline but **overwrites**
  `data/track_b_results.txt` and `data/track_b_summary.csv` — copy them first.
  On the current engine five of the six trees and the warning ledger reproduce
  bit-for-bit; NFLX differs, because v0.17 changed the `saas_subscription`
  BASE default from `trend` to `net_growth` (the record is kept as published,
  see the reproducibility note in `docs/profile-validation.md`). The scripts
  now print sMAPE on the library scale, twice the stored record.

## Which extras do I need?

| Extra | Pulls in | Weight |
|---|---|---|
| none | nothing — the kernel, Monte Carlo and backtest metrics are stdlib | 0 |
| `excel`, `docx`, `viz` | openpyxl / python-docx + matplotlib | light |
| `backtest` | statsmodels (Holt, ARIMA) | light |
| `pdf` | PyMuPDF | light |
| `portal` | fastapi, uvicorn, python-multipart | light |
| `data`, `scrape`, `webcast`, `asr` | akshare / playwright browsers / yt-dlp / faster-whisper and a model download | heavy |

`python -m revenue_model build`, `simulate` and the README quick-start need
no extra at all.

## Why do my figures differ from another data provider?

Check three things before suspecting either side: the **fiscal-year mapping**
(NVIDIA's FY2025 ends in January 2025, so it overlaps calendar 2024), the
**caliber** (calendarized vs as-reported, segment vs consolidated), and the
**definition** of the ratio. Every `Driver` here carries a `source` and an
A/B/C grade so those differences stay visible; see `docs/design-principles.md`.
