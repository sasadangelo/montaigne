#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6", "google-auth>=2.29", "google-auth-oauthlib>=1.2", "requests>=2.31"]
# ///
"""
kpi.py — the blog's monthly KPIs from Google Analytics 4 and Search Console.

For a month it reads, with read-only access:

- Analytics (GA4 Data API): views, users and reading time per page, scrolls to the end, sessions by
  channel and source, and the sources of the sessions that landed on each post;
- Search Console (Search Analytics API): clicks, impressions, CTR and position per page, per query
  and per page and query.

Each month is kept in <kpi.dir>/YYYY-MM.json with an analysis that compares it with the previous
month and the same month last year: decaying posts (losing clicks), opportunities (queries with many
impressions and few clicks, pages ranking 8 to 20), and the traffic of the channels each post was
promoted on (the roadmap's distributed flags). The report is written next to it as YYYY-MM.md.

Credentials stay outside the repository: an OAuth client for a desktop app (the author signs in once
with `auth`) or a service account key, by default in ~/.config/montaigne/google/. A path inside the
blog's repository is refused.

Usage:
  uv run kpi.py auth                     # sign in with the OAuth client (opens the browser)
  uv run kpi.py check                    # what the credentials can read: GA4 properties, Search Console sites
  uv run kpi.py fetch [--month YYYY-MM]  # read a month (default: the last complete one) and its comparisons
  uv run kpi.py report [--month YYYY-MM] [--json]   # the analysis again, from the stored months
"""

import json
import os
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote, urlparse
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from montaigne_posts import kpi_months, load_kpi, page_key, post_key, published_posts  # noqa: E402
from montaigne_profile import Profile, load_profile_or_exit  # noqa: E402

SCOPES = [
    "https://www.googleapis.com/auth/analytics.readonly",
    "https://www.googleapis.com/auth/webmasters.readonly",
]
DEFAULT_CREDENTIALS = "~/.config/montaigne/google/credentials.json"
GA4 = "https://analyticsdata.googleapis.com/v1beta/properties/{property}:runReport"
GA4_ADMIN = "https://analyticsadmin.googleapis.com/v1beta/accountSummaries"
GSC = "https://searchconsole.googleapis.com/webmasters/v3/sites/{site}/searchAnalytics/query"
GSC_SITES = "https://searchconsole.googleapis.com/webmasters/v3/sites"

DECAY_MIN_CLICKS = 10  # a post must have had this many clicks in the month it is compared with
DECAY_DROP = -25  # percent: a drop at least this large is decay
OPPORTUNITY_MIN_IMPRESSIONS = 100
OPPORTUNITY_MAX_CTR = 0.01
STRIKING_MIN_IMPRESSIONS = 50
STRIKING_POSITIONS = (8.0, 20.0)  # page 1 bottom to page 2: a better title or a few links can lift them

# Where a session comes from, by source (utm_source or referrer host), mapped to the profile's channels.
SOURCE_CHANNELS = {
    "twitter": ["t.co", "twitter.com", "x.com", "twitter", "x"],
    "linkedin": ["linkedin.com", "lnkd.in", "linkedin", "com.linkedin.android"],
    "facebook": ["facebook.com", "l.facebook.com", "lm.facebook.com", "fb", "facebook"],
    "instagram": ["instagram.com", "l.instagram.com", "instagram"],
    "medium": ["medium.com", "medium"],
    "substack": ["substack.com", "substack"],
    "reddit": ["reddit.com", "out.reddit.com", "reddit"],
    "hacker news": ["news.ycombinator.com", "hn"],
    "dev.to": ["dev.to"],
    "youtube": ["youtube.com", "youtu.be", "youtube"],
    "telegram": ["t.me", "telegram", "telegram.org"],
    "whatsapp": ["whatsapp", "wa.me", "l.wl.co", "whatsapp.com"],
    "mastodon": ["mastodon.social", "mastodon"],
    "bluesky": ["bsky.app", "bluesky"],
}
GROUP_CHANNELS = {
    "Organic Search": "search",
    "Direct": "direct",
    "Email": "email",
    "Referral": "referral",
    "Organic Social": "other social",
    "Organic Video": "video",
}


