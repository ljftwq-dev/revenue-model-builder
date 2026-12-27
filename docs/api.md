# API reference

*Generated from `__all__` — run `examples/api_reference/render_api.py` after changing the public API; the page never drifts from code.*

Signatures, dataclass fields and docstrings are read from the package itself. The core (`driver`, `segment`, `model`, `monte_carlo`, `industry`, `suggest`, `momentum`, `backtest`) is pure stdlib; everything else sits behind an optional extra.

## `revenue_model`

### `revenue_model.driver`

#### `Driver`

```text
class Driver(name: str, kind: DriverKind, values: Dict[int, float], level: DataLevel = LEVEL_C, unit: str = '', source: str = '', source_url: str = '')
  name: str
  kind: DriverKind
  values: Dict[int, float]
  level: DataLevel = LEVEL_C
  unit: str = ''
  source: str = ''
  source_url: str = ''
```

#### `BASE`

```text
BASE = 'base'
```

#### `PENETRATION`

```text
PENETRATION = 'penetration'
```

#### `SHARE`

```text
SHARE = 'share'
```

#### `PRICE`

```text
PRICE = 'price'
```

#### `LEVEL_A`

```text
LEVEL_A = 'A'
```

#### `LEVEL_B`

```text
LEVEL_B = 'B'
```

#### `LEVEL_C`

```text
LEVEL_C = 'C'
```

#### `DriverKind`

```text
DriverKind = Literal['base', 'penetration', 'share', 'price']
```

#### `DataLevel`

```text
DataLevel = Literal['A', 'B', 'C']
```

### `revenue_model.segment`

#### `Segment`

```text
class Segment(name: str, base: Driver, penetration: Driver, share: Driver, price: Driver, reported_revenue: Dict[int, float] = field(default_factory=dict), industry: str = '')
  name: str
  base: Driver
  penetration: Driver
  share: Driver
  price: Driver
  reported_revenue: Dict[int, float] = field(default_factory=dict)
  industry: str = ''
```

#### `implied_driver`

```text
implied_driver(segment: Segment, year: int, target_revenue: float, solve_kind: DriverKind) -> float

Given `target_revenue` and the other three drivers, solve for the driver
of `solve_kind`. An analyst's calibration tool: anchor the three drivers
you have data for, then align the fourth to a known revenue figure (e.g. the
segment revenue reported in the annual report).

Example: you know market base, penetration, and share from industry data,
plus the reported segment revenue -> the implied unit price.

.. caution::
    Avoid `solve_kind=PENETRATION`. Back-solving penetration to force the
    model to tie out is exactly the trap design Principle 1 warns against:
    the distorted value then poisons the forecast. Prefer solving PRICE or
    BASE — the ones you can anchor to external data.

Raises `ValueError` when any of the other three drivers is zero in
`year`: the product is zero, so no finite value ties to the target.
```

### `revenue_model.model`

#### `RevenueModel`

```text
class RevenueModel(company: str, segments: List[Segment], total_revenue: Dict[int, float])
  company: str
  segments: List[Segment]
  total_revenue: Dict[int, float]
```

#### `YearResult`

```text
class YearResult(year: int, segment_revenues: Dict[str, float], segment_sum: float, total_revenue: float, residual: float, residual_ratio: float, warnings: List[str])
  year: int
  segment_revenues: Dict[str, float]
  segment_sum: float
  total_revenue: float
  residual: float
  residual_ratio: float
  warnings: List[str]
```

### `revenue_model.monte_carlo`

#### `MCResult`

```text
class MCResult(year: int, n: int, mean: float, median: float, stdev: float, percentiles: Dict[str, float], samples: List[float] = field(default_factory=list, repr=False))
  year: int
  n: int
  mean: float
  median: float
  stdev: float
  percentiles: Dict[str, float]
  samples: List[float] = field(default_factory=list, repr=False)

Summary of a Monte Carlo revenue distribution (million yuan).
```

#### `SensitivityItem`

```text
class SensitivityItem(segment: str, driver: str, low_revenue: float, base_revenue: float, high_revenue: float, swing: float)
  segment: str
  driver: str
  low_revenue: float
  base_revenue: float
  high_revenue: float
  swing: float

One row of a tornado chart: swing in revenue when one driver moves.
```

#### `Scenario`

```text
class Scenario(name: str, revenue: float, percentile: float)
  name: str
  revenue: float
  percentile: float

One of Bear / Base / Bull, derived from a Monte Carlo distribution.
```

#### `simulate_segment`

```text
simulate_segment(segment: Segment, year: int, ranges: Dict[str, Range], n: int = 10000, *, seed: int = 0) -> MCResult

Monte Carlo for one segment's revenue in one year.

`ranges` maps `driver.name -> (low, high)`; each named driver is sampled
uniformly from its interval, the rest stay at their point value. Returns the
distribution of `base × penetration × share × price` (million yuan).

Driver names are expected to be unique within the segment (Segment already
enforces this). A key that matches no driver raises `KeyError` (a typo
would otherwise leave that driver fixed without a word). `ranges={}`
yields the deterministic point value (`stdev == 0`) by design.
```

