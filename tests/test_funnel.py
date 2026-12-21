"""The reader's funnel: the traffic and search funnels, the tagged links, the sign-ups, in kpi.py's analysis."""

import json
import funnel
import kpi
import pytest
from fakes import month_of_google


@pytest.fixture
def connected(blog):
    blog.data["kpi"].update(ga4_property="123", search_console="sc-domain:example.com")
    return blog


def two_months(profile, first: int = 100, second: int = 40) -> dict:
    """October and November stored; November's analysis returned."""
    for month, clicks in (("2026-10", first), ("2026-11", second)):
        data = kpi.fetch_month(month_of_google(clicks), profile, month)
        data["analysis"] = kpi.analyse(profile, data)
        kpi.store(profile, data)
    return json.loads((profile.root / ".montaigne/kpi/2026-11.json").read_text())


# ------------------------------------------------------------------------------------------- traffic


def test_the_month_at_a_glance(connected):
    a = two_months(connected)["analysis"]["traffic"]
    g = a["glance"]
    assert (g["new_users"], g["returning_users"]) == (200, 50)
    assert g["views_per_session"] == 1.4 and g["engagement_rate"] == 0.6
    assert g["scrolls"] == 150 and g["scroll_rate"] == round(150 / 420, 3)
    assert a["change"]["sessions"] == 0


def test_where_the_readers_come_from(connected):
    a = two_months(connected)["analysis"]["traffic"]
    assert {s["kind"]: s["sessions"] for s in a["sources"]} == {"search": 200, "referral": 60, "social": 40}
    assert a["google"] == 200
    assert [r["source"] for r in a["referrers"]] == ["medium.com", "t.co"]
    # The blog's own pages, search engines and direct visits are not referring pages.
    assert a["referring_pages"] == [
        {
            "referrer": "https://medium.com/@jane/docker-volumes-123",
            "host": "medium.com",
            "channel": "medium",
            "page": "/docker-volumes",
            "slug": "docker-volumes",
            "views": 55,
        }
    ]


# -------------------------------------------------------------------------------------------- search


@pytest.mark.parametrize(
    "position, band, bucket",
    [
        (1.0, "top 3", "1"),
        (3.4, "top 3", "3"),
        (3.6, "4–10", "4"),
        (10.4, "4–10", "10"),
        (15, "11–20", "11–20"),
        (49.6, "21–50", "21–50"),
        (50.6, "beyond 50", "51+"),
        (0.4, "top 3", "1"),
    ],
)
def test_bands_and_buckets(position, band, bucket):
    assert funnel.band(position) == band
    assert funnel.bucket(position) == bucket


def test_expected_ctr_uses_the_blog_own_data_where_it_has_enough():
    rows = [{"position": 9.0, "clicks": 50, "impressions": 1000}, {"position": 2, "clicks": 9, "impressions": 100}]
    curve = funnel.expected_ctr([{"search_console": {"page_queries": rows}}])
    assert curve["9"] == {"ctr": 0.05, "source": "blog", "impressions": 1000}
    assert curve["2"]["source"] == "typical" and curve["2"]["ctr"] == funnel.TYPICAL_CTR["2"]


def test_the_search_funnel(connected):
    s = two_months(connected)["analysis"]["search"]
    steps = {step["step"]: step for step in s["steps"]}
    assert steps["clicks"]["value"] == 40 and steps["clicks"]["before"] == 100 and steps["clicks"]["change"] == -60
    assert steps["queries"]["value"] == 2 and steps["pages ranking"]["value"] == 2
    bands = {b["band"]: b for b in s["bands"]}
    assert bands["4–10"]["queries"] == 1 and bands["21–50"]["pages"] == 1
    assert {c["category"] for c in s["categories"]} == {"DevOps", "Python"}
    assert s["categories"][0]["category"] == "DevOps"
    # docker volumes ranks 9 with 2,500 impressions over two months: enough for the blog's own CTR at 9.
    assert s["expected_ctr"]["9"]["source"] == "blog"
    assert s["readers"]["now"] == {
        "sessions": 200,
        "engagement_seconds": 120,
        "views_per_session": 1.5,
        "engagement_rate": 0.6,
        "scrolls_per_view": 0.3,
    }


