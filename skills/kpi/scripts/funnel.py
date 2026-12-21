"""
funnel.py — the reader's funnel of a month, from the figures kpi.py stores.

kpi.py's analyse() calls these, each with the month and the one before:

- traffic(): the month at a glance (sessions, views, users new and returning, engaged sessions, engagement time,
  views per session, scrolls to the end) and where the readers come from: direct, referral by source and by the
  page that sent them (GA4's page referrer, with the post they landed on), search, social, email;
- search(): the search funnel, each step against the month before: pages indexed against the sitemap, queries and
  pages by position band, a visibility index for the blog and each category, impressions, CTR against the CTR
  expected at each position (from the blog's own data), clicks, and how the readers search brings read;
- campaigns(): the sessions of the tagged promotion links (utm_campaign = the post's slug), by post and channel;
- signups(): the newsletter sign-ups by channel and by post, and the conversion at every step of the funnel.
"""

from collections import defaultdict
from urllib.parse import urlparse

BANDS = [("top 3", 3), ("4–10", 10), ("11–20", 20), ("21–50", 50), ("beyond 50", 10**9)]

# The share of searchers who click a result at each position, for the positions where the blog has too few
# impressions of its own: rounded web-wide averages (organic results, all devices).
TYPICAL_CTR = {
    "1": 0.28,
    "2": 0.15,
    "3": 0.10,
    "4": 0.07,
    "5": 0.05,
    "6": 0.04,
    "7": 0.03,
    "8": 0.025,
    "9": 0.02,
    "10": 0.017,
    "11–20": 0.01,
    "21–50": 0.003,
    "51+": 0.001,
}
OWN_CTR_MIN_IMPRESSIONS = 500  # a position's own CTR is used from this many impressions over the stored months
CTR_GAP_MIN_IMPRESSIONS = 200  # a page is judged on its CTR from this many impressions in the month
CTR_GAP_RATIO = 0.6  # a page with less than 60% of the CTR expected at its positions loses clicks
SEARCH_ENGINES = ("google.", "bing.", "duckduckgo.", "yahoo.", "ecosia.", "baidu.", "yandex.", "search.brave.")
NOT_A_CAMPAIGN = {"", "(not set)", "(organic)", "(referral)", "(direct)", "(none)", "(cross-network)"}


def _change(now: float | None, before: float | None) -> int | None:
    if now is None or not before:
        return None
    return round((now - before) / before * 100)


def _ratio(a: float | None, b: float | None, digits: int = 3) -> float | None:
    return round(a / b, digits) if a is not None and b else None


def _host(url: str) -> str:
    return urlparse(url).netloc.lower().removeprefix("www.")


# ------------------------------------------------------------------------------------------- traffic


def glance(data: dict) -> dict:
    """The month at a glance, from GA4's totals."""
    ga = data.get("ga4") or {}
    totals = ga.get("totals") or {}
    sessions = totals.get("sessions")
    users = {r.get("newVsReturning"): r.get("totalUsers", 0) for r in ga.get("users", [])}
    views = totals.get("screenPageViews")
    scrolls = sum(r.get("eventCount", 0) for r in ga.get("scrolls", [])) if "scrolls" in ga else None
    return {
        "sessions": sessions,
        "views": views,
        "users": totals.get("totalUsers"),
        "new_users": users.get("new") if users else None,
        "returning_users": users.get("returning") if users else None,
        "engaged_sessions": totals.get("engagedSessions"),
        "engagement_rate": _ratio(totals.get("engagedSessions"), sessions),
        "engagement_seconds": round(totals["userEngagementDuration"] / sessions)
        if sessions and totals.get("userEngagementDuration") is not None
        else None,
        "views_per_session": _ratio(views, sessions, 2),
        "scrolls": scrolls,
        "scroll_rate": _ratio(scrolls, views),
    }


