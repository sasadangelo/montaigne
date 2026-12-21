"""kpi.py and its dashboard, with Google's APIs faked."""

import json
from datetime import date
import kpi
import kpi_dashboard
import pytest
from fakes import FakeGoogle, month_of_google


@pytest.fixture
def connected(blog):
    blog.data["kpi"].update(ga4_property="properties/123", search_console="sc-domain:example.com")
    return blog


# -------------------------------------------------------------------------------------------- months


def test_months():
    assert kpi.shift("2026-01", -1) == "2025-12"
    assert kpi.shift("2026-11", -12) == "2025-11"
    assert kpi.period("2024-02") == ("2024-02-01", "2024-02-29")
    assert kpi.last_complete_month(date(2026, 1, 15)) == "2025-12"


# --------------------------------------------------------------------------------------- credentials


def test_credentials_inside_the_repository_are_refused(connected, monkeypatch):
    monkeypatch.delenv("MONTAIGNE_GOOGLE_CREDENTIALS", raising=False)
    connected.data["kpi"]["credentials"] = str(connected.root / "secrets" / "credentials.json")
    with pytest.raises(kpi.KpiError, match="inside the blog's repository"):
        kpi.credentials_path(connected)


def test_credentials_kind(tmp_path, connected, monkeypatch):
    outside = tmp_path / "google" / "credentials.json"
    outside.parent.mkdir()
    monkeypatch.setenv("MONTAIGNE_GOOGLE_CREDENTIALS", str(outside))
    with pytest.raises(kpi.KpiError, match="no credentials"):
        kpi._kind(kpi.credentials_path(connected))
    outside.write_text(json.dumps({"type": "service_account"}))
    assert kpi._kind(outside) == "service account"
    outside.write_text(json.dumps({"installed": {}}))
    assert kpi._kind(outside) == "oauth"
    outside.write_text(json.dumps({"web": {}}))
    with pytest.raises(kpi.KpiError, match="neither"):
        kpi._kind(outside)


# ------------------------------------------------------------------------------------------- sources


@pytest.mark.parametrize(
    "source, group, channel",
    [
        ("t.co", "Organic Social", "twitter"),
        ("lnkd.in", "Organic Social", "linkedin"),
        ("m.facebook.com", "Organic Social", "facebook"),
        ("google", "Organic Search", "search"),
        ("(direct)", "Direct", "direct"),
        ("newsletter.example.com", "Referral", "substack"),
        ("someblog.org", "Referral", "referral"),
        ("ads", "Paid Search", "paid"),
    ],
)
def test_source_channel(source, group, channel):
    assert kpi.source_channel(source, group, {"substack": ["newsletter.example.com"]}) == channel


# ------------------------------------------------------------------------------------------- a month


def test_fetch_and_analyse_a_month(connected):
    google = month_of_google(clicks=40)
    data = kpi.fetch_month(google, connected, "2026-11")
    assert data["ga4"]["property"] == "123"
    assert data["search_console"]["totals"]["clicks"] == 40
    data["analysis"] = kpi.analyse(connected, data)
    a = data["analysis"]
    assert a["totals"]["sessions"] == 300 and a["totals"]["engagement_rate"] == 0.6
    posts = {p["slug"]: p for p in a["posts"]}
    volumes = posts["docker-volumes"]
    assert volumes["views"] == 300 and volumes["reading_seconds"] == 90 and volumes["read_to_end"] == 0.5
    assert volumes["channels"] == {"search": 150, "twitter": 40}
    # Promoted on Medium and X: Medium brought nobody to the post, and still shows; X's tagged links brought 70
    # readers, more than the 40 who landed on the post from X.
    assert volumes["tagged"] == {"twitter": 70}
    assert volumes["promoted_on"] == {"medium": 0, "twitter": 70}
    data["analysis"] = a
    assert "| search 150, twitter 70★, medium 0★ |" in kpi.render(data)
    channels = {c["channel"]: c["sessions"] for c in a["channels"]}
    assert channels == {"search": 200, "medium": 60, "twitter": 40}
    assert [q["query"] for q in a["opportunities"]["low_ctr_queries"]] == ["python typing"]
    assert [s["slug"] for s in a["opportunities"]["striking_distance"]] == ["docker-volumes"]
    assert any("not stored" in n for n in a["notes"])