#### `simulate_model`

```text
simulate_model(model: RevenueModel, year: int, ranges: Dict[str, Range], n: int = 10000, *, seed: int = 0) -> MCResult

Monte Carlo for total *modeled* revenue (Σ segments) in one year.

This is the sum of segment revenues — it does **not** include the residual
line, because the residual is anchored to the reported total (a hard input,
not uncertain). Use this to quantify how driver uncertainty propagates to
the modeled portion of the business.

`ranges` keys must name a driver of at least one segment (`KeyError`
otherwise); a name shared by several segments perturbs it in each of them.
```

#### `tornado`

```text
tornado(segment: Segment, year: int, ranges: Dict[str, Range]) -> List[SensitivityItem]

One-at-a-time sensitivity for a segment in a year.

`ranges` maps `driver.name -> (low, high)` absolute bounds — *each
driver's own uncertainty band*, not a uniform percentage. This is essential
for a multiplicative model: perturbing every factor by the same ±% yields
identical swings (revenue scales 1:1 with any factor), so a tornado is only
meaningful when bands reflect each driver's real uncertainty — typically
narrow for A-grade hard data, wide for C-grade estimates.

For each driver, revenue is recomputed at its low and high while the others
stay at base, and results are ranked by swing descending — the classic
tornado-chart ordering. Penetration/share highs are clipped to 1.0; drivers
absent from `ranges` are skipped, but a key that matches no driver raises
`KeyError`. Fully deterministic.

`base_revenue` is the driver *product* for the year, the same caliber
as `low_revenue` / `high_revenue`. A reported anchor for the year is
ignored: an anchor makes Segment.revenue return the reported
figure, but moving a driver can only move the product underneath it, so
the swings are always measured around the product.
```

#### `scenarios`

```text
scenarios(mc: MCResult, *, bear_p: float = 0.1, bull_p: float = 0.9) -> List[Scenario]

Derive Bear / Base / Bull from a Monte Carlo revenue distribution.

A free byproduct of the distribution: Bear = P(bear_p), Base = median,
Bull = P(bull_p). This avoids hand-setting three parameter sets — the
scenarios fall straight out of the uncertainty you already modeled in
simulate_segment / simulate_model.

Default bands P10 / median / P90; tighten or widen via `bear_p` / `bull_p`.
```

### `revenue_model.extractor`

#### `DRIVER_TYPES`

```text
DRIVER_TYPES = {
    "hardware_product": "market base (unit sales) × penetration × share × ASP",
    "software_subscription": "customer / install base × penetration × share × per-unit fee (ARPU)",
    "service_project": "capacity / person-days × utilization × price",
    "advertising": "traffic (DAU × time) × ad_load × share × eCPM",
    "financial_interest": "interest-earning assets × yield",
    "retail_store": "store count × sales per store",
}
```

#### `build_prompt`

```text
build_prompt(text: str) -> List[Dict[str, str]]

Build the chat messages for the LLM from the annual-report text.
```

#### `parse_segments`

```text
parse_segments(content: str) -> Dict

Parse the LLM's JSON content and run the share-sum sanity check.

Adds `_share_sum` and `_aligned` (True if shares sum to ~1.0) to the
returned dict. Raises `json.JSONDecodeError` if the content isn't JSON.
```

#### `extract_segments`

```text
extract_segments(text: str, *, api_key: Optional[str] = None, base_url: str = 'https://open.bigmodel.cn/api/paas/v4', model: str = 'glm-4-plus', llm: Optional[Callable[[List[Dict[str, str]]], str]] = None, timeout: int = 120) -> Dict

Extract a segment skeleton from annual-report text.

Either pass `api_key` (load via your secrets manager; never hardcode) for
a real LLM call, or pass `llm` (a `messages -> content` callable) for
testing/offline. Returns the parsed, sanity-checked schema dict.
```

#### `alignment_check`

```text
alignment_check(parsed: Dict, total_revenue_key: str = 'total_revenue') -> Dict[str, float]

Verify Σ(segments.revenue) + unmodeled.revenue ≈ reported total.

Returns a small report dict. This is the empirical check that the
structural residual (Principle 1) holds on the extracted data.
```

### `revenue_model.qesa_adapter`

#### `QesaStore`

```text
class QesaStore

Read-only accessor for a QESA database (SQLite or MySQL).
```

#### `QesaStoreError`

```text
class QesaStoreError(RuntimeError)

Raised when the QESA store is missing or unreadable.
```

### `revenue_model.macro_revision`

#### `MacroBinding`