def traffic(data: dict, previous: dict | None, blog_url: str, posts: dict, channel_of) -> dict:
    """
    The traffic funnel of the month: at a glance, then where the readers come from.

    Args:
        data: The month, as kpi.py stores it
        previous: The month before, or None
        blog_url: The profile's blog.url, to tell the blog's own pages from the referrers
        posts: The published posts by page key
        channel_of: kpi.source_channel with the blog's own channels, (source, group) -> channel

    Returns:
        glance, its change against the month before, the sources by kind, the referrers and the referring pages
    """
    from montaigne_posts import page_key

    now, before = glance(data), glance(previous or {})
    change = {k: _change(v, before.get(k)) for k, v in now.items() if not k.endswith("_rate")}
    change.update(
        {
            k: round((now[k] - before[k]) * 100, 1) if now.get(k) is not None and before.get(k) is not None else None
            for k in ("engagement_rate", "scroll_rate")
        }
    )

    def kinds(month: dict | None) -> dict[str, int]:
        found: dict[str, int] = defaultdict(int)
        for r in (month or {}).get("ga4", {}).get("sources", []):
            group = r.get("sessionDefaultChannelGroup", "")
            medium = r.get("sessionMedium", "")
            kind = {
                "Direct": "direct",
                "Organic Search": "search",
                "Paid Search": "search",
                "Organic Social": "social",
                "Email": "email",
                "Referral": "referral",
            }.get(group, "referral" if medium == "referral" else "other")
            found[kind] += r.get("sessions", 0)
        return found

    sources_now, sources_before = kinds(data), kinds(previous)
    google = sum(
        r.get("sessions", 0)
        for r in data.get("ga4", {}).get("sources", [])
        if r.get("sessionDefaultChannelGroup") == "Organic Search" and "google" in r.get("sessionSource", "")
    )
    sources = [
        {"kind": k, "sessions": n, "change": _change(n, sources_before.get(k)) if previous else None}
        for k, n in sorted(sources_now.items(), key=lambda kv: -kv[1])
    ]

    def referrers_of(month: dict | None) -> dict[str, dict]:
        found: dict[str, dict] = {}
        for r in (month or {}).get("ga4", {}).get("sources", []):
            if r.get("sessionMedium") != "referral" and r.get("sessionDefaultChannelGroup") not in (
                "Referral",
                "Organic Social",
            ):
                continue
            source = r.get("sessionSource", "")
            entry = found.setdefault(source, {"source": source, "sessions": 0, "engaged_sessions": 0})
            entry["sessions"] += r.get("sessions", 0)
            entry["engaged_sessions"] += r.get("engagedSessions", 0)
        return found

    referrers_now, referrers_before = referrers_of(data), referrers_of(previous)
    referrers = sorted(referrers_now.values(), key=lambda r: -r["sessions"])
    for r in referrers:
        r["channel"] = channel_of(r["source"], "Referral")
        old = referrers_before.get(r["source"], {}).get("sessions")
        r["change"] = _change(r["sessions"], old) if previous else None

    own = _host(blog_url)
    pages: dict[tuple[str, str], int] = defaultdict(int)
    for r in data.get("ga4", {}).get("referrers", []):
        referrer = (r.get("pageReferrer") or "").strip()
        host = _host(referrer)
        if not host or host == own or host.startswith(SEARCH_ENGINES) or host in ("localhost", "127.0.0.1"):
            continue
        pages[(referrer.split("#")[0], page_key(r.get("pagePath", "/")))] += r.get("eventCount", 0)
    referring_pages = []
    for (referrer, landed), views in sorted(pages.items(), key=lambda kv: -kv[1]):
        post = posts.get(landed)
        referring_pages.append(
            {
                "referrer": referrer,
                "host": _host(referrer),
                "channel": channel_of(_host(referrer), "Referral"),
                "page": landed,
                "slug": post.slug if post else None,
                "views": views,
            }
        )
    return {
        "glance": now,
        "change": change if previous else {},
        "sources": sources,
        "google": google,
        "referrers": referrers[:25],
        "referring_pages": referring_pages[:40],
    }


# -------------------------------------------------------------------------------------------- search


def band(position: float) -> str:
    """The position band of an average position: top 3, 4–10, 11–20, 21–50, beyond 50."""
    rounded = max(1, round(position))
    return next(name for name, last in BANDS if rounded <= last)


def bucket(position: float) -> str:
    """The bucket of the expected CTR: each position of the first page, then 11–20, 21–50, 51+."""
    rounded = max(1, round(position))
    if rounded <= 10:
        return str(rounded)
    return "11–20" if rounded <= 20 else "21–50" if rounded <= 50 else "51+"


