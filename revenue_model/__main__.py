"""Unified CLI: ``python -m revenue_model --help`` lists every subcommand.

Three groups, 15 subcommands in total: the model commands (``build``,
``simulate``, ``excel``, ``docx``, ``extract``), the three market adapters
(``tushare`` / ``sec`` / ``akshare``) and the information layer (``tenq``,
``matrix``, ``cards``, ``chain``, ``news``, ``webcast``, ``portal``).

The pure-stdlib core stays importable without any optional extra: ``excel`` /
``docx`` import their deps lazily; ``akshare`` needs the ``[data]`` extra.
"""
import argparse
import json
import os
from pathlib import Path

from .demo import build_novatech, print_validation, print_simulation
from .extractor import extract_segments


def cmd_build(args):
    print_validation(build_novatech())


def cmd_simulate(args):
    print_simulation(build_novatech())


def cmd_excel(args):
    try:
        from .excel_builder import build_excel
    except ImportError as exc:
        raise SystemExit(
            "The 'excel' command needs openpyxl. Install the [excel] extra:\n"
            "    pip install revenue-model-builder[excel]"
        ) from exc
    model = build_novatech()
    out = build_excel(model, args.output, forecast_years=[2025, 2026, 2027])
    print(f"OK -> {out}")
    print("historical columns: filled with real data + formulas")
    print("forecast columns 2025E/2026E/2027E: structure reserved (orange), values blank")


def cmd_docx(args):
    try:
        from .docx_builder import build_docx
    except ImportError as exc:
        raise SystemExit(
            "The 'docx' command needs python-docx. Install the [docx] extra:\n"
            "    pip install revenue-model-builder[docx]"
        ) from exc
    model = build_novatech()
    out = build_docx(model, args.output, lang=args.lang,
                     include_charts=not args.no_charts)
    print(f"OK -> {out}")
    print(f"language: {args.lang}  |  charts: {not args.no_charts}")


def cmd_extract(args):
    with open(args.file, encoding="utf-8") as f:
        text = f.read()
    parsed = extract_segments(text, api_key=args.api_key)
    print(json.dumps(parsed, ensure_ascii=False, indent=2))


def _print_market_model(model, unit_note, with_excel_output):
    print(f"OK -> {model.company} | years: {model.years()}")
    for y in model.years():
        yr = model.validate(y)
        print(f"  {y}: total {yr.total_revenue:,.0f}M {unit_note} | residual {yr.residual_ratio:.0%}")
    print("segments (driver values are [adapter] placeholders, fill to forecast):")
    for s in model.segments:
        print(f"  - {s.name}")


def cmd_tushare(args):
    from .tushare_adapter import build_model_from_tushare
    token = args.token or os.environ.get("TUSHARE_TOKEN")
    if not token:
        raise SystemExit(
            "tushare token required: pass --token or set TUSHARE_TOKEN "
            "(load via your secrets manager; never hardcode)")
    model = build_model_from_tushare(args.ts_code, token=token, years=args.years)
    _print_market_model(model, "CNY", None)
    if args.output:
        _render_excel(model, args.output)


def cmd_sec(args):
    from .sec_adapter import build_model_from_sec
    model = build_model_from_sec(args.ticker, years=args.years)
    _print_market_model(model, "USD", None)
    if args.output:
        _render_excel(model, args.output)


def cmd_akshare(args):
    try:
        from .akshare_adapter import build_model_from_akshare
    except ImportError as exc:
        raise SystemExit(
            "The 'akshare' command needs akshare. Install the [data] extra:\n"
            "    pip install revenue-model-builder[data]"
        ) from exc
    model = build_model_from_akshare(args.code, years=args.years)
    _print_market_model(model, "(orig. ccy)", None)
    if args.output:
        _render_excel(model, args.output)


