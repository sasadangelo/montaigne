#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6", "requests>=2.31", "google-auth>=2.29"]
# ///
"""
pagespeed.py — PageSpeed Insights on the blog's live pages, mobile and desktop.

For each page it keeps what PageSpeed Insights measures:

- the Lighthouse scores (performance, accessibility, best practices, SEO) and the lab metrics of a test run:
  Largest Contentful Paint, Cumulative Layout Shift, Total Blocking Time, First Contentful Paint, Speed Index;
- the Core Web Vitals of real Chrome users over the last 28 days, at the 75th percentile (LCP, INP, CLS), when the
  page has enough traffic for its own; and the same for the whole site (the origin), which every answer carries;
- what slows the page down: Lighthouse's opportunities, with the time they would save.

The sweep reads every page of the live sitemap; the history of each page is kept in <kpi.dir>/pagespeed.json, so
the next sweep reports what got slower. The API needs public URLs: a draft is checked after the deploy.

The tests run on the Google Cloud project's quota (25,000 requests a day), with the same credentials as kpi.py
(kpi.credentials): enable the PageSpeed Insights API in the project, and sign in with `kpi.py auth` (once more if
the sign-in is from before Montaigne asked for PageSpeed). An API key does the same: MONTAIGNE_PAGESPEED_KEY, or a
file named by kpi.pagespeed_key (default ~/.config/montaigne/google/pagespeed-key.txt), outside the repository;
when there is one it is used. Without either, the quota is shared with everyone and a few pages may still work.

Usage:
  uv run pagespeed.py                    # every page of the sitemap, mobile and desktop (the monthly sweep)
  uv run pagespeed.py --quick            # one page per template: the home page, the newest post, another page
  uv run pagespeed.py <slug or URL>      # one page: a post after the deploy
  uv run pagespeed.py report [--json]    # the last sweep again, from pagespeed.json
Options: --strategy mobile|desktop (default both), --workers N (default 4), --json
"""

import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from montaigne_posts import find_post, page_key, post_url, published_posts  # noqa: E402
from montaigne_profile import Profile, load_profile_or_exit  # noqa: E402

API = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
CATEGORIES = ["performance", "accessibility", "best-practices", "seo"]
STRATEGIES = ["mobile", "desktop"]
DEFAULT_KEY = "~/.config/montaigne/google/pagespeed-key.txt"
FILE = "pagespeed.json"
RETRY_WAIT = 10  # seconds before the one retry of a failed test
REGRESSION_POINTS = 10  # a performance score down this much since the last sweep is a regression

# Google's thresholds for the Core Web Vitals: good up to the first, poor from the second.
THRESHOLDS = {"lcp_ms": (2500, 4000), "inp_ms": (200, 500), "cls": (0.1, 0.25)}
FIELD_METRICS = {
    "LARGEST_CONTENTFUL_PAINT_MS": "lcp_ms",
    "INTERACTION_TO_NEXT_PAINT": "inp_ms",
    "CUMULATIVE_LAYOUT_SHIFT_SCORE": "cls",
    "FIRST_CONTENTFUL_PAINT_MS": "fcp_ms",
    "EXPERIMENTAL_TIME_TO_FIRST_BYTE": "ttfb_ms",
}
LAB_METRICS = {
    "largest-contentful-paint": "lcp_ms",
    "cumulative-layout-shift": "cls",
    "total-blocking-time": "tbt_ms",
    "first-contentful-paint": "fcp_ms",
    "speed-index": "si_ms",
}


STOP = "Stopped:"  # an error that no other page would escape: a refused key, the day's quota used up


class PageSpeedError(Exception):
    """The key, the settings or the API refused the request."""


# ------------------------------------------------------------------------------------------- key