def expected_ctr(months: list[dict]) -> dict[str, dict]:
    """
    The CTR expected at each position, built from the blog's own Search Console data over the stored months.

    A position with fewer than OWN_CTR_MIN_IMPRESSIONS impressions keeps the typical web-wide CTR.

    Args:
        months: The stored months (any order), each as kpi.py stores it

    Returns:
        For each bucket: the CTR, where it comes from (blog or typical), and the blog's impressions there
    """
    clicks: dict[str, int] = defaultdict(int)
    impressions: dict[str, int] = defaultdict(int)
    for month in months:
        for r in month.get("search_console", {}).get("page_queries", []):
            key = bucket(r.get("position") or 1)
            clicks[key] += r.get("clicks", 0)
            impressions[key] += r.get("impressions", 0)
    curve = {}
    for key, typical in TYPICAL_CTR.items():
        own = impressions.get(key, 0) >= OWN_CTR_MIN_IMPRESSIONS
        curve[key] = {
            "ctr": round(clicks[key] / impressions[key], 4) if own else typical,
            "source": "blog" if own else "typical",
            "impressions": impressions.get(key, 0),
        }
    return curve


def expected(position: float, curve: dict[str, dict]) -> float:
    return curve[bucket(position or 1)]["ctr"]


def _bands(month: dict | None) -> dict[str, dict[str, int]]:
    """Queries, pages and impressions by position band."""
    found = {name: {"queries": 0, "pages": 0, "impressions": 0} for name, _ in BANDS}
    sc = (month or {}).get("search_console") or {}
    for r in sc.get("queries", []):
        if r.get("impressions"):
            found[band(r["position"])]["queries"] += 1
            found[band(r["position"])]["impressions"] += r["impressions"]
    for r in sc.get("pages", []):
        if r.get("impressions"):
            found[band(r["position"])]["pages"] += 1
    return found


def _visibility(month: dict | None, curve: dict, category_of) -> dict:
    """Impressions weighted by the CTR expected at their position: the blog's and each category's."""
    blog = 0.0
    by_category: dict[str, float] = defaultdict(float)
    for r in (month or {}).get("search_console", {}).get("page_queries", []):
        value = r.get("impressions", 0) * expected(r.get("position") or 1, curve)
        blog += value
        by_category[category_of(r["page"])] += value
    return {"blog": round(blog, 1), "categories": {k: round(v, 1) for k, v in by_category.items()}}


def _readers(month: dict | None, group: str) -> dict:
    """How the readers of one channel group read: engagement time and views per session, scrolls per view."""
    ga = (month or {}).get("ga4") or {}
    row = next((r for r in ga.get("channels", []) if r.get("sessionDefaultChannelGroup") == group), {})
    scrolls = next(
        (r.get("eventCount", 0) for r in ga.get("channel_scrolls", []) if r.get("sessionDefaultChannelGroup") == group),
        None,
    )
    sessions, views = row.get("sessions"), row.get("screenPageViews")
    return {
        "sessions": sessions,
        "engagement_seconds": round(row["userEngagementDuration"] / sessions)
        if sessions and row.get("userEngagementDuration") is not None
        else None,
        "views_per_session": _ratio(views, sessions, 2),
        "engagement_rate": _ratio(row.get("engagedSessions"), sessions),
        "scrolls_per_view": _ratio(scrolls, views),
    }