def cmd_matrix(args):
    try:
        from .segment_matrix import (build_matrix, ceg_spec, pltr_spec,
                                     yoy_summary)
    except ImportError as exc:
        raise SystemExit(
            "The 'matrix' command needs PyMuPDF. Install the [pdf] extra:\n"
            "    pip install revenue-model-builder[pdf]"
        ) from exc
    spec = {"pltr": pltr_spec, "ceg": ceg_spec}.get(args.preset)
    if spec is None:
        raise SystemExit(f"unknown preset: {args.preset}")
    spec = spec()
    rows = build_matrix(args.queue_dir, spec)
    if args.preset == "pltr":
        body = "\n".join(
            f"{t}: US_Comm {v['usc']:6.0f}  Int_Comm {v['icomm']:6.1f}  "
            f"US_Gov {v['usg']:6.0f}  Int_Gov {v['igov']:6.1f}  "
            f"sum={v['total']:7.1f}" for t, v in rows.items())
        print(body)
        print("\nY/Y by segment:")
        print(yoy_summary(rows))
        print("closed loops: A (US branches == geographic US) and "
              "B (sum4 == total) verified per quarter")
    else:
        seg_order = [k for k in spec.cells
                     if k not in ("reportable", "other", "consolidated")]

        def _v(v, k, width):
            return (f"{v[k]:{width}.0f}" if v.get(k) is not None
                    else "--".rjust(width))

        body = "\n".join(
            f"{t}: " + "  ".join(
                (f"{k}={_v(v, k, 7)}" for k in seg_order))
            + f"  | reportable={_v(v, 'reportable', 6)} +other="
            f"{_v(v, 'other', 5)} = {_v(v, 'consolidated', 6)}"
            for t, v in rows.items())
        print(body)
        print("closed loops: S (segments == Total Reportable Segments) "
              "and C (+Other == Total Consolidated Results) verified "
              "per quarter (Q4 backcast row included when its 10-K "
              "anchors parsed)")
    if args.output:
        out = Path(args.output)
        out.write_text(body + "\n", encoding="utf-8")
        print(f"saved {out}")


def cmd_cards(args):
    from .chains_cli import filter_cards, load_queue_cards, render_cards_md

    cards = load_queue_cards(args.queue_dir)
    cards = filter_cards(cards, ring=args.ring, segment=args.segment,
                         grep=args.grep)
    if args.limit:
        cards = cards[:args.limit]
    print(render_cards_md(cards, f"证据卡浏览 · {args.queue_dir}"))
    print(f"({len(cards)} cards shown)")


def cmd_chain(args):
    from .chains_cli import build_chainbook, load_queue_cards, \
        load_spec, render_chains_md

    specs = load_spec(args.spec)
    cards = load_queue_cards(args.queue_dir)
    book = build_chainbook(cards, specs)
    md = render_chains_md(book, args.title)
    out = Path(args.output)
    out.write_text(md, encoding="utf-8")
    cov = book.coverage_summary()
    print(f"OK -> {out}")
    print(f"chains: {cov['chains']} | cards cited: {cov['verified']} | "
          f"files: {len(cov['files'])}")


def cmd_news(args):
    from .news_layer import (av_news_search, fetch_article, fetch_news,
                             make_glm_news_backend, mcp_web_search,
                             merge_results, news_spec_for, render_suggestions,
                             spec_from_json, PRESET_COMPANIES)

    key = os.environ.get("ZHIPU_API_KEY")
    if not key:
        raise SystemExit("news needs ZHIPU_API_KEY in the environment "
                         "(load via your secrets manager; never hardcode)")
    spec = spec_from_json(args.spec) if args.spec else news_spec_for(args.preset)
    company = args.company or PRESET_COMPANIES.get(args.preset, "Palantir")
    av_key = args.av_key or os.environ.get("ALPHAVANTAGE_API_KEY")

    def search_fn(q, n, recency=None):
        hits = mcp_web_search(q, api_key=key, count=n, recency=recency)
        if av_key and args.av_tickers:
            extra = av_news_search(q, n, api_key=av_key,
                                   tickers=args.av_tickers)
            return merge_results(hits, extra)
        return hits

    r = fetch_news(spec, search_fn=search_fn, fetch_fn=fetch_article,
                   digest_fn=make_glm_news_backend(key, company=company),
                   cache_dir=Path(args.cache_dir),
                   queries_limit=args.queries_limit,
                   recency_override=args.recency)
    cards = r["cards"]
    print(f"cards: {len(cards)} "
          f"(dual {sum(1 for c in cards if c.confidence == 'dual')}, "
          f"single {sum(1 for c in cards if c.confidence == 'single')})")
    print(f"rejects: {len(r['rejects'])} | uncovered: {len(r['uncovered'])} "
          f"| failed groups: {len(r['failed_groups'])}")
    if args.output:
        md = render_suggestions(cards)
        Path(args.output).write_text(md, encoding="utf-8")
        print(f"suggestions -> {args.output}")


def cmd_portal(args):
    try:
        from .portal import serve
    except ImportError as exc:
        raise SystemExit("portal needs the [portal] extra: "
                         "pip install revenue-model-builder[portal]") from exc
    serve(Path(args.workspace), host=args.host, port=args.port,
          queue_name=args.queue_name)