def api_key(profile: Profile) -> str:
    """The API key: MONTAIGNE_PAGESPEED_KEY, else the file kpi.pagespeed_key names; "" when there is none."""
    if os.environ.get("MONTAIGNE_PAGESPEED_KEY"):
        return os.environ["MONTAIGNE_PAGESPEED_KEY"].strip()
    raw = str(profile.get("kpi.pagespeed_key") or DEFAULT_KEY)
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = Path.home() / path
    path = path.resolve()
    root = profile.root.resolve()
    if path == root or root in path.parents:
        raise PageSpeedError(
            f"the PageSpeed key file {path} is inside the blog's repository: move it out, for example to "
            f"{Path(DEFAULT_KEY).expanduser()}, and set kpi.pagespeed_key to that path"
        )
    return path.read_text(encoding="utf-8").strip() if path.is_file() else ""


# ------------------------------------------------------------------------------------------- API


def rating(metric: str, value: float | None) -> str | None:
    """good, needs improvement or poor, by Google's thresholds."""
    if value is None or metric not in THRESHOLDS:
        return None
    good, poor = THRESHOLDS[metric]
    return "good" if value <= good else "poor" if value > poor else "needs improvement"


def field_data(experience: dict | None) -> dict | None:
    """The 75th percentile of each Core Web Vital of real users, from a loadingExperience; None without data."""
    metrics = (experience or {}).get("metrics") or {}
    found: dict = {}
    for name, key in FIELD_METRICS.items():
        if name in metrics and metrics[name].get("percentile") is not None:
            value = metrics[name]["percentile"]
            found[key] = value / 100 if key == "cls" else value  # the API gives CLS times 100
    if not found:
        return None
    found["overall"] = {"FAST": "good", "AVERAGE": "needs improvement", "SLOW": "poor"}.get(
        (experience or {}).get("overall_category", ""), None
    )
    return found


TIME_SAVINGS = ("LCP", "FCP", "TBT", "INP")


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def summarize(data: dict) -> dict:
    """What a PageSpeed Insights answer says of a page: scores, lab metrics, field data, opportunities."""
    lighthouse = data.get("lighthouseResult") or {}
    audits = lighthouse.get("audits") or {}
    scores = {
        name: round(category["score"] * 100)
        for name, category in (lighthouse.get("categories") or {}).items()
        if category.get("score") is not None
    }
    lab = {key: audits[name].get("numericValue") for name, key in LAB_METRICS.items() if name in audits}
    lab = {k: (round(v, 3) if k == "cls" else round(v)) for k, v in lab.items() if v is not None}
    page = data.get("loadingExperience") or {}
    own = None if page.get("origin_fallback") else field_data(page)
    opportunities = []
    for name, audit in audits.items():
        details = audit.get("details") or {}
        # Lighthouse 13's insights give the time only in metricSavings (ms of LCP, FCP, TBT, INP; CLS is no time)
        metric = [v for k, v in (audit.get("metricSavings") or {}).items() if k in TIME_SAVINGS and _number(v)]
        saving_ms = max([details.get("overallSavingsMs") or 0, *metric])
        saving_bytes = details.get("overallSavingsBytes") or 0
        if audit.get("score") is not None and audit["score"] < 0.9 and (saving_ms >= 50 or saving_bytes >= 20_000):
            opportunities.append(
                {"id": name, "title": audit.get("title", name), "ms": round(saving_ms), "bytes": round(saving_bytes)}
            )
    opportunities.sort(key=lambda o: (-o["ms"], -o["bytes"]))
    return {
        "scores": scores,
        "lab": lab,
        "field": own,
        "origin": field_data(data.get("originLoadingExperience")),
        "opportunities": opportunities[:6],
    }