def search(data: dict, previous: dict | None, stored: list[dict], posts: dict, index_now, index_before) -> dict:
    """
    The search funnel of the month, each step against the month before.

    Args:
        data: The month, as kpi.py stores it
        previous: The month before, or None
        stored: Every stored month up to this one (this one included), for the expected CTR
        posts: The published posts by page key
        index_now: The index summary kept with the month, or None
        index_before: The one kept with the month before, or None

    Returns:
        The steps, the bands, the visibility of the blog and each category, the expected CTR curve, the pages whose
        CTR falls short of their positions', and how the readers search brings read
    """
    from montaigne_posts import page_key

    curve = expected_ctr(stored)

    def category_of(url: str) -> str:
        post = posts.get(page_key(url))
        if post is None:
            return "other pages"
        return post.categories[0] if post.categories else "uncategorized"

    def totals(month: dict | None) -> dict:
        sc = (month or {}).get("search_console") or {}
        t = sc.get("totals") or {}
        rows = sc.get("page_queries", [])
        expected_clicks = sum(r.get("impressions", 0) * expected(r.get("position") or 1, curve) for r in rows)
        impressions = sum(r.get("impressions", 0) for r in rows)
        return {
            "queries": sum(1 for r in sc.get("queries", []) if r.get("impressions")) if sc else None,
            "pages": sum(1 for r in sc.get("pages", []) if r.get("impressions")) if sc else None,
            "impressions": t.get("impressions"),
            "ctr": t.get("ctr"),
            "expected_ctr": round(expected_clicks / impressions, 4) if impressions else None,
            "clicks": t.get("clicks"),
        }

    now, before = totals(data), totals(previous)
    visibility_now = _visibility(data, curve, category_of)
    visibility_before = _visibility(previous, curve, category_of) if previous else None
    steps = [
        {
            "step": "indexed",
            "value": (index_now or {}).get("indexed"),
            "of": (index_now or {}).get("total"),
            "before": (index_before or {}).get("indexed"),
        },
        {"step": "queries", "value": now["queries"], "before": before["queries"]},
        {"step": "pages ranking", "value": now["pages"], "before": before["pages"]},
        {"step": "impressions", "value": now["impressions"], "before": before["impressions"]},
        {
            "step": "visibility",
            "value": visibility_now["blog"],
            "before": visibility_before["blog"] if visibility_before else None,
        },
        {"step": "ctr", "value": now["ctr"], "expected": now["expected_ctr"], "before": before["ctr"]},
        {"step": "clicks", "value": now["clicks"], "before": before["clicks"]},
    ]
    for s in steps:
        s["change"] = None if s["step"] == "ctr" else _change(s["value"], s["before"]) if previous else None

    categories = []
    old = (visibility_before or {}).get("categories", {})
    for name, value in sorted(visibility_now["categories"].items(), key=lambda kv: -kv[1]):
        categories.append({"category": name, "visibility": value, "change": _change(value, old.get(name))})

    by_page: dict[str, list[dict]] = defaultdict(list)
    for r in data.get("search_console", {}).get("page_queries", []):
        by_page[page_key(r["page"])].append(r)
    gaps = []
    for r in data.get("search_console", {}).get("pages", []):
        if r.get("impressions", 0) < CTR_GAP_MIN_IMPRESSIONS:
            continue
        key = page_key(r["page"])
        rows = by_page.get(key) or [r]
        weight = sum(q.get("impressions", 0) for q in rows) or 1
        wanted = sum(q.get("impressions", 0) * expected(q.get("position") or 1, curve) for q in rows) / weight
        if wanted and r["ctr"] < CTR_GAP_RATIO * wanted:
            post = posts.get(key)
            gaps.append(
                {
                    "page": key,
                    "slug": post.slug if post else None,
                    "impressions": r["impressions"],
                    "clicks": r["clicks"],
                    "ctr": r["ctr"],
                    "expected_ctr": round(wanted, 4),
                    "position": r.get("position"),
                    "lost_clicks": round(r["impressions"] * wanted - r["clicks"]),
                }
            )
    gaps.sort(key=lambda g: -g["lost_clicks"])

    bands_now, bands_before = _bands(data), _bands(previous)
    bands = [
        {
            "band": name,
            **bands_now[name],
            "before": bands_before[name] if previous else None,
        }
        for name, _ in BANDS
    ]
    return {
        "steps": steps,
        "bands": bands,
        "categories": categories,
        "expected_ctr": curve,
        "ctr_gaps": gaps[:20],
        "readers": {"now": _readers(data, "Organic Search"), "before": _readers(previous, "Organic Search")},
    }


# ----------------------------------------------------------------------------------------- campaigns