def cmd_webcast(args):
    from .webcast import WebcastProfile, run

    profile = None
    if args.register_name or args.register_email:
        if not (args.register_name and args.register_email
                and args.register_company):
            raise SystemExit("--register-* need name (First Last), email "
                             "AND company together")
        first, _, last = args.register_name.partition(" ")
        profile = WebcastProfile(first=first, last=last,
                                 email=args.register_email,
                                 company=args.register_company)
    profile = profile or WebcastProfile.from_env()
    r = run(args.url, args.ticker.upper(), args.quarter,
            Path(args.workspace), profile=profile,
            speakers=args.speakers, terms=args.terms,
            queue_name=args.queue_name, skip_acquired=args.skip_acquired)
    cards = r["cards"]
    print(f"webcast -> {len(cards)} cards "
          f"(rings: " + ", ".join(f"{rg}: {sum(1 for c in cards if c.ring == rg)}"
                                  for rg in ("core", "self", "updown", "macro"))
          + ")")


def cmd_tenq(args):
    from .form10q import digest_filings, queue_10k, queue_10q
    from .llm_digest import make_glm_backend

    filings = []
    if args.forms in ("q", "both"):
        filings += queue_10q(args.ticker, Path(args.queue_dir),
                             since=args.since, refresh=args.refresh)
    if args.forms in ("k", "both"):
        filings += queue_10k(args.ticker, Path(args.queue_dir),
                             since=args.since, refresh=args.refresh)
    filings.sort(key=lambda f: f["report_date"])   # chronological
    for f in filings:
        print(f"{'+' if f['landed'] else '='} {Path(f['pdf']).name} "
              f"({f['form']} {f['report_date']})")
    print(f"queue: {sum(1 for f in filings if f['landed'])} landed, "
          f"{sum(1 for f in filings if not f['landed'])} already present")
    if args.no_digest or not filings:
        return
    todo = filings
    if args.digest_latest:
        todo = filings[-args.digest_latest:]
    backend = make_glm_backend()   # ZHIPU_API_KEY (env or secrets loader)
    r = digest_filings(todo, backend, queue_dir=Path(args.queue_dir))
    cards = r["cards"]
    print(f"digest -> {len(cards)} cards, {len(r['voided'])} voided "
          f"across {len(r['documents'])} filings")
    for name, d in r["documents"].items():
        print(f"  {name}: {d['pages']} pages ({d['cached']} cached) "
              f"-> {d['cards']} cards, {d['voided']} voided")


def _render_excel(model, output):
    try:
        from .excel_builder import build_excel
    except ImportError as exc:
        raise SystemExit(
            "output needs the [excel] extra: "
            "pip install revenue-model-builder[excel]") from exc
    print(f"Excel -> {build_excel(model, output)}")