class KpiError(Exception):
    """A setting, the credentials or a Google API refused the request."""


# ------------------------------------------------------------------------------------------ months


def last_complete_month(today: date | None = None) -> str:
    first = (today or date.today()).replace(day=1)
    return (first - timedelta(days=1)).strftime("%Y-%m")


def shift(month: str, months: int) -> str:
    year, number = map(int, month.split("-"))
    index = year * 12 + number - 1 + months
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def period(month: str) -> tuple[str, str]:
    """The first and last day of a month, as the APIs want them."""
    first = date.fromisoformat(month + "-01")
    last = date.fromisoformat(shift(month, 1) + "-01") - timedelta(days=1)
    return first.isoformat(), last.isoformat()


# ------------------------------------------------------------------------------------ credentials


def credentials_path(profile: Profile) -> Path:
    """The credentials file: MONTAIGNE_GOOGLE_CREDENTIALS, kpi.credentials, or the default; never in the repo."""
    raw = os.environ.get("MONTAIGNE_GOOGLE_CREDENTIALS") or str(profile.get("kpi.credentials") or DEFAULT_CREDENTIALS)
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = (Path.home() / path).resolve()
    path = path.resolve()
    root = profile.root.resolve()
    if path == root or root in path.parents:
        raise KpiError(
            f"the credentials file {path} is inside the blog's repository: move it out, for example to "
            f"{Path(DEFAULT_CREDENTIALS).expanduser()}, and set kpi.credentials to that path"
        )
    return path


def token_path(credentials: Path) -> Path:
    return credentials.with_name("token.json")


def _write_private(path: Path, text: str) -> None:
    """Write a file only its owner can read, in a folder only its owner can open."""
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(text)
    os.chmod(path, 0o600)