def run_test(http, url: str, strategy: str, key: str) -> dict:
    """
    One PageSpeed Insights test, retried once when Lighthouse or the quota fails.

    Args:
        http: A requests.Session, or anything with its .request()
        url: The live page
        strategy: mobile or desktop
        key: The API key, or ""

    Returns:
        The summary of the answer

    Raises:
        PageSpeedError: The test failed twice, or the key was refused
    """
    params = {"url": url, "strategy": strategy, "category": CATEGORIES}
    if key:
        params["key"] = key
    for attempt in (1, 2):
        response = http.request("GET", API, params=params, timeout=180)
        if response.status_code < 400:
            return summarize(response.json())
        try:
            message = response.json().get("error", {}).get("message", "")
        except ValueError:
            message = response.text[:200]
        if response.status_code in (400, 403) and "key" in message.lower():
            raise PageSpeedError(f"{STOP} the API key was refused: {message}")
        if response.status_code == 403 and "scope" in message.lower():
            raise PageSpeedError(f"{STOP} the Google sign-in cannot run PageSpeed: run `kpi.py auth` again ({message})")
        if response.status_code == 403 and ("not been used" in message or "disabled" in message):
            raise PageSpeedError(
                f"{STOP} the PageSpeed Insights API is not enabled in the Google Cloud project: enable it ({message})"
            )
        if response.status_code == 429 and "per day" in message.lower():
            raise PageSpeedError(
                f"{STOP} the daily quota is used up"
                + (
                    ""
                    if key
                    else ": without the Google sign-in or a key the quota is shared with everyone; run `kpi.py auth` "
                    "(kpi skill, Step 6)"
                )
            )
        if attempt == 1 and response.status_code in (429, 500, 502, 503, 504):
            time.sleep(RETRY_WAIT)
            continue
        raise PageSpeedError(f"{response.status_code}: {message or 'no message'}")
    raise PageSpeedError("unreachable")


def session():
    import requests

    http = requests.Session()
    http.headers["User-Agent"] = "Montaigne-PageSpeed/1.0"
    return http


def connect(profile: Profile, http=None) -> tuple[object, str, str]:
    """
    How to call the API: with the API key when there is one, else with the Google sign-in of kpi.py.

    Args:
        profile: The blog's profile
        http: A session to use as it is (the tests)

    Returns:
        The session, the key ("" without), and how the calls are authorized: key, sign-in or "" (the shared quota)
    """
    key = api_key(profile)
    if http is not None:
        return http, key, "key" if key else ""
    if key:
        return session(), key, "key"
    from kpi import KpiError, pagespeed_session

    try:
        signed = pagespeed_session(profile)
    except KpiError as e:
        raise PageSpeedError(f"the Google sign-in failed: {e}") from e
    if signed is None:
        return session(), "", ""
    signed.headers["User-Agent"] = "Montaigne-PageSpeed/1.0"
    return signed, "", "sign-in"


# ----------------------------------------------------------------------------------------- pages


def quick_pages(profile: Profile, sitemap: list[str]) -> list[str]:
    """One page per template: the home page, the newest post, and the first other page of the sitemap."""
    base = str(profile.get("blog.url") or "").rstrip("/")
    posts = published_posts(profile)
    chosen = [base + "/"]
    if posts:
        chosen.append(post_url(profile, posts[-1]))
    post_keys = {page_key(post_url(profile, p)) for p in posts}
    for url in sitemap:
        if page_key(url) not in post_keys and page_key(url) != page_key(base + "/"):
            chosen.append(url)
            break
    return list(dict.fromkeys(chosen))


def target_url(profile: Profile, ref: str) -> str:
    """A page to test: a URL as it is, or the live URL of a post by slug."""
    if ref.startswith(("http://", "https://")):
        return ref
    return post_url(profile, find_post(profile, ref))


# ----------------------------------------------------------------------------------------- store


def store_path(profile: Profile) -> Path:
    return profile.path_of("kpi.dir", ".montaigne/kpi") / FILE


def load(profile: Profile) -> dict:
    path = store_path(profile)
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"runs": [], "pages": {}, "origin": []}


def save(profile: Profile, stored: dict) -> Path:
    path = store_path(profile)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(stored, indent=1, ensure_ascii=False), encoding="utf-8")
    return path