def build_parser():
    parser = argparse.ArgumentParser(
        prog="revenue_model",
        description="Bottom-up revenue forecasting (driver-based, zero-dep core).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build", help="validate the NovaTech demo model aligns to reported totals")
    p_build.set_defaults(func=cmd_build)

    p_sim = sub.add_parser("simulate", help="Monte Carlo + Bear/Base/Bull + tornado on the demo")
    p_sim.set_defaults(func=cmd_simulate)

    p_excel = sub.add_parser("excel", help="render the NovaTech demo model to a formatted .xlsx")
    p_excel.add_argument("output", nargs="?", default="NovaTech_revenue_model_demo.xlsx",
                         help="output .xlsx path (default: ./NovaTech_revenue_model_demo.xlsx)")
    p_excel.set_defaults(func=cmd_excel)

    p_docx = sub.add_parser("docx", help="render the NovaTech demo model to a Word memo (.docx)")
    p_docx.add_argument("output", nargs="?", default="NovaTech_revenue_model_demo.docx",
                        help="output .docx path (default: ./NovaTech_revenue_model_demo.docx)")
    p_docx.add_argument("--lang", default="en", choices=["zh", "en"],
                        help="memo language: 'en' (default, global) or 'zh' (中文版)")
    p_docx.add_argument("--no-charts", action="store_true",
                        help="render tables only, no embedded charts (skip matplotlib)")
    p_docx.set_defaults(func=cmd_docx)

    p_extract = sub.add_parser("extract", help="extract a segment skeleton from annual-report text")
    p_extract.add_argument("file", help="text file with the 'main business analysis' section")
    p_extract.add_argument("--api-key", default=None,
                           help="LLM API key (load via your secrets manager; never hardcode)")
    p_extract.set_defaults(func=cmd_extract)

    # ---- three market adapters --------------------------------------------
    p_tushare = sub.add_parser("tushare", help="A-share adapter (tushare, NEV / intelligent-driving)")
    p_tushare.add_argument("ts_code", help="A-share ts_code, e.g. 002405.SZ (德赛西威)")
    p_tushare.add_argument("--token", default=None, help="tushare token (or env TUSHARE_TOKEN)")
    p_tushare.add_argument("--years", type=int, nargs="*", default=None, help="optional year filter")
    p_tushare.add_argument("-o", "--output", default=None, help="optional: also render to .xlsx")
    p_tushare.set_defaults(func=cmd_tushare)

    p_sec = sub.add_parser("sec", help="US-equity adapter (SEC EDGAR, intelligent-driving)")
    p_sec.add_argument("ticker", help="US ticker, e.g. NVDA / MBLY")
    p_sec.add_argument("--years", type=int, nargs="*", default=None, help="optional year filter")
    p_sec.add_argument("-o", "--output", default=None, help="optional: also render to .xlsx")
    p_sec.set_defaults(func=cmd_sec)

    p_akshare = sub.add_parser("akshare", help="HK-equity adapter (AKShare, needs [data] extra)")
    p_akshare.add_argument("code", help="HK code, e.g. 01211 (比亚迪股份)")
    p_akshare.add_argument("--years", type=int, nargs="*", default=None, help="optional year filter")
    p_akshare.add_argument("-o", "--output", default=None, help="optional: also render to .xlsx")
    p_akshare.set_defaults(func=cmd_akshare)

    # ---- v0.21b information layer: matrix + cards + chains ---------------
    p_matrix = sub.add_parser(
        "matrix", help="four-segment quarterly matrix, double closed-loop "
                       "checked (needs [pdf] extra)")
    p_matrix.add_argument("queue_dir", help="directory holding the queue PDFs")
    p_matrix.add_argument("--preset", default="pltr", choices=["pltr", "ceg"],
                          help="company configuration (default: pltr)")
    p_matrix.add_argument("-o", "--output", default=None,
                          help="optional output .txt path")
    p_matrix.set_defaults(func=cmd_matrix)

    p_cards = sub.add_parser(
        "cards", help="browse verified evidence cards from a digest cache")
    p_cards.add_argument("queue_dir", help="queue directory (with digest_cache/)")
    p_cards.add_argument("--ring", default=None,
                         choices=["core", "self", "updown", "macro"],
                         help="filter by ring")
    p_cards.add_argument("--segment", default=None,
                         help="substring filter on segment")
    p_cards.add_argument("--grep", default=None,
                         help="substring filter on clue/quote")
    p_cards.add_argument("--limit", type=int, default=None,
                         help="show at most N cards")
    p_cards.set_defaults(func=cmd_cards)

    p_chain = sub.add_parser(
        "chain", help="build evidence chains from a spec JSON (拉链、定参数)")
    p_chain.add_argument("queue_dir", help="queue directory (with digest_cache/)")
    p_chain.add_argument("--spec", required=True,
                         help="chains spec JSON: [{cards, verdict, parameter, authority}, ...]")
    p_chain.add_argument("-o", "--output", default="evidence-chains.md",
                         help="output markdown (default: ./evidence-chains.md)")
    p_chain.add_argument("--title", default="证据串联卡 —— 线索→链条→参数",
                          help="markdown title")
    p_chain.set_defaults(func=cmd_chain)

    p_news = sub.add_parser(
        "news", help="targeted news -> verified cards (v0.22 news layer; "
                     "needs ZHIPU_API_KEY)")
    p_news.add_argument("--spec", default=None,
                        help="news spec JSON (default: the preset below)")
    p_news.add_argument("--preset", default="pltr", choices=["pltr", "ceg"],
                        help="in-box company preset (default: pltr; ceg = "
                             "Constellation Energy, the second-company run)")
    p_news.add_argument("--cache-dir", default="news_cache",
                        help="per-URL cache dir (default: ./news_cache)")
    p_news.add_argument("--queries-limit", type=int, default=0,
                        help="run at most N queries (0 = all; dev smoke)")
    p_news.add_argument("--recency", default=None,
                        choices=["oneDay", "oneWeek", "oneMonth", "oneYear",
                                 "noLimit"],
                        help="force the search time window, overriding each "
                             "group's days_back (noLimit widens to all "
                             "history to recover old-quarter news)")
    p_news.add_argument("--av-key", default=None,
                        help="optional AlphaVantage key (or env "
                             "ALPHAVANTAGE_API_KEY) for the NEWS_SENTIMENT "
                             "add-on source")
    p_news.add_argument("--av-tickers", default=None,
                        help="comma-separated tickers scoping the AV "
                             "NEWS_SENTIMENT feed (e.g. PLTR); required to "
                             "enable the AV add-on")
    p_news.add_argument("--company", default=None,
                        help="digest-prompt subject override (defaults to "
                             "the preset's company name)")
    p_news.add_argument("-o", "--output", default=None,
                        help="optional suggestions markdown output")
    p_news.set_defaults(func=cmd_news)

    p_portal = sub.add_parser(
        "portal", help="Gate H local portal — queue/card browse + "
                       "submissions landing in the workspace (needs "
                       "[portal] extra)")
    p_portal.add_argument("--workspace", default=".",
                          help="workspace dir holding the queue + caches "
                               "(default: cwd)")
    p_portal.add_argument("--queue-name", default="下载队列",
                          help="queue directory name inside the workspace "
                               "(default: 下载队列)")
    p_portal.add_argument("--host", default="127.0.0.1",
                          help="bind address (default: 127.0.0.1, "
                               "local-only)")
    p_portal.add_argument("--port", type=int, default=8790,
                          help="port (default: 8790)")
    p_portal.set_defaults(func=cmd_portal)

    p_webcast = sub.add_parser(
        "webcast", help="earnings-call webcast -> transcript PDF -> "
                        "verified cards (YouTube or Notified; needs "
                        "[webcast]+[asr]+[pdf] extras)")
    p_webcast.add_argument("url", help="YouTube link or Notified player "
                                       "URL (https://edge.media-server.com/...)")
    p_webcast.add_argument("--ticker", required=True, help="e.g. CEG")
    p_webcast.add_argument("--quarter", required=True, help="e.g. Q2_2026")
    p_webcast.add_argument("--workspace", default=".",
                           help="workspace dir (queue + caches)")
    p_webcast.add_argument("--queue-name", default="下载队列",
                           help="queue directory name (default: 下载队列)")
    p_webcast.add_argument("--speakers", default="",
                           help="ASR prompt glossary, e.g. "
                                "'Joe Dominguez (CEO), Dan Eggers (CFO)'")
    p_webcast.add_argument("--terms", default="",
                           help="ASR prompt terms, e.g. 'Calpine, PJM, PTC'")
    p_webcast.add_argument("--register-name", default=None,
                           help="registration identity: 'First Last' "
                                "(or env WEBCAST_FIRST_NAME/LAST_NAME)")
    p_webcast.add_argument("--register-email", default=None,
                           help="registration email (or env WEBCAST_EMAIL)")
    p_webcast.add_argument("--register-company", default=None,
                           help="registration company (or env WEBCAST_COMPANY)")
    p_webcast.add_argument("--skip-acquired", action="store_true",
                           help="reuse the audio already on disk "
                                "(workspace/webcast/)")
    p_webcast.set_defaults(func=cmd_webcast)

    p_tenq = sub.add_parser(
        "tenq", help="10-Q/10-K filings (EDGAR HTML) -> text-layer PDFs "
                     "into the queue + digest (matrix-layer feeder)")
    p_tenq.add_argument("ticker", help="ticker symbol, e.g. CEG")
    p_tenq.add_argument("--queue-dir", required=True,
                        help="workspace queue directory")
    p_tenq.add_argument("--forms", default="both", choices=["q", "k", "both"],
                        help="which filings to land: 10-Qs (q), 10-Ks (k), "
                             "or both (default) — the 10-K feeds the "
                             "matrix Q4 backcast")
    p_tenq.add_argument("--since", default=None,
                        help="only filings on/after this ISO date "
                             "(e.g. 2025-01-01)")
    p_tenq.add_argument("--refresh", action="store_true",
                        help="re-download and rewrite existing PDFs")
    p_tenq.add_argument("--no-digest", action="store_true",
                        help="only land PDFs in the queue, skip the "
                             "per-page digest")
    p_tenq.add_argument("--digest-latest", type=int, default=0,
                        help="digest only the newest N filings "
                             "(0 = all fetched; bulk pages bill per "
                             "token, so batch wisely)")
    p_tenq.set_defaults(func=cmd_tenq)

    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