def _kind(credentials: Path) -> str:
    if not credentials.is_file():
        raise KpiError(
            f"no credentials at {credentials}. Create an OAuth client ID (Desktop app) or a service account in "
            "Google Cloud, download its JSON there (see the kpi skill's setup), or set kpi.credentials"
        )
    try:
        data = json.loads(credentials.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise KpiError(f"cannot read {credentials}: {e}") from e
    if data.get("type") == "service_account":
        return "service account"
    if "installed" in data:
        return "oauth"
    raise KpiError(f"{credentials} is neither an OAuth client for a desktop app nor a service account key")


def authorize(profile: Profile) -> str:
    """Sign in with the OAuth client in the browser and keep the token next to the client file."""
    from google_auth_oauthlib.flow import InstalledAppFlow

    credentials = credentials_path(profile)
    if _kind(credentials) == "service account":
        return f"{credentials} is a service account key: no sign-in needed (add its e-mail to GA4 and Search Console)"
    flow = InstalledAppFlow.from_client_secrets_file(str(credentials), SCOPES)
    creds = flow.run_local_server(port=0, open_browser=True)
    _write_private(token_path(credentials), creds.to_json())
    return f"Signed in. The token is in {token_path(credentials)} (readable only by you)."


def session(profile: Profile):
    """An authorized HTTP session for the two APIs, read-only."""
    from google.auth.transport.requests import AuthorizedSession, Request

    credentials = credentials_path(profile)
    if _kind(credentials) == "service account":
        from google.oauth2 import service_account

        creds = service_account.Credentials.from_service_account_file(str(credentials), scopes=SCOPES)
        return AuthorizedSession(creds)
    from google.oauth2.credentials import Credentials

    token = token_path(credentials)
    if not token.is_file():
        raise KpiError("not signed in yet: run `uv run kpi.py auth` in a terminal once")
    creds = Credentials.from_authorized_user_file(str(token), SCOPES)
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            _write_private(token, creds.to_json())
        else:
            raise KpiError("the sign-in expired: run `uv run kpi.py auth` again")
    return AuthorizedSession(creds)


# ------------------------------------------------------------------------------------------- APIs


def _call(http, method: str, url: str, body: dict | None = None) -> dict:
    response = http.request(method, url, json=body, timeout=60)
    if response.status_code >= 400:
        try:
            message = response.json().get("error", {}).get("message", response.text)
        except ValueError:
            message = response.text
        hint = ""
        if response.status_code == 403 and ("has not been used" in message or "disabled" in message):
            hint = " Enable the API in the Google Cloud project of the credentials."
        elif response.status_code == 403:
            hint = " Give the account read access to the property (GA4: Viewer; Search Console: a user)."
        raise KpiError(f"{urlparse(url).netloc} answered {response.status_code}: {message}.{hint}")
    return response.json()


def ga4_report(http, property_id: str, start: str, end: str, dimensions: list[str], metrics: list[str], **extra):
    """One GA4 report as rows of plain values: dimension names to strings, metric names to numbers."""
    body = {
        "dateRanges": [{"startDate": start, "endDate": end}],
        "dimensions": [{"name": d} for d in dimensions],
        "metrics": [{"name": m} for m in metrics],
        "limit": 100000,
        **extra,
    }
    data = _call(http, "POST", GA4.format(property=property_id), body)
    rows = []
    for row in data.get("rows", []):
        item: dict = {d: v.get("value", "") for d, v in zip(dimensions, row.get("dimensionValues", []))}
        for m, v in zip(metrics, row.get("metricValues", [])):
            number = float(v.get("value") or 0)
            item[m] = int(number) if number.is_integer() else number
        rows.append(item)
    return rows


def gsc_query(http, site: str, start: str, end: str, dimensions: list[str]) -> list[dict]:
    """Search Console rows for a period, every page of them."""
    rows, start_row, limit = [], 0, 25000
    while True:
        body = {
            "startDate": start,
            "endDate": end,
            "dimensions": dimensions,
            "type": "web",
            "rowLimit": limit,
            "startRow": start_row,
        }
        data = _call(http, "POST", GSC.format(site=quote(site, safe="")), body)
        batch = data.get("rows", [])
        for row in batch:
            item = {d: k for d, k in zip(dimensions, row.get("keys", []))}
            item.update(
                clicks=int(row.get("clicks", 0)),
                impressions=int(row.get("impressions", 0)),
                ctr=round(float(row.get("ctr", 0)), 4),
                position=round(float(row.get("position", 0)), 1),
            )
            rows.append(item)
        if len(batch) < limit:
            return rows
        start_row += limit


def fetch_month(http, profile: Profile, month: str) -> dict:
    """Every figure of a month, from both APIs."""
    start, end = period(month)
    data: dict = {
        "month": month,
        "period": {"start": start, "end": end},
        "fetched": datetime.now().isoformat(timespec="seconds"),
    }
    property_id = str(profile.get("kpi.ga4_property") or "").strip()
    if property_id:
        property_id = property_id.removeprefix("properties/")
        data["ga4"] = {
            "property": property_id,
            "totals": (
                ga4_report(
                    http,
                    property_id,
                    start,
                    end,
                    [],
                    ["sessions", "totalUsers", "screenPageViews", "engagedSessions", "userEngagementDuration"],
                )
                or [{}]
            )[0],
            "pages": ga4_report(
                http,
                property_id,
                start,
                end,
                ["pagePath"],
                ["screenPageViews", "totalUsers", "userEngagementDuration"],
            ),
            "scrolls": ga4_report(
                http,
                property_id,
                start,
                end,
                ["pagePath"],
                ["eventCount"],
                dimensionFilter={"filter": {"fieldName": "eventName", "stringFilter": {"value": "scroll"}}},
            ),
            "channels": ga4_report(http, property_id, start, end, ["sessionDefaultChannelGroup"], ["sessions"]),
            "sources": ga4_report(
                http,
                property_id,
                start,
                end,
                ["sessionSource", "sessionMedium", "sessionDefaultChannelGroup"],
                ["sessions", "engagedSessions"],
            ),
            "landing": ga4_report(
                http,
                property_id,
                start,
                end,
                ["landingPage", "sessionSource", "sessionDefaultChannelGroup"],
                ["sessions"],
            ),
        }
    site = str(profile.get("kpi.search_console") or "").strip()
    if site:
        totals = gsc_query(http, site, start, end, [])
        data["search_console"] = {
            "site": site,
            "totals": totals[0] if totals else {"clicks": 0, "impressions": 0, "ctr": 0, "position": 0},
            "pages": gsc_query(http, site, start, end, ["page"]),
            "queries": gsc_query(http, site, start, end, ["query"]),
            "page_queries": gsc_query(http, site, start, end, ["page", "query"]),
        }
    if "ga4" not in data and "search_console" not in data:
        raise KpiError("set kpi.ga4_property and/or kpi.search_console in .montaigne/profile.yml (run check)")
    return data


def check(profile: Profile) -> str:
    """What the credentials can read, so the profile can name the right property and site."""
    credentials = credentials_path(profile)
    out = [f"Credentials: {credentials} ({_kind(credentials)})"]
    http = session(profile)
    try:
        summaries = _call(http, "GET", GA4_ADMIN + "?pageSize=200").get("accountSummaries", [])
        out.append("GA4 properties (kpi.ga4_property is the number):")
        for account in summaries:
            for prop in account.get("propertySummaries", []):
                out.append(
                    f"- {prop.get('property', '').removeprefix('properties/')}: {prop.get('displayName')} "
                    f"(account {account.get('displayName')})"
                )
        if not summaries:
            out.append("- none: give the account Viewer access to the GA4 property")
    except KpiError as e:
        out.append(f"GA4 properties: cannot list them ({e}). The Admin API may be off; the Data API may still work.")
    sites = _call(http, "GET", GSC_SITES).get("siteEntry", [])
    out.append("Search Console sites (kpi.search_console is the siteUrl):")
    out += [f"- {s.get('siteUrl')} ({s.get('permissionLevel')})" for s in sites] or [
        "- none: add the account as a user of the Search Console property"
    ]
    out.append(
        f"Profile: kpi.ga4_property = {profile.get('kpi.ga4_property') or '(not set)'}, "
        f"kpi.search_console = {profile.get('kpi.search_console') or '(not set)'}"
    )
    folder = profile.path_of("kpi.dir", ".montaigne/kpi")
    ignored = subprocess.run(
        ["git", "-C", str(profile.root), "check-ignore", "-q", str(folder / "x.json")], capture_output=True
    )
    if ignored.returncode == 1:
        out.append(f"Note: {folder.relative_to(profile.root)}/ is not in .gitignore: the figures would be committed.")
    return "\n".join(out)


# --------------------------------------------------------------------------------------- analysis


def source_channel(source: str, group: str, extra: dict[str, list[str]] | None = None) -> str:
    """The channel a session came from: a social network or site by its source, else its GA4 channel group."""
    value = source.lower().strip()
    host = value.removeprefix("www.").removeprefix("m.")
    for channel, names in {**SOURCE_CHANNELS, **(extra or {})}.items():
        for name in names:
            if host == name or host.endswith("." + name):
                return channel
    if group in GROUP_CHANNELS:
        return GROUP_CHANNELS[group]
    if group.startswith("Paid"):
        return "paid"
    return group.lower() or "other"


def _extra_sources(profile: Profile) -> dict[str, list[str]]:
    """The hosts of the blog's own channels: a Substack or Medium publication with its own domain."""
    found: dict[str, list[str]] = {}
    for channel in ("substack", "medium"):
        url = str(profile.get(f"channels.{channel}.url") or "")
        host = urlparse(url).netloc.lower().removeprefix("www.")
        if host:
            found[channel] = SOURCE_CHANNELS.get(channel, []) + [host]
    return found


def _promoted(profile: Profile) -> dict[str, list[str]]:
    """The channels each post was distributed on, from the roadmap, by slug."""
    path = profile.roadmap_path
    if not path.is_file():
        return {}
    entries = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    if isinstance(entries, dict):
        entries = entries.get("posts") or entries.get("entries") or []
    return {
        str(e.get("slug") or e.get("id")): [c for c, done in (e.get("distributed") or {}).items() if done]
        for e in entries
        if isinstance(e, dict)
    }


def _change(now: float, before: float | None) -> int | None:
    if not before:
        return None
    return round((now - before) / before * 100)


@dataclass
class Month:
    """A stored month, indexed by page."""

    data: dict

    def gsc_pages(self) -> dict[str, dict]:
        return {page_key(r["page"]): r for r in self.data.get("search_console", {}).get("pages", [])}

    def ga_pages(self) -> dict[str, dict]:
        pages: dict[str, dict] = defaultdict(lambda: {"screenPageViews": 0, "totalUsers": 0, "duration": 0.0})
        for r in self.data.get("ga4", {}).get("pages", []):
            page = pages[page_key(r["pagePath"])]
            page["screenPageViews"] += r.get("screenPageViews", 0)
            page["totalUsers"] += r.get("totalUsers", 0)
            page["duration"] += r.get("userEngagementDuration", 0)
        return pages

    def scrolls(self) -> dict[str, int]:
        found: dict[str, int] = defaultdict(int)
        for r in self.data.get("ga4", {}).get("scrolls", []):
            found[page_key(r["pagePath"])] += r.get("eventCount", 0)
        return found

    def totals(self) -> dict:
        ga = self.data.get("ga4", {}).get("totals", {})
        sc = self.data.get("search_console", {}).get("totals", {})
        return {
            "sessions": ga.get("sessions"),
            "users": ga.get("totalUsers"),
            "views": ga.get("screenPageViews"),
            "engagement_rate": round(ga["engagedSessions"] / ga["sessions"], 3) if ga.get("sessions") else None,
            "clicks": sc.get("clicks"),
            "impressions": sc.get("impressions"),
            "ctr": sc.get("ctr"),
            "position": sc.get("position"),
        }


def analyse(profile: Profile, data: dict) -> dict:
    """
    The month's analysis: per post, channels, decay against the previous month and last year, opportunities.

    Args:
        profile: The blog's profile
        data: The month as fetch_month returned it

    Returns:
        The analysis, stored under "analysis"
    """
    month = data["month"]
    now = Month(data)
    previous = load_kpi(profile, shift(month, -1))
    year_ago = load_kpi(profile, shift(month, -12))
    before = Month(previous) if previous else None
    last_year = Month(year_ago) if year_ago else None
    posts = {post_key(profile, p): p for p in published_posts(profile)}
    gsc, ga, scrolls = now.gsc_pages(), now.ga_pages(), now.scrolls()
    extra = _extra_sources(profile)
    promoted = _promoted(profile)

    landing: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for r in data.get("ga4", {}).get("landing", []):
        channel = source_channel(r.get("sessionSource", ""), r.get("sessionDefaultChannelGroup", ""), extra)
        landing[page_key(r["landingPage"])][channel] += r.get("sessions", 0)

    per_post = []
    for key, post in posts.items():
        g, s = ga.get(key, {}), gsc.get(key, {})
        views = g.get("screenPageViews", 0)
        channels = dict(sorted(landing.get(key, {}).items(), key=lambda kv: -kv[1]))
        on = promoted.get(post.slug, [])
        per_post.append(
            {
                "slug": post.slug,
                "title": post.title,
                "page": key,
                "views": views,
                "users": g.get("totalUsers", 0),
                "reading_seconds": round(g.get("duration", 0) / views) if views else 0,
                "read_to_end": round(scrolls.get(key, 0) / views, 2) if views else None,
                "clicks": s.get("clicks", 0),
                "impressions": s.get("impressions", 0),
                "ctr": s.get("ctr", 0),
                "position": s.get("position"),
                "channels": channels,
                "promoted_on": {c: channels.get(c, 0) for c in on},
            }
        )
    per_post.sort(key=lambda p: (-p["views"], -p["clicks"]))

    decay = []
    if before or last_year:
        old_month = before.gsc_pages() if before else {}
        old_year = last_year.gsc_pages() if last_year else {}
        for item in per_post:
            key, clicks = item["page"], item["clicks"]
            prev = old_month.get(key, {}).get("clicks")
            ago = old_year.get(key, {}).get("clicks")
            change_month = _change(clicks, prev)
            change_year = _change(clicks, ago)
            month_drop = prev is not None and prev >= DECAY_MIN_CLICKS and (change_month or 0) <= DECAY_DROP
            year_drop = ago is not None and ago >= DECAY_MIN_CLICKS and (change_year or 0) <= DECAY_DROP
            if month_drop or year_drop:
                decay.append(
                    {
                        "slug": item["slug"],
                        "title": item["title"],
                        "page": key,
                        "clicks": clicks,
                        "previous_month": prev,
                        "change_month": change_month,
                        "year_ago": ago,
                        "change_year": change_year,
                        "lost": max((prev or 0) - clicks, (ago or 0) - clicks),
                        "both": month_drop and year_drop,
                    }
                )
        decay.sort(key=lambda d: (not d["both"], -d["lost"]))

    best_page: dict[str, dict] = {}
    by_page: dict[str, list[dict]] = defaultdict(list)
    for r in data.get("search_console", {}).get("page_queries", []):
        if r["query"] not in best_page or r["impressions"] > best_page[r["query"]]["impressions"]:
            best_page[r["query"]] = r
        by_page[page_key(r["page"])].append(r)
    low_ctr = [
        {**q, "page": page_key(best_page[q["query"]]["page"]) if q["query"] in best_page else None}
        for q in data.get("search_console", {}).get("queries", [])
        if q["impressions"] >= OPPORTUNITY_MIN_IMPRESSIONS and q["ctr"] < OPPORTUNITY_MAX_CTR
    ]
    low_ctr.sort(key=lambda q: -q["impressions"])
    low, high = STRIKING_POSITIONS
    striking = []
    for key, row in gsc.items():
        if low <= (row.get("position") or 0) <= high and row["impressions"] >= STRIKING_MIN_IMPRESSIONS:
            queries = sorted(by_page.get(key, []), key=lambda r: -r["impressions"])
            post = posts.get(key)
            striking.append(
                {
                    "slug": post.slug if post else None,
                    "page": key,
                    "position": row["position"],
                    "impressions": row["impressions"],
                    "clicks": row["clicks"],
                    "queries": [
                        {k: q[k] for k in ("query", "impressions", "clicks", "position")}
                        for q in queries
                        if low <= q["position"] <= high
                    ][:5],
                }
            )
    striking.sort(key=lambda s: -s["impressions"])

    channels: dict[str, int] = defaultdict(int)
    for r in data.get("ga4", {}).get("sources", []):
        channels[source_channel(r.get("sessionSource", ""), r.get("sessionDefaultChannelGroup", ""), extra)] += r[
            "sessions"
        ]
    channels_before: dict[str, int] = defaultdict(int)
    for r in (previous or {}).get("ga4", {}).get("sources", []):
        channels_before[source_channel(r.get("sessionSource", ""), r.get("sessionDefaultChannelGroup", ""), extra)] += (
            r["sessions"]
        )

    totals = now.totals()
    compare = {
        "previous_month": before.totals() if before else None,
        "year_ago": last_year.totals() if last_year else None,
    }
    trend = []
    for path in kpi_months(profile)[-12:]:
        stored = json.loads(path.read_text(encoding="utf-8")) if path.stem != month else data
        trend.append({"month": path.stem, **Month(stored).totals()})
    if month not in [t["month"] for t in trend]:
        trend.append({"month": month, **totals})
    trend.sort(key=lambda t: t["month"])

    return {
        "totals": totals,
        "compare": compare,
        "trend": trend[-12:],
        "channels": [
            {"channel": c, "sessions": n, "change_month": _change(n, channels_before.get(c)) if previous else None}
            for c, n in sorted(channels.items(), key=lambda kv: -kv[1])
        ],
        "posts": per_post,
        "top_queries": sorted(data.get("search_console", {}).get("queries", []), key=lambda q: -q["clicks"])[:25],
        "decay": decay,
        "opportunities": {"low_ctr_queries": low_ctr[:25], "striking_distance": striking[:25]},
        "notes": [
            n
            for n in (
                None if previous else f"{shift(month, -1)} is not stored: no comparison with the previous month.",
                None if year_ago else f"{shift(month, -12)} is not stored: no comparison with last year.",
                None if "ga4" in data else "No GA4 property in the profile: visits and reading are missing.",
                None if "search_console" in data else "No Search Console site in the profile: search is missing.",
            )
            if n
        ],
    }


# ----------------------------------------------------------------------------------------- report


def _pct(value: int | None) -> str:
    return f"{value:+d}%" if isinstance(value, int) else "—"


def _num(value) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.1%}" if value < 1 else f"{value:.1f}"
    return f"{value:,}"