def sweep(
    profile: Profile, urls: list[str], strategies: list[str], http=None, workers: int = 4, log=None, kind: str = "sweep"
) -> dict:
    """
    Test the pages, in parallel, and keep each page's results in its history.

    Args:
        profile: The blog's profile
        urls: The live pages
        strategies: mobile, desktop or both
        http: A session (default: a new requests.Session)
        workers: Tests at the same time
        log: Called with a progress line, or None
        kind: sweep, quick or page: what the run was

    Returns:
        The run: when, what was tested, the failures, and the stored data after it
    """
    http, key, how = connect(profile, http)
    jobs = [(url, strategy) for url in urls for strategy in strategies]
    done = 0

    def one(job: tuple[str, str]) -> tuple[str, str, dict | None, str]:
        nonlocal done
        url, strategy = job
        try:
            result, error = run_test(http, url, strategy, key), ""
        except PageSpeedError as e:
            result, error = None, str(e)
        done += 1
        if log and (done == 1 or done % 10 == 0 or done == len(jobs)):
            log(f"Tested {done}/{len(jobs)}…")
        return url, strategy, result, error

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        results = list(pool.map(one, jobs))
    stopped = [error for *_, error in results if error.startswith(STOP)]
    if stopped:
        raise PageSpeedError(stopped[0].removeprefix(STOP).strip())

    stored = load(profile)
    today = datetime.now().isoformat(timespec="seconds")
    by_page: dict[str, dict] = {}
    failed = []
    origin: dict = {}
    for url, strategy, result, error in results:
        if result is None:
            failed.append({"url": url, "strategy": strategy, "error": error})
            continue
        by_page.setdefault(url, {"date": today})[strategy] = {k: v for k, v in result.items() if k != "origin"}
        if result.get("origin") and strategy not in origin:
            origin[strategy] = result["origin"]
    for url, entry in by_page.items():
        stored["pages"].setdefault(url, {"history": []})["history"].append(entry)
    if origin:
        stored["origin"].append({"date": today, **origin})
    run = {
        "date": today,
        "kind": kind,
        "pages": len(urls),
        "strategies": strategies,
        "tested": len(jobs) - len(failed),
        "failed": failed,
        "keyed": bool(how),
        "authorized": how,
    }
    stored["runs"].append(run)
    save(profile, stored)
    return {"run": run, "stored": stored, "urls": urls}


def origin_now(profile: Profile, http=None) -> dict:
    """
    The Core Web Vitals of the whole site now (the origin's 28 days of real users), mobile and desktop.

    Used by kpi.py fetch to keep them with the month. Tests the home page once per strategy: every answer carries
    the origin's field data.
    """
    http, key, _ = connect(profile, http)
    home = str(profile.get("blog.url") or "").rstrip("/") + "/"
    found: dict = {"checked": date.today().isoformat()}
    for strategy in STRATEGIES:
        found[strategy] = run_test(http, home, strategy, key).get("origin")
    return found


# ---------------------------------------------------------------------------------------- report


def _kb(size: int) -> str:
    return f"{size / 1_000_000:.1f} MB" if size >= 1_000_000 else f"{round(size / 1000)} KB"


def _ms(value) -> str:
    return "—" if value is None else f"{value / 1000:.1f} s" if value >= 1000 else f"{round(value)} ms"


def _metric(key: str, value) -> str:
    if value is None:
        return "—"
    shown = f"{value:.2f}" if key == "cls" else _ms(value)
    mark = {"good": "✅", "needs improvement": "🟡", "poor": "🔴"}.get(rating(key, value) or "", "")
    return f"{shown} {mark}".strip()


def regressions(stored: dict) -> list[dict]:
    """Pages whose performance score fell, or whose real users' rating got worse, since their previous test."""
    found = []
    for url, page in stored["pages"].items():
        history = page["history"]
        if len(history) < 2:
            continue
        now, before = history[-1], history[-2]
        for strategy in STRATEGIES:
            a, b = now.get(strategy), before.get(strategy)
            if not a or not b:
                continue
            score, old = a["scores"].get("performance"), b["scores"].get("performance")
            if score is not None and old is not None and old - score >= REGRESSION_POINTS:
                found.append({"url": url, "strategy": strategy, "what": "performance", "from": old, "to": score})
            order = ["good", "needs improvement", "poor"]
            for metric in ("lcp_ms", "inp_ms", "cls"):
                x, y = (a.get("field") or {}).get(metric), (b.get("field") or {}).get(metric)
                if x is not None and y is not None and order.index(rating(metric, x)) > order.index(rating(metric, y)):
                    found.append({"url": url, "strategy": strategy, "what": metric, "from": y, "to": x})
    return found