```text
class MacroBinding(series_id: str, label: str, channel: str, target: str, elasticity: float, lag_quarters: int, window_years: int = 1, note: str = '')
  series_id: str
  label: str
  channel: str
  target: str
  elasticity: float
  lag_quarters: int
  window_years: int = 1
  note: str = ''

How one upstream QESA series maps onto one revenue driver.

Fields
------
series_id : QESA series (e.g. 'PCOPPUSDM' LME copper, 'DEXCHUS' CNY/USD).
label : human name for memos ('LME铜', '人民币汇率').
channel : 'demand' (volume driver up with upstream), 'cost' (pass-through
    into unit price), or 'fx' (translation into reporting currency).
target : driver *name* the revision applies to (must match the model).
elasticity : pp of target-driver growth per +1pp upstream YoY. Sign
    matters: copper +1pp -> manufacturer unit price +0.08pp (pass-through);
    CNY/USD +1% (depreciation) -> exporter CNY revenue up.
lag_quarters : transmission lag estimated in the QESA study (1-4).
window_years : how many forecast years the revision spreads over
    (default 1 — the shock decays within the year it lands).
note : free-text evidence for the memo (study, beta, sample).
```

#### `RevisionSuggestion`

```text
class RevisionSuggestion(binding: MacroBinding, shock_date: str, shock_yoy: float, shock_delta_pp: float, implied_pp: float, evidence: str = '')
  binding: MacroBinding
  shock_date: str
  shock_yoy: float
  shock_delta_pp: float
  implied_pp: float
  evidence: str = ''

A concrete revision candidate for one binding (shock already read).
```

#### `suggest_revisions`

```text
suggest_revisions(bindings: Sequence[MacroBinding], store: QesaStore, min_shock_pp: float = 1.0, lookback_obs: int = 3) -> List[RevisionSuggestion]

Scan recent upstream moves and emit one suggestion per triggered binding.

A binding triggers when the latest observation's *change in YoY*
(`shock_delta_pp`) clears `min_shock_pp` in absolute value — a jump in
the growth rate, not merely a high level. `lookback_obs` observations
are scanned so a shock one period old is still caught.
```

#### `apply_revision`

```text
apply_revision(driver: Driver, suggestion: RevisionSuggestion, years: List[int]) -> Driver

Apply a suggestion to `driver` over `years` (forecast years).

The implied pp is spread over `binding.window_years` as a constant
annual increment to the driver's hold-forward path (relative to the last
historical value). Mirrors the extrapolation discipline: the returned
Driver is C-grade and its source carries the full evidence chain.
```

### `revenue_model.industry`

#### `ExtrapolationSpec`

```text
class ExtrapolationSpec(method: str, params: Dict = field(default_factory=dict))
  method: str
  params: Dict = field(default_factory=dict)

Default extrapolation recipe for one driver kind in one industry.

`method` ∈ {incremental, logistic, trend, mean_revert, erosion, growth,
hold}; `params` are passed to the corresponding `Driver.extrapolate_*`
method. String params are resolved relative to the driver's history:
`"last"` → last known year; `"1.3*last"` → 1.3 × last known value.
```

#### `IndustryProfile`

```text
class IndustryProfile(key: str, label_en: str, label_zh: str, fit: str, fit_note: str, defaults: Dict[DriverKind, ExtrapolationSpec], checks: Tuple[str, ...] = (), advice: str = '', benchmarks: Tuple[Benchmark, ...] = ())
  key: str
  label_en: str
  label_zh: str
  fit: str
  fit_note: str
  defaults: Dict[DriverKind, ExtrapolationSpec]
  checks: Tuple[str, ...] = ()
  advice: str = ''
  benchmarks: Tuple[Benchmark, ...] = ()

One industry's forecasting defaults, checks, and fit verdict.
```

#### `Benchmark`

```text
class Benchmark(metric: str, p25: float, p50: float, p75: float, unit: str = 'fraction', source: str = '', vintage: str = '', grade: str = 'B', note: str = '')
  metric: str
  p25: float
  p50: float
  p75: float
  unit: str = 'fraction'
  source: str = ''
  vintage: str = ''
  grade: str = 'B'
  note: str = ''

One sourced industry benchmark band for a growth-related metric.

`p25`/`p50`/`p75` are the quartile band of the metric across the
profile's reference industry cluster (the exact industries are listed in
`note`), in annualized fraction units (0.08 = 8%/yr). Per-industry
values behind the band are cluster *averages* of firm-level CAGRs, so the
band describes cross-industry spread, not firm-level dispersion.

`grade` follows the package's A/B/C data grading: Damodaran's dataset is
hand-updated once a year from filings (grade B), not live exchange data.
```

#### `INDUSTRY_PROFILES`

```text
INDUSTRY_PROFILES = {
    "consumer_electronics": IndustryProfile(
        key="consumer_electronics",
        label_en="Consumer electronics / hardware",
        label_zh="消费电子 / 硬件",
        fit="strong",
    ... (249 lines in total, see revenue_model/py)
```

#### `resolve_industry`