def test_decay_against_the_previous_month(connected):
    for month, clicks in (("2026-10", 100), ("2026-11", 40)):
        data = kpi.fetch_month(month_of_google(clicks), connected, month)
        data["analysis"] = kpi.analyse(connected, data)
        kpi.store(connected, data)
    data = json.loads((connected.root / ".montaigne/kpi/2026-11.json").read_text())
    decay = data["analysis"]["decay"]
    assert [d["slug"] for d in decay] == ["docker-volumes"]
    assert decay[0]["change_month"] == -60
    report = kpi.render(data)
    assert "## Decaying posts" in report and "`docker-volumes`" in report
    assert [t["month"] for t in data["analysis"]["trend"]] == ["2026-10", "2026-11"]


def test_fetch_without_any_property(blog):
    with pytest.raises(kpi.KpiError, match="set kpi.ga4_property"):
        kpi.fetch_month(FakeGoogle(), blog, "2026-11")


def test_api_errors_carry_a_hint(connected):
    class Refusing:
        def request(self, *args, **kwargs):
            from fakes import Response

            return Response(403, {"error": {"message": "User does not have sufficient permissions"}})

    with pytest.raises(kpi.KpiError, match="read access"):
        kpi.fetch_month(Refusing(), connected, "2026-11")


# --------------------------------------------------------------------------------------------- index


def test_index_tracking_keeps_each_page_history(connected, monkeypatch):
    urls = ["https://example.com/docker-volumes/", "https://example.com/python-type-hints/"]
    monkeypatch.setattr(kpi, "sitemap_urls", lambda profile: urls)
    google = FakeGoogle(
        index={
            urls[0]: {
                "verdict": "PASS",
                "coverageState": "Submitted and indexed",
                "lastCrawlTime": "2026-11-20T10:00:00Z",
            },
            urls[1]: {"verdict": "NEUTRAL", "coverageState": "Crawled - currently not indexed"},
        }
    )
    first = kpi.check_index(google, connected)
    assert first["summary"]["indexed"] == 1 and first["summary"]["total"] == 2
    assert first["summary"]["not_indexed"] == {"Crawled - currently not indexed": 1}
    google.index[urls[1]] = {"verdict": "PASS", "coverageState": "Submitted and indexed"}
    google.calls.clear()
    second = kpi.check_index(google, connected, pending_only=True)
    assert len(google.calls) == 1  # only the page not indexed before
    assert [c["url"] for c in second["changes"]] == [urls[1]]
    text = kpi.render_index(second)
    assert "2 of 2 pages indexed" in text and "now indexed" in text and "tracking can stop" in text


# ----------------------------------------------------------------------------------------- dashboard


def test_dashboard_is_written_from_the_stored_months(connected, monkeypatch):
    for month, clicks in (("2026-10", 100), ("2026-11", 40)):
        data = kpi.fetch_month(month_of_google(clicks), connected, month)
        data["analysis"] = kpi.analyse(connected, data)
        kpi.store(connected, data)
    monkeypatch.setattr(kpi, "sitemap_urls", lambda profile: ["https://example.com/docker-volumes/"])
    kpi.check_index(FakeGoogle(index={}), connected)
    path = kpi_dashboard.write_dashboard(connected, kpi.load_index(connected), kpi.index_summary)
    page = path.read_text()
    assert path.name == "dashboard.html"
    assert "Test Blog — KPIs" in page and "Month by month" in page and "Pages on Google" in page
    assert "/montaigne:refresh docker-volumes" in page
    assert "<script src" not in page  # self-contained


def test_dashboard_with_nothing_stored(blog):
    page = kpi_dashboard.write_dashboard(blog, {"runs": [], "urls": {}}, kpi.index_summary).read_text()
    assert "Nothing stored yet" in page


def test_compact_numbers():
    assert [kpi_dashboard.compact(v) for v in (None, 1284, 12900, 4_200_000, 2.5)] == [
        "—",
        "1,284",
        "12.9K",
        "4.2M",
        "2.5",
    ]