def analyse(stored: dict, urls: list[str] | None = None) -> dict:
    """The latest results of the pages (all, or those given): slowest first, opportunities, regressions."""
    latest = []
    for url, page in stored["pages"].items():
        if urls is not None and url not in urls:
            continue
        entry = page["history"][-1]
        latest.append({"url": url, "date": entry["date"], **{s: entry.get(s) for s in STRATEGIES}})

    def score(item: dict, strategy: str) -> int:
        return ((item.get(strategy) or {}).get("scores") or {}).get("performance", 101)

    latest.sort(key=lambda item: (score(item, "mobile"), score(item, "desktop")))
    common: dict[str, dict] = {}
    for item in latest:
        for strategy in STRATEGIES:
            for o in (item.get(strategy) or {}).get("opportunities", []):
                entry = common.setdefault(o["id"], {"title": o["title"], "pages": set(), "ms": 0, "bytes": 0})
                entry["pages"].add(item["url"])
                entry["ms"] += o["ms"]
                entry["bytes"] += o.get("bytes", 0)
    opportunities = sorted(
        (
            {"id": k, "title": v["title"], "pages": len(v["pages"]), "ms": v["ms"], "bytes": v["bytes"]}
            for k, v in common.items()
        ),
        key=lambda o: (-o["pages"], -o["ms"]),
    )
    medians = {}
    for strategy in STRATEGIES:
        values = [score(i, strategy) for i in latest if score(i, strategy) <= 100]
        medians[strategy] = round(median(values)) if values else None
    return {
        "pages": latest,
        "medians": medians,
        "opportunities": opportunities,
        "regressions": regressions(stored),
        "origin": stored["origin"][-1] if stored.get("origin") else None,
        "origin_before": stored["origin"][-2] if len(stored.get("origin") or []) > 1 else None,
        "with_field_data": sum(1 for i in latest if any((i.get(s) or {}).get("field") for s in STRATEGIES)),
    }