```text
resolve_industry(name: str) -> IndustryProfile

Mechanism key, GICS code/name, or Chinese alias → IndustryProfile.

Raises KeyError with the full catalog on unknown input (health care and
real estate intentionally unmapped — no mechanism profile fits them yet).
```

#### `list_profiles`

```text
list_profiles() -> List[Tuple[str, str, str]]

[(key, fit, label_en)] for discovery and CLI help.
```

#### `forecast_segment`

```text
forecast_segment(seg: Segment, years: List[int], *, profile: Optional[IndustryProfile] = None) -> Segment

Extend a segment's drivers using industry-default extrapolations.

Soft defaults (v0.16 design rule): every driver already extended by hand —
or extended here — stays overridable; call the `Driver.extrapolate_*`
methods yourself on the returned segment to override any factor. Only
years a driver does not cover yet are added; history and hand-filled
target years are never touched (the defaults continue from them).
Profile resolution order: explicit `profile=` → the segment's
`industry` tag → ValueError.
```

#### `check_segment`

```text
check_segment(seg: Segment, *, profile: Optional[IndustryProfile] = None) -> List[str]

Run the segment's industry checks against its *historical* drivers.
```

#### `benchmark_warnings`

```text
benchmark_warnings(seg: Segment, *, profile: Optional[IndustryProfile] = None, history_end: Optional[int] = None, cagr_window: int = _DEFAULT_CAGR_WINDOW) -> List[str]

Citation-based checks: segment revenue growth vs the profile's sourced
bands (v0.18 step 3).

Soft by design: inside the band → silence; outside → one line per side
with the numbers and the citation, never a hard block. Heuristic checks
(`check_segment`) stay as the backstop layer; profiles without
benchmarks (`regime_shift_tech`) return [] — their heuristic checks
remain the only layer.

`history_end` marks the history/forecast boundary (the last history
year). Years beyond it are treated as forecast and only compared against
the expected-growth band; history years only against the historical band.
Default: treat every known year as history (no forecast comparison) —
pass the boundary explicitly when you call this after
`forecast_segment`.

`cagr_window` is how many history years back the revenue CAGR reaches.
The default (3) weighs recent years on purpose, so it is *not* a
like-for-like read against the 5-yr band — the warning names both
horizons. Pass `5` for a like-for-like comparison (needs the history).
```

#### `profile_warnings`

```text
profile_warnings(profile: IndustryProfile, lang: str = 'en') -> List[str]

Fit-class verdicts. The weak-fit line is the doc's §4 redirect, encoded.
```

#### `segment_warnings`

```text
segment_warnings(seg: Segment, *, profile: Optional[IndustryProfile] = None, history_end: Optional[int] = None, cagr_window: int = _DEFAULT_CAGR_WINDOW) -> List[str]

Convenience: fit verdict + heuristic checks + citation-based band
checks, one list. Put this next to any industry-default forecast you
publish. `history_end` and `cagr_window` are forwarded to
`benchmark_warnings`.
```

### `revenue_model.suggest`

#### `ProfileSuggestion`

```text
class ProfileSuggestion(key: str, score: float, reasons: Tuple[str, ...])
  key: str
  score: float
  reasons: Tuple[str, ...]

One ranked candidate with its evidence lines.
```

#### `suggest_profile`

```text
suggest_profile(seg: Segment, top_k: int = 3) -> List[ProfileSuggestion]

Rank industry profiles for an untagged (or any) segment.

Evidence per profile: (1) how its default extrapolation families rank
on the segment's own driver histories under the zero-dependency battery;
(2) whether the segment's revenue CAGR sits inside the profile's sourced
Damodaran band (v0.18); (3) the hypergrowth override — a segment
compounding past 40%/yr gets the regime-shift lesson pinned on top.

Returns the top-k with reasons; the caller still makes the call.
```

### `revenue_model.momentum`

#### `MomentumReading`

```text
class MomentumReading(state: str, recent_yoy: Optional[float], prior_yoy: Optional[float], n_quarters: int, evidence: str = '')
  state: str
  recent_yoy: Optional[float]
  prior_yoy: Optional[float]
  n_quarters: int
  evidence: str = ''

One company-level momentum verdict with its evidence line.
```

#### `detect_momentum`

```text
detect_momentum(revs: Sequence[float]) -> MomentumReading

Momentum from single-quarter revenues (chronological).

recent_yoy = TTM now vs TTM 4 quarters ago (i.e. YoY on the latest
TTM); prior_yoy = the same comparison one step earlier. A swing beyond
±3pp between them is a turn; fewer than 9 quarters (6 TTM points) is
"insufficient".
```

#### `ttm_series`

```text
ttm_series(revs: Sequence[float]) -> List[float]

Rolling 4-quarter totals from single-quarter revenues.
```

### `revenue_model.evidence`

#### `Chain`