def test_a_page_that_loses_clicks(blog):
    """Two pages at position 4: one gets the blog's usual CTR there, the other a fraction of it."""
    from montaigne_posts import post_key, published_posts

    posts = {post_key(blog, p): p for p in published_posts(blog)}

    def row(page, clicks, impressions):
        return {
            "page": "https://example.com" + page,
            "clicks": clicks,
            "impressions": impressions,
            "ctr": clicks / impressions,
            "position": 4.0,
        }

    good, poor = row("/docker-volumes/", 140, 1000), row("/python-type-hints/", 10, 1000)
    month = {
        "search_console": {
            "totals": {"clicks": 150, "impressions": 2000, "ctr": 0.075},
            "pages": [good, poor],
            "queries": [],
            "page_queries": [{**good, "query": "a"}, {**poor, "query": "b"}],
        }
    }
    s = funnel.search(month, None, [month], posts, None, None)
    assert s["expected_ctr"]["4"] == {"ctr": 0.075, "source": "blog", "impressions": 2000}
    assert [(g["slug"], g["lost_clicks"]) for g in s["ctr_gaps"]] == [("python-type-hints", 65)]


# ------------------------------------------------------------------------------- campaigns, sign-ups


def test_tagged_links_by_post_and_channel(connected):
    a = two_months(connected)["analysis"]
    assert a["campaigns"] == [
        {
            "campaign": "docker-volumes",
            "channels": {"twitter": {"sessions": 70, "engaged_sessions": 30, "medium": "social"}},
            "sessions": 70,
        }
    ]


def test_signups_and_the_funnel(connected):
    s = two_months(connected)["analysis"]["signups"]
    assert s["total"] == 6 and s["change"] == 0
    assert {c["channel"]: c["signups"] for c in s["channels"]} == {"search": 4, "twitter": 2}
    assert s["channels"][0]["rate"] == 0.02  # 4 of search's 200 sessions
    assert s["posts"][0]["slug"] == "docker-volumes" and s["posts"][0]["rate"] == 0.02
    steps = {f["step"]: f for f in s["funnel"]}
    assert steps["engaged sessions"]["rate"] == 0.6
    assert steps["sign-ups"]["of_sessions"] == 0.02


def test_no_signup_event_is_a_note(connected):
    google = month_of_google(40)
    google.ga4 = {k: v for k, v in google.ga4.items() if "event:newsletter_signup" not in k}
    data = kpi.fetch_month(google, connected, "2026-11")
    a = kpi.analyse(connected, data)
    assert a["signups"]["tracked"] and a["signups"]["total"] == 0
    assert any("No sign-up event (newsletter_signup)" in n for n in a["notes"])


def test_an_old_month_without_the_new_reports(connected):
    data = kpi.fetch_month(month_of_google(40), connected, "2026-11")
    for key in ("users", "referrers", "campaigns", "signups", "channel_scrolls"):
        del data["ga4"][key]
    a = kpi.analyse(connected, data)
    assert a["traffic"]["glance"]["new_users"] is None
    assert not a["signups"]["tracked"]
    kpi.render({**data, "analysis": a})


# ------------------------------------------------------------------------------------- subscribers


def test_subscribers_from_the_export(connected, tmp_path):
    export = tmp_path / "subscribers.csv"
    export.write_text(
        "Email,Created At,Plan\n"
        "a@example.com,2026-09-03T10:00:00Z,free\n"
        "b@example.com,2026-11-01,free\n"
        "c@example.com,2026-11-20,paid\n"
    )
    found = kpi.import_subscribers(connected, export)
    assert found["months"] == {
        "2026-09": {"new": 1, "total": 1},
        "2026-10": {"new": 0, "total": 1},
        "2026-11": {"new": 2, "total": 3},
    }
    stored = (connected.root / ".montaigne/kpi/subscribers.json").read_text()
    assert "@" not in stored
    s = two_months(connected)["analysis"]["signups"]
    assert s["subscribers"] == {"new": 2, "total": 3}


def test_subscribers_from_buttondown(connected, tmp_path):
    export = tmp_path / "buttondown.csv"
    export.write_text(
        "id,email,notes,metadata,creation_date,subscriber_type\n"
        "1,a@example.com,,{},2026-10-05T08:00:00.000000+00:00,regular\n"
        "2,b@example.com,,{},2026-11-02T09:30:00.000000+00:00,regular\n"
    )
    found = kpi.import_subscribers(connected, export)
    assert found["months"] == {"2026-10": {"new": 1, "total": 1}, "2026-11": {"new": 1, "total": 2}}
    assert found["undated"] == 0