def render(result: dict, limit: int = 20) -> str:
    """The sweep as Markdown."""
    run = result["run"]
    a = analyse(result["stored"], result["urls"])
    out = [f"# PageSpeed — {run['date'][:10]}", ""]
    out.append(
        f"{run['pages']} pages, {' and '.join(run['strategies'])}: {run['tested']} tests"
        + (f", {len(run['failed'])} failed" if run["failed"] else "")
        + ". Median performance score: "
        + ", ".join(f"{s} {a['medians'][s]}" for s in STRATEGIES if a["medians"].get(s) is not None)
        + "."
    )
    if not run["keyed"]:
        out += [
            "",
            "> Neither the Google sign-in nor an API key: the shared quota may refuse a full sweep. Run "
            "`kpi.py auth` (kpi skill, Step 6).",
        ]

    origin = a["origin"]
    out += ["", "## The whole site, real users (28 days, 75th percentile)", ""]
    if origin and any(origin.get(s) for s in STRATEGIES):
        before = a["origin_before"] or {}
        out += ["| | LCP | INP | CLS | Overall |", "| --- | --- | --- | --- | --- |"]
        for strategy in STRATEGIES:
            data = origin.get(strategy) or {}
            if not data:
                continue
            row = [_metric(m, data.get(m)) for m in ("lcp_ms", "inp_ms", "cls")]
            old = before.get(strategy) or {}
            if old:
                row = [
                    r + (f" (was {_metric(m, old.get(m)).split()[0]})" if old.get(m) != data.get(m) else "")
                    for r, m in zip(row, ("lcp_ms", "inp_ms", "cls"))
                ]
            out.append(f"| {strategy} | {' | '.join(row)} | {data.get('overall') or '—'} |")
        out += ["", "Good: LCP up to 2.5 s, INP up to 200 ms, CLS up to 0.1, for three visits in four."]
    else:
        out.append("Too little traffic for Chrome's field data: only the lab tests below.")

    if a["regressions"]:
        out += ["", "## Slower since the last test", ""]
        for r in a["regressions"]:
            if r["what"] == "performance":
                out.append(f"- {page_key(r['url'])} ({r['strategy']}): performance {r['from']} → {r['to']}")
            else:
                out.append(
                    f"- {page_key(r['url'])} ({r['strategy']}): real users' {r['what'].split('_')[0].upper()} "
                    f"{_metric(r['what'], r['from'])} → {_metric(r['what'], r['to'])}"
                )

    out += [
        "",
        "## Slowest pages",
        "",
        "Lab test of one load: performance score and metrics on a mobile phone (desktop score after the slash); "
        "real users' LCP, INP and CLS where the page has enough traffic.",
        "",
        "| Page | Score m/d | LCP | CLS | TBT | Real users (LCP · INP · CLS) |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for item in a["pages"][:limit]:
        mobile, desktop = item.get("mobile") or {}, item.get("desktop") or {}
        scores = (
            f"{mobile.get('scores', {}).get('performance', '—')}/{desktop.get('scores', {}).get('performance', '—')}"
        )
        lab = mobile.get("lab") or desktop.get("lab") or {}
        field = mobile.get("field") or desktop.get("field")
        real = (
            " · ".join(_metric(m, field.get(m)) for m in ("lcp_ms", "inp_ms", "cls")) if field else "too little traffic"
        )
        out.append(
            f"| {page_key(item['url'])} | {scores} | {_metric('lcp_ms', lab.get('lcp_ms'))} | "
            f"{_metric('cls', lab.get('cls'))} | {_ms(lab.get('tbt_ms'))} | {real} |"
        )
    if len(a["pages"]) > limit:
        out.append(f"| … {len(a['pages']) - limit} more (`--json`) | | | | | |")

    if a["opportunities"]:
        out += ["", "## What slows the pages", ""]
        many = max(3, len(a["pages"]) // 2)
        for o in a["opportunities"][:10]:
            where = "most pages: the theme" if o["pages"] >= many else f"{o['pages']} page" + "s" * (o["pages"] > 1)
            saves = [f"{_ms(o['ms'])} to save" for _ in [0] if o["ms"]]
            saves += [f"{_kb(o['bytes'])} less to download" for _ in [0] if o.get("bytes")]
            out.append(f"- **{o['title']}** — on {where}; {', '.join(saves) or 'little to save'} in all")
    if run["failed"]:
        out += ["", "## Not tested", ""]
        out += [f"- {page_key(f['url'])} ({f['strategy']}): {f['error']}" for f in run["failed"][:20]]
    return "\n".join(out).rstrip() + "\n"


# ------------------------------------------------------------------------------------------ main


def _option(args: list[str], name: str, default: str) -> str:
    return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else default


def main() -> None:
    args = sys.argv[1:]
    profile = load_profile_or_exit()
    strategy = _option(args, "--strategy", "both")
    strategies = STRATEGIES if strategy == "both" else [strategy]
    workers = int(_option(args, "--workers", "4"))
    values = {_option(args, o, "") for o in ("--strategy", "--workers")}
    positional = [a for a in args if not a.startswith("--") and a not in values]
    log = lambda line: print(line, file=sys.stderr)  # noqa: E731
    try:
        if positional[:1] == ["report"]:
            stored = load(profile)
            if not stored["runs"]:
                raise PageSpeedError("no test stored yet: run pagespeed.py first")
            result = {"run": stored["runs"][-1], "stored": stored, "urls": None}
        else:
            if positional:
                urls, kind = [target_url(profile, positional[0])], "page"
            else:
                from kpi import KpiError, sitemap_urls

                try:
                    sitemap = sitemap_urls(profile)
                except KpiError as e:
                    raise PageSpeedError(str(e)) from e
                urls, kind = (quick_pages(profile, sitemap), "quick") if "--quick" in args else (sitemap, "sweep")
            log(f"Testing {len(urls)} pages, {' and '.join(strategies)}…")
            result = sweep(profile, urls, strategies, workers=workers, log=log, kind=kind)
        if "--json" in args:
            print(json.dumps({"run": result["run"], **analyse(result["stored"], result["urls"])}, indent=2))
        else:
            print(render(result))
    except (PageSpeedError, FileNotFoundError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