```text
class Chain(cards: Tuple[EvidenceCard, ...], verdict: str, parameter: str, authority: str)
  cards: Tuple[EvidenceCard, ...]
  verdict: str
  parameter: str
  authority: str

Clues cross-linked into one verdict justifying one parameter.
```

#### `ChainBook`

```text
class ChainBook(cards: list = field(default_factory=list), chains: list = field(default_factory=list))
  cards: list = field(default_factory=list)
  chains: list = field(default_factory=list)

The run's cards and chains — what the report's evidence section
renders and what parameter revisions must cite.
```

#### `EvidenceCard`

```text
class EvidenceCard(clue: str, anchor_file: str, anchor_page: int, quote: str, ring: str, segment: str, verified: bool = False, url: str = '', published: str = '', confidence: str = 'single')
  clue: str
  anchor_file: str
  anchor_page: int
  quote: str
  ring: str
  segment: str
  verified: bool = False
  url: str = ''
  published: str = ''
  confidence: str = 'single'

One clue with its precise, verifiable anchor.

Filings anchor on file + page; news cards anchor on a domain slug
with page 1 and carry `url` / `published` / `confidence`
(v0.22 news layer: primary = underlying document, dual = >= 2
independent origins, single = everything else — a label, never a
deletion).
```

#### `RINGS`

```text
RINGS = ('core', 'self', 'updown', 'macro')
```

### `revenue_model.gate`

#### `GateBook`

```text
class GateBook(company: str, stage: str = 'start', gates: List[Gate] = field(default_factory=list), coverage: Dict[str, str] = field(default_factory=dict), workdir: Path = Path('.'))
  company: str
  stage: str = 'start'
  gates: List[Gate] = field(default_factory=list)
  coverage: Dict[str, str] = field(default_factory=dict)
  workdir: Path = Path('.')

state.json's shape + load/save. One workdir per (company, run).
```

#### `default_document_options`

```text
default_document_options() -> List[str]

The Gate H option set — the stop-and-ask protocol, verbatim.
```

### `revenue_model.llm_digest`

#### `digest_document`

```text
digest_document(pdf_path: Path, backend: Callable[[str, str, int], List[dict]], *, cache_dir: Optional[Path] = None, workers: int = 1) -> dict

Digest one PDF: per-page backend call (cached) + verification.

`workers > 1` parallelizes the backend calls across pages (page
extraction happens up-front on the main thread — PyMuPDF is not
thread-safe; cache writes are atomic tmp+replace so parallel pages
never corrupt each other).

Returns {"cards": [verified EvidenceCard], "voided": [rejected raw
candidates], "pages": n, "cached_pages": n}.
```

#### `digest_pages`

```text
digest_pages(pages: List[str], file_name: str, backend: Callable[[str, str, int], List[dict]], *, cache_dir: Optional[Path] = None, cache_stem: Optional[str] = None, confidence: Optional[str] = None, workers: int = 1) -> dict

Digest already-extracted page texts through the standard channel:
per-page backend call (cached) + verification.

This is the endpoint-agnostic core behind digest_document;
non-PDF sources (e.g. 8-K EX-99 exhibits rendered from HTML) ride the
same digest/verify machinery by supplying their own page texts.
`cache_stem` namespaces the page cache (defaults to the file stem).
`confidence` stamps the cards (e.g. `"primary"` for issuer
documents) and is stored in the cache so cache-only browsing
(revenue_model.chains_cli.load_queue_cards) reproduces it.

Page caches are self-contained: `{"raw": ..., "text": <page text>,
"confidence": ...}` — the verbatim gate can re-verify offline,
without the source document. (Legacy caches without `text` are
still usable by paths that own the source, e.g. PDF browsing.)

Returns {"cards": [verified EvidenceCard], "voided": [rejected raw
candidates], "pages": n, "cached_pages": n}.
```

#### `digest_queue`

```text
digest_queue(queue_dir: Path, backend: Callable, *, cache_dir: Optional[Path] = None, workers: int = 1) -> Dict[str, Any]

Digest every PDF in the queue directory.
```

#### `extract_pages`

```text
extract_pages(pdf_path: Path) -> List[str]

PDF -> list of page texts (index 0 == page 1).
```

#### `GLM_CODING_URL`

```text
GLM_CODING_URL = 'https://open.bigmodel.cn/api/coding/paas/v4/chat/completions'
```

#### `GLM_PAAS_URL`

```text
GLM_PAAS_URL = 'https://open.bigmodel.cn/api/paas/v4/chat/completions'
```

### `revenue_model.form8k_exhibit`

#### `digest_8k_exhibits`

```text
digest_8k_exhibits(ticker_or_cik: Union[str, int], backend: Callable, *, cache_dir: Optional[Path] = None, since = None, categories: Optional[List[str]] = None, max_chars: int = DEFAULT_PAGE_CHARS, workers: int = 1, http_get: Optional[Callable] = None, http_get_text: Optional[Callable] = None, user_agent: str = DEFAULT_UA, timeout: int = 30, use_cache: bool = True, refresh: bool = False) -> Dict[str, Any]

Digest every 8-K EX-99 exhibit through the standard channel.

Returns the digest_pages aggregate — `cards` (all
`confidence="primary"`, stamped in the cards AND the page cache),
`voided`, `documents` per exhibit (pages / cached / cards /
voided), plus `exhibits` count.
```