def campaigns(data: dict, channel_of) -> dict[str, dict[str, dict]]:
    """The sessions of tagged links, by campaign (the post's slug) and channel: sessions and engaged sessions."""
    found: dict[str, dict[str, dict]] = defaultdict(dict)
    for r in data.get("ga4", {}).get("campaigns", []):
        name = (r.get("sessionCampaignName") or "").strip()
        if name.lower() in NOT_A_CAMPAIGN or (name.startswith("(") and name.endswith(")")):
            continue  # GA4's own names, as (ai-assistant): not a tagged link
        channel = channel_of(r.get("sessionSource", ""), r.get("sessionDefaultChannelGroup", ""))
        entry = found[name].setdefault(
            channel, {"sessions": 0, "engaged_sessions": 0, "medium": r.get("sessionMedium")}
        )
        entry["sessions"] += r.get("sessions", 0)
        entry["engaged_sessions"] += r.get("engagedSessions", 0)
    return dict(found)


# ------------------------------------------------------------------------------------------- signups


def signups(data: dict, previous: dict | None, posts: dict, channel_of, subscribers: dict | None) -> dict:
    """
    The newsletter sign-ups of the month: by channel and post, with the conversion at every step of the funnel.

    Args:
        data: The month, as kpi.py stores it
        previous: The month before, or None
        posts: The published posts by page key
        channel_of: kpi.source_channel with the blog's own channels
        subscribers: The month's subscribers from the newsletter platform's export (new, total), or None

    Returns:
        The event, the total and its change, by channel (with each channel's sessions and rate), by post (with its
        views and rate), the funnel's steps, and the subscribers
    """
    from montaigne_posts import page_key

    ga = data.get("ga4") or {}
    rows = ga.get("signups")
    tracked = rows is not None
    rows = rows or []
    total = sum(r.get("eventCount", 0) for r in rows)
    before = sum(r.get("eventCount", 0) for r in (previous or {}).get("ga4", {}).get("signups", []) or [])
    by_channel: dict[str, int] = defaultdict(int)
    by_page: dict[str, int] = defaultdict(int)
    for r in rows:
        by_channel[channel_of(r.get("sessionSource", ""), r.get("sessionDefaultChannelGroup", ""))] += r.get(
            "eventCount", 0
        )
        by_page[page_key(r.get("pagePath", "/"))] += r.get("eventCount", 0)
    sessions: dict[str, int] = defaultdict(int)
    for r in ga.get("sources", []):
        sessions[channel_of(r.get("sessionSource", ""), r.get("sessionDefaultChannelGroup", ""))] += r.get(
            "sessions", 0
        )
    views: dict[str, int] = defaultdict(int)
    for r in ga.get("pages", []):
        views[page_key(r["pagePath"])] += r.get("screenPageViews", 0)
    channels = [
        {"channel": c, "signups": n, "sessions": sessions.get(c, 0), "rate": _ratio(n, sessions.get(c), 4)}
        for c, n in sorted(by_channel.items(), key=lambda kv: -kv[1])
    ]
    pages = []
    for key, n in sorted(by_page.items(), key=lambda kv: -kv[1]):
        post = posts.get(key)
        pages.append(
            {
                "page": key,
                "slug": post.slug if post else None,
                "signups": n,
                "views": views.get(key, 0),
                "rate": _ratio(n, views.get(key), 4),
            }
        )
    g = glance(data)
    sc = (data.get("search_console") or {}).get("totals") or {}
    steps = [
        ("search impressions", sc.get("impressions")),
        ("search clicks", sc.get("clicks")),
        ("sessions", g["sessions"]),
        ("engaged sessions", g["engaged_sessions"]),
        ("read to the end", g["scrolls"]),
        ("sign-ups", total if tracked else None),
    ]
    funnel = []
    previous_value = None
    for name, value in steps:
        # Sessions are not the search clicks' next step (most come from elsewhere), and scrolls count pages, not
        # sessions: neither has a rate of the step before, and sign-ups are a share of the engaged sessions.
        funnel.append(
            {
                "step": name,
                "value": value,
                "rate": _ratio(value, previous_value, 4) if name not in ("sessions", "read to the end") else None,
                "of_sessions": _ratio(value, g["sessions"], 4)
                if name not in ("search impressions", "search clicks")
                else None,
            }
        )
        if name != "read to the end":
            previous_value = value
    return {
        "tracked": tracked,
        "total": total,
        "change": _change(total, before) if previous and tracked else None,
        "channels": channels,
        "posts": pages[:20],
        "funnel": funnel,
        "subscribers": subscribers,
    }