def test_subscribers_from_mailchimp_counts_the_confirmation(connected, tmp_path):
    export = tmp_path / "subscribed_members_export.csv"
    export.write_text(
        "Email Address,First Name,MEMBER_RATING,OPTIN_TIME,OPTIN_IP,CONFIRM_TIME,CONFIRM_IP\n"
        "a@example.com,Ann,2,2026-10-31 23:50:00,1.2.3.4,2026-11-01 00:10:00,1.2.3.4\n"
        "b@example.com,Bob,2,2026-11-03 10:00:00,1.2.3.4,2026-11-03 10:05:00,1.2.3.4\n"
        "c@example.com,Cy,2,,,,\n"
    )
    found = kpi.import_subscribers(connected, export)
    assert found["months"] == {"2026-11": {"new": 2, "total": 2}}
    assert found["undated"] == 1


def test_an_export_without_dates(connected, tmp_path):
    export = tmp_path / "x.csv"
    export.write_text("Email,Plan\na@example.com,free\n")
    with pytest.raises(kpi.KpiError, match="no date column"):
        kpi.import_subscribers(connected, export)


# -------------------------------------------------------------------------------------------- report


def test_the_report_has_every_funnel(connected):
    data = two_months(connected)
    data["speed"] = {
        "checked": "2026-12-02",
        "mobile": {"lcp_ms": 2900, "inp_ms": 180, "cls": 0.05, "overall": "needs improvement"},
        "desktop": {"lcp_ms": 1500, "inp_ms": 90, "cls": 0.02, "overall": "good"},
    }
    data["analysis"] = kpi.analyse(connected, data)
    text = kpi.render(data)
    for heading in (
        "## The traffic funnel",
        "### Where the readers come from",
        "### Pages that sent readers",
        "## The search funnel",
        "### Position bands",
        "### Visibility by category",
        "## Core Web Vitals (the whole site)",
        "## Promotion (tagged links)",
        "## Newsletter sign-ups",
        "### The funnel",
    ):
        assert heading in text, heading
    assert "https://medium.com/@jane/docker-volumes-123" in text
    assert "2.9 s 🟡" in text
    assert data["analysis"]["totals"]["lcp_mobile"] == 2900


def test_the_dashboard_shows_the_funnels_and_the_speed(connected, monkeypatch):
    import kpi_dashboard
    import pagespeed
    from fakes import FakeGoogle
    from test_pagespeed import answer

    data = two_months(connected, first=150, second=150)
    data["speed"] = {"checked": "2026-12-02", "mobile": {"lcp_ms": 2900, "inp_ms": 180, "cls": 0.05}}
    data["analysis"] = kpi.analyse(connected, data)
    kpi.store(connected, data)
    url = "https://example.com/docker-volumes/"
    google = FakeGoogle(pagespeed={(url, s): answer(0.6, 3500) for s in pagespeed.STRATEGIES})
    monkeypatch.setattr(pagespeed, "DEFAULT_KEY", "/nonexistent/key.txt")
    pagespeed.sweep(connected, [url], pagespeed.STRATEGIES, http=google)
    page = kpi_dashboard.write_dashboard(connected, kpi.load_index(connected), kpi.index_summary).read_text()
    for part in (
        "The reader's funnel",
        "Pages that sent readers",
        "The search funnel",
        "Visibility by category",
        "Core Web Vitals, real users",
        "Slowest pages",
        "Newsletter sign-ups",
        "LCP, mobile, real users",
        "Search visibility index",
    ):
        assert part in page, part


def test_what_a_small_blog_sees(connected):
    """Visibility is an index, not a share; GA4's own campaigns are not tagged links; no field data is said."""
    data = two_months(connected)
    data["ga4"]["campaigns"].append(
        {"sessionCampaignName": "(ai-assistant)", "sessionSource": "chatgpt.com", "sessions": 2, "engagedSessions": 1}
    )
    data["speed"] = {"checked": "2026-12-21", "mobile": None, "desktop": None}
    a = kpi.analyse(connected, data)
    assert "(ai-assistant)" not in {c["campaign"] for c in a["campaigns"]}
    steps = {s["step"]: s for s in a["signups"]["funnel"]}
    assert steps["read to the end"]["rate"] is None  # scrolls count pages, not sessions
    assert steps["sign-ups"]["rate"] == round(steps["sign-ups"]["value"] / steps["engaged sessions"]["value"], 4)
    text = kpi.render({**data, "analysis": a})
    visibility = next(line for line in text.splitlines() if line.startswith("| Visibility index"))
    assert not any("%" in cell for cell in visibility.split(" | ")[1:3])  # this month, the month before
    assert "Too little traffic for Chrome's field data" in text