#### `fetch_8k_exhibits`

```text
fetch_8k_exhibits(ticker_or_cik: Union[str, int], *, since = None, categories: Optional[List[str]] = None, http_get: Optional[Callable] = None, http_get_text: Optional[Callable] = None, user_agent: str = DEFAULT_UA, timeout: int = 30, use_cache: bool = True, refresh: bool = False) -> List[Dict[str, Any]]

Ticker or CIK -> 8-K EX-99 exhibit documents, oldest-first.

Returns a list of dicts, each::

    {"date": datetime, "category": str, "items": str, "form": "8-K",
     "accession": str, "file": str, "url": str}

built on form8k_adapter.fetch_8k_events (optionally filtered
by `categories`) plus the EDGAR filing index per accession. Filing
index listings are cached per accession; injected getters bypass.
```

### `revenue_model.auto_pipeline`

#### `PipelineResult`

```text
class PipelineResult(company: str, model: Optional[RevenueModel], segments: List[Segment], suggestions: Dict[str, List[ProfileSuggestion]], tags_used: Dict[str, str], auto_tagged: Tuple[str, ...], gate1_pending: Tuple[str, ...], gate2_pending: Tuple[str, ...], warnings: Dict[str, List[str]] = field(default_factory=dict), report_path: Optional[str] = None, total_source: str = 'manual', momentum: Optional[MomentumReading] = None, chainbook: Optional[ChainBook] = None, gates_waiting: Tuple[str, ...] = (), coverage: Dict[str, str] = field(default_factory=dict))
  company: str
  model: Optional[RevenueModel]
  segments: List[Segment]
  suggestions: Dict[str, List[ProfileSuggestion]]
  tags_used: Dict[str, str]
  auto_tagged: Tuple[str, ...]
  gate1_pending: Tuple[str, ...]
  gate2_pending: Tuple[str, ...]
  warnings: Dict[str, List[str]] = field(default_factory=dict)
  report_path: Optional[str] = None
  total_source: str = 'manual'
  momentum: Optional[MomentumReading] = None
  chainbook: Optional[ChainBook] = None
  gates_waiting: Tuple[str, ...] = ()
  coverage: Dict[str, str] = field(default_factory=dict)

Everything the pipeline did, and everything still waiting on you.
```

#### `auto_pipeline`

```text
auto_pipeline(company: str, segments: Dict[str, Dict[str, Dict[int, float]]], total_revenue: Optional[Dict[int, float]] = None, years: Optional[List[int]] = None, tags: Optional[Dict[str, str]] = None, stories: Optional[Dict[str, str]] = None, report: Optional[str] = None, lang: Literal['zh', 'en'] = 'en', http_get = None, user_agent: str = '', timeout: int = 30, momentum_enabled: bool = True, digest_queue: Optional[str] = None, digest_backend: Optional[Callable] = None, workdir: Optional[str] = None) -> PipelineResult

Run the full offline spine: build → suggest → gate 1 → forecast →
check → gate 2 → assemble → report. See the module docstring for the
gate contract; nothing here needs an LLM.

v0.20b: pass `total_revenue=None` with a real ticker as `company`
and the annual 10-K total revenue is auto-fetched from SEC EDGAR
(disk-cached; inject `http_get` for tests). Failure degrades loudly
with an actionable message — never silently.

Note: omitted ratio drivers default to a constant 1.0 ("factor
absent"). That is fine for hold/trend profiles, but a two-factor
segment tagged with an S-curve profile (logistic penetration) should
supply its real adoption curve — a constant 1.0 collides with the
logistic anchor.
```

## `revenue_model.backtest`

### `revenue_model.backtest.metrics`

#### `metrics`

Module — its functions are listed below under `revenue_model.backtest.metrics`.

#### `mae`

```text
mae(actual: Sequence[float], forecast: Sequence[float]) -> float

Mean Absolute Error (million yuan). Scale-dependent.
```

#### `rmse`

```text
rmse(actual: Sequence[float], forecast: Sequence[float]) -> float

Root Mean Squared Error (million yuan). Penalises large misses more.
```

#### `mape`

```text
mape(actual: Sequence[float], forecast: Sequence[float]) -> float

Mean Absolute Percentage Error as a fraction (0.12 = 12%).

Points whose actual is ~0 are skipped (would divide by zero). Returns
`inf` if every actual is ~0 — i.e. MAPE is undefined for that series.
Prefer smape for series that approach zero.
```

#### `smape`