def render(data: dict, limit: int = 15) -> str:
    a = data["analysis"]
    t = a["totals"]
    prev, ago = a["compare"]["previous_month"] or {}, a["compare"]["year_ago"] or {}
    out = [f"# KPIs — {data['month']}", ""]
    out += [f"> {n}" for n in a["notes"]] + ([""] if a["notes"] else [])
    out += ["## Totals", "", "| | This month | vs previous month | vs last year |", "| --- | --- | --- | --- |"]
    for key, label in (
        ("sessions", "Sessions"),
        ("users", "Users"),
        ("views", "Views"),
        ("engagement_rate", "Engaged sessions"),
        ("clicks", "Search clicks"),
        ("impressions", "Search impressions"),
        ("ctr", "Search CTR"),
        ("position", "Average position"),
    ):
        if t.get(key) is None:
            continue
        both = []
        for old in (prev, ago):
            value = old.get(key)
            if value is None:
                both.append("—")
            elif key in ("engagement_rate", "ctr"):
                both.append(f"{(t[key] - value) * 100:+.1f} pt")
            elif key == "position":
                both.append(f"{t[key] - value:+.1f}")
            else:
                both.append(_pct(_change(t[key], value)))
        out.append(f"| {label} | {_num(t[key])} | {both[0]} | {both[1]} |")

    if len(a["trend"]) > 1:
        out += [
            "",
            "## Months stored",
            "",
            "| Month | Sessions | Views | Clicks | Impressions |",
            "| --- | --- | --- | --- | --- |",
        ]
        out += [
            f"| {m['month']} | {_num(m['sessions'])} | {_num(m['views'])} | {_num(m['clicks'])} | "
            f"{_num(m['impressions'])} |"
            for m in a["trend"]
        ]

    if a["channels"]:
        out += ["", "## Traffic sources", "", "| Channel | Sessions | vs previous month |", "| --- | --- | --- |"]
        out += [f"| {c['channel']} | {_num(c['sessions'])} | {_pct(c['change_month'])} |" for c in a["channels"]]

    out += [
        "",
        "## Posts",
        "",
        "| Post | Views | Reading | Read to the end | Clicks | Impressions | CTR | Position | Sessions by source |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for p in [p for p in a["posts"] if p["views"] or p["impressions"]][:limit]:
        # The post's main sources, and every channel it was promoted on (★), even when it brought nobody.
        shown = list(p["channels"].items())[:3] + [
            (c, n) for c, n in p["promoted_on"].items() if c not in p["channels"]
        ]
        shown += [(c, n) for c, n in p["promoted_on"].items() if c in p["channels"] and (c, n) not in shown]
        sources = ", ".join(f"{c} {n}" + ("★" if c in p["promoted_on"] else "") for c, n in shown) or "—"
        end = f"{p['read_to_end']:.0%}" if p["read_to_end"] is not None else "—"
        reading = f"{p['reading_seconds'] // 60}:{p['reading_seconds'] % 60:02d}" if p["views"] else "—"
        out.append(
            f"| `{p['slug']}` | {_num(p['views'])} | {reading} | {end} | {_num(p['clicks'])} | "
            f"{_num(p['impressions'])} | {p['ctr']:.1%} | {_num(p['position'])} | {sources} |"
        )
    out += ["", "★ a channel the post was promoted on (the roadmap's distributed flags)."]
    quiet = [p for p in a["posts"] if not p["views"] and not p["impressions"]]
    if quiet:
        out += ["", f"{len(quiet)} posts had no views and no search impressions this month."]

    out += ["", "## Decaying posts", ""]
    if a["decay"]:
        out += ["Posts that lost clicks: refresh them first (/montaigne:refresh <slug>).", ""]
        out += [
            f"- `{d['slug']}` — {d['clicks']} clicks; {_pct(d['change_month'])} vs the previous month "
            f"({_num(d['previous_month'])}), {_pct(d['change_year'])} vs last year ({_num(d['year_ago'])})"
            for d in a["decay"][:limit]
        ]
    else:
        out.append("None." if (prev or ago) else "No earlier month stored to compare with.")

    out += ["", "## Opportunities", "", "### Many impressions, few clicks", ""]
    out += [
        f'- "{q["query"]}" — {q["impressions"]:,} impressions, {q["clicks"]} clicks ({q["ctr"]:.1%}), position '
        f"{q['position']}" + (f", on {q['page']}" if q.get("page") else "")
        for q in a["opportunities"]["low_ctr_queries"][:limit]
    ] or ["None."]
    out += [
        "",
        "A title and a description that answer the query raise the CTR: check them with the review's measured checks.",
        "",
        "### Pages ranking 8 to 20",
        "",
    ]
    for s in a["opportunities"]["striking_distance"][:limit]:
        queries = "; ".join(f'"{q["query"]}" ({q["position"]})' for q in s["queries"][:3])
        out.append(
            f"- `{s['slug'] or s['page']}` — position {s['position']}, {s['impressions']:,} impressions, "
            f"{s['clicks']} clicks" + (f"; queries: {queries}" if queries else "")
        )
    if not a["opportunities"]["striking_distance"]:
        out.append("None.")
    out += [
        "",
        "Close to the first page: internal links from related posts and a refresh can lift them.",
    ]
    return "\n".join(out) + "\n"


def store(profile: Profile, data: dict) -> Path:
    folder = profile.path_of("kpi.dir", ".montaigne/kpi")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{data['month']}.json"
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    return path


# ------------------------------------------------------------------------------------------- main


def _month_arg(args: list[str]) -> str:
    if "--month" in args:
        value = args[args.index("--month") + 1]
        datetime.strptime(value, "%Y-%m")
        return value
    return last_complete_month()


def main() -> None:
    args = sys.argv[1:]
    command = args[0] if args else ""
    profile = load_profile_or_exit()
    try:
        if command == "auth":
            print(authorize(profile))
        elif command == "check":
            print(check(profile))
        elif command == "fetch":
            month = _month_arg(args)
            if month >= date.today().strftime("%Y-%m"):
                raise KpiError(f"{month} is not over yet: fetch a complete month")
            http = session(profile)
            wanted = [month] if "--no-compare" in args else [shift(month, -12), shift(month, -1), month]
            stored = {p.stem for p in kpi_months(profile)}
            for m in wanted:
                if m != month and m in stored:
                    continue
                print(f"Reading {m}…", file=sys.stderr)
                data = fetch_month(http, profile, m)
                data["analysis"] = analyse(profile, data)
                store(profile, data)
            data = load_kpi(profile, month) or {}
            if (date.today() - date.fromisoformat(period(month)[1])).days < 3:
                data["analysis"]["notes"].append(
                    "Search Console needs two or three days to finalize a day's data: the last days may grow."
                )
            report = render(data)
            (profile.path_of("kpi.dir", ".montaigne/kpi") / f"{month}.md").write_text(report, encoding="utf-8")
            print(report)
        elif command == "report":
            month = _month_arg(args)
            data = load_kpi(profile, month)
            if data is None:
                raise KpiError(f"{month} is not stored: run `uv run kpi.py fetch --month {month}`")
            data["analysis"] = analyse(profile, data)
            store(profile, data)
            report = render(data)
            (profile.path_of("kpi.dir", ".montaigne/kpi") / f"{month}.md").write_text(report, encoding="utf-8")
            print(json.dumps(data["analysis"], indent=2, ensure_ascii=False) if "--json" in args else report)
        else:
            print(__doc__.split("Usage:")[1].rstrip(), file=sys.stderr)
            sys.exit(1)
    except KpiError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