```text
smape(actual: Sequence[float], forecast: Sequence[float]) -> float

Symmetric MAPE as a fraction, bounded in [0, 2].

sMAPE = mean over the pairs of `|a - f| / ((|a| + |f|) / 2)`.

The halved denominator is the definition on Wikipedia and in Hyndman &
Koehler (2006), *Another look at measures of forecast accuracy*: the value
runs from 0 (perfect) to 2 (a forecast of zero against a positive actual,
or vice versa), i.e. 0–200% as a percentage. A common variant drops the
`/ 2` and runs 0–1; it is exactly half of this one. Everything this
project publishes uses the definition here.

"Symmetric" means symmetric in its *arguments*: swapping actual and
forecast changes nothing. It is not symmetric in the direction of the
miss — against an actual of 100, a forecast of 150 scores 0.40 but a
forecast of 50 scores 0.67 (Goodwin & Lawton, 1999). It is still far
tamer than MAPE, which explodes as the actual approaches zero (a
forecast of 150 against an actual of 1 is a 14,900% MAPE).

Pairs where actual and forecast are both ~0 are skipped; a series made
only of such pairs returns 0.0. The recommended headline accuracy metric
for cross-company revenue backtests.

Example:
    smape([100], [150])   # 0.4
    smape([150], [100])   # 0.4 — argument order does not matter
    smape([100], [50])    # 0.667
```

#### `r_squared`

```text
r_squared(actual: Sequence[float], forecast: Sequence[float]) -> float

Coefficient of determination for forecasts.

`1 - SS_res / SS_tot` where `SS_tot` uses the mean of *actual*. A
perfect forecast scores 1; predicting the mean scores 0; a forecast worse
than the mean goes negative. Returns 0.0 when actuals have no variance
(nothing to explain).
```

### `revenue_model.backtest.methods`

#### `ForecastMethod`

```text
class ForecastMethod

Base class. Subclasses set `name` and implement `fit_predict`.
```

#### `Naive`

```text
class Naive(ForecastMethod)

Random walk: next year equals the last observed value.

The forecasting benchmark to beat — surprisingly hard to beat in 1-step-ahead
revenue prediction. Any method that cannot beat Naive on average adds
complexity for no gain.
```

#### `LinearTrend`

```text
class LinearTrend(ForecastMethod)

OLS linear trend on (year, value), extrapolated.

The aggregate-total stand-in for the project's driver-trend extrapolation.
```

#### `LogLinearCAGR`

```text
class LogLinearCAGR(ForecastMethod)

Compound Annual Growth Rate: OLS on (year, log value), exp-extrapolated.

Models constant-* growth (geometric), vs LinearTrend's constant-absolute
growth. Needs all values > 0. Often a better fit for high-growth names
whose revenue compounds rather than adds.
```

#### `HoltLinear`

```text
class HoltLinear(ForecastMethod)

Holt's linear exponential smoothing (level + trend).

Lazy-imports statsmodels. Adapts the trend smoothly — between Naive (no
trend) and LinearTrend (rigid trend). `damped` applies the damped-trend
variant, which is more conservative on long horizons.
```

#### `ARIMA`

```text
class ARIMA(ForecastMethod)

ARIMA forecaster via statsmodels.

Uses a simple, robust (1, 1, 1) order by default (one autoregressive lag,
one difference for stationarity, one moving-average lag) — deliberately
*not* auto-ARIMA, to keep the backtest deterministic and dependency-light.
Override via `order`.
```

#### `DampedTrend`

```text
class DampedTrend(ForecastMethod)

Damped trend: OLS slope with geometrically decaying contribution.

`y[T+h] = y_T + slope * (phi + phi^2 + ... + phi^h)` — between
LinearTrend (phi=1) and Naive (phi=0). Graduated into the battery from
the pre-registered profile validation (v0.16.1): best adapt-bucket
method vs Naive on validation (-1.2pp, p_adj=0.020) and the best
directional accuracy on test (74%); the revenue-layer translation of
the industrial_capacity / mean-revert driver defaults.
See docs/profile-validation.md.
```

#### `DeceleratingCAGR`

```text
class DeceleratingCAGR(ForecastMethod)

Fitted CAGR applied with a decaying exponent: growth matures as the
base grows (the logistic/S-curve intuition, linearized).

`y[T+h] = y_T * (1+g)^(phi + phi^2 + ... + phi^h)`. Graduated with
the strongest result in the validation battery: beats Naive on its
home saas_subscription profile with double significance (-5.7pp
p_adj=0.0009 validation, -7.2pp p_adj=0.0164 test, rank-biserial
r ~= -0.7). See docs/profile-validation.md.
```

#### `default_methods`

```text
default_methods() -> List[ForecastMethod]

The standard method set used in cross-company comparisons.

Naive (benchmark), LinearTrend (project's aggregate-trend stand-in),
LogLinearCAGR (constant-growth), HoltLinear (adaptive trend), ARIMA
(statistical), plus the two profile-implied shape methods graduated
from the pre-registered validation (DampedTrend, DeceleratingCAGR —
v0.17). Callers may pass a subset — e.g. drop the statsmodels-based
ones for a zero-dependency run.
```

### `revenue_model.backtest.rolling`

#### `StepResult`

```text
class StepResult(target_year: int, prev_year: int, prev_actual: float, actual: float, horizon: int, forecasts: Dict[str, float] = field(default_factory=dict))
  target_year: int
  prev_year: int
  prev_actual: float
  actual: float
  horizon: int
  forecasts: Dict[str, float] = field(default_factory=dict)

One held-out prediction step across all methods.
```

#### `MethodScore`

```text
class MethodScore(name: str, n: int, mae: float, rmse: float, mape: float, smape: float, r2: float, directional_accuracy: float)
  name: str
  n: int
  mae: float
  rmse: float
  mape: float
  smape: float
  r2: float
  directional_accuracy: float

Aggregate accuracy of one method across all backtest steps.
```

#### `rolling_backtest`

```text
rolling_backtest(years: Sequence[int], values: Sequence[float], methods: Sequence[ForecastMethod], *, min_train: int = 8, horizon: int = 1, fixed_window: int = 0) -> List[StepResult]

Run an expanding (or fixed) window backtest.

Parameters
----------
years, values
    Ascending annual actuals. `values` in million yuan (engine units).
methods
    Forecasting methods to compare; each gets the same train slice.
min_train
    First split point — the shortest history a method may train on.
    Backtesting starts at `year[min_train]`.
horizon
    Steps ahead to forecast each split. `1` = pure next-year.
fixed_window
    If > 0, train on only the last `fixed_window` points (rolling
    window) instead of all history up to the split (expanding window).

Returns one StepResult per (split, horizon-step); for
`horizon=1` that is one result per held-out year.
```

#### `evaluate`

```text
evaluate(steps: Sequence[StepResult]) -> List[MethodScore]

Compute per-method aggregate metrics from rolling-backtest steps.

Directional accuracy counts a hit when predicted and actual year-over-year
direction (up/down) agree. `sMAPE` is the headline cross-company number.
```

#### `score_table`

```text
score_table(scores: Sequence[MethodScore]) -> str

Render scores as a fixed-width text table (for CLI / logs).
```

## Other modules

Behind optional extras; not re-exported from the package root.

- **`revenue_model.__main__`** — Unified CLI: `python -m revenue_model --help` lists every subcommand.
- **`revenue_model.akshare_adapter`** — akshare_adapter — HK-equity (港交所) data source adapter.
- **`revenue_model.cache`** — Disk cache for network adapters.
- **`revenue_model.chains_cli`** — Chains workflow — browse verified cards, cross-link them into
- **`revenue_model.damodaran_adapter`** — Damodaran industry-data adapter (stdlib-only, zero new dependencies).
- **`revenue_model.demo`** — Fictional demo: NovaTech (车载 AI) revenue model.
- **`revenue_model.docx_builder`** — docx_builder — render a RevenueModel into a Word research memo.
- **`revenue_model.excel_builder`** — Excel builder — render a RevenueModel into a formatted .xlsx.
- **`revenue_model.form10q`** — form10q — periodic filings (10-Q / 10-K) from EDGAR into the queue.
- **`revenue_model.form8k_adapter`** — form8k_adapter — SEC 8-K filing events (Direction-3 news data layer).
- **`revenue_model.ir_adapter`** — ir_adapter — Investor Relations press releases from Q4 Inc-hosted IR sites.
- **`revenue_model.news_impact`** — news_impact — honest event-study statistics (Direction-3 analysis layer).
- **`revenue_model.news_layer`** — News layer (v0.22) — targeted news into verifiable cards, feeding the
- **`revenue_model.pipeline`** — Pipeline: annual-report text -> segment skeletons -> RevenueModel.
- **`revenue_model.portal`** — Gate H portal (v1) — the local control desk for the human gate.
- **`revenue_model.q4cdn_adapter`** — q4cdn_adapter — parse company IR 'Revenue by Market Platform' PDFs (quarterly).
- **`revenue_model.sa_adapter`** — sa_adapter — stockanalysis.com segment-revenue adapter.
- **`revenue_model.sec_adapter`** — sec_adapter — US-equity (SEC EDGAR) data source adapter.
- **`revenue_model.segment_matrix`** — Declarative segment-revenue matrix — the trace method, generalized
- **`revenue_model.stochastic`** — Stochastic revenue modeling — financial stochastic processes for drivers.
- **`revenue_model.templates`** — Driver templates — map a segment's `driver_type` to a 4-factor skeleton.
- **`revenue_model.tushare_adapter`** — tushare_adapter — A-share (NEV / intelligent-driving) data source adapter.
- **`revenue_model.viz`** — Visualization helpers — matplotlib charts for revenue uncertainty & forecasts.
- **`revenue_model.webcast`** — webcast — earnings-call webcasts into the digest channel, automated.
