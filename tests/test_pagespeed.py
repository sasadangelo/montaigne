"""pagespeed.py, with PageSpeed Insights faked."""

import json
import kpi
import pagespeed
import pytest
from fakes import FakeGoogle

HOME = "https://example.com/"
POST = "https://example.com/docker-volumes/"


def answer(score: float, lcp: float, field: dict | None = None, origin_fallback: bool = False) -> dict:
    """A PageSpeed Insights answer: Lighthouse categories and audits, the page's and the origin's field data."""

    def experience(values: dict | None, category: str = "AVERAGE") -> dict:
        if values is None:
            return {}
        return {
            "overall_category": category,
            "metrics": {
                "LARGEST_CONTENTFUL_PAINT_MS": {"percentile": values["lcp"]},
                "INTERACTION_TO_NEXT_PAINT": {"percentile": values["inp"]},
                "CUMULATIVE_LAYOUT_SHIFT_SCORE": {"percentile": values["cls"]},
            },
        }

    page = experience(field)
    if origin_fallback:
        page = {**experience({"lcp": 2000, "inp": 150, "cls": 5}), "origin_fallback": True}
    return {
        "lighthouseResult": {
            "categories": {"performance": {"score": score}, "seo": {"score": 1.0}, "accessibility": {"score": None}},
            "audits": {
                "largest-contentful-paint": {"numericValue": lcp},
                "cumulative-layout-shift": {"numericValue": 0.0412},
                "total-blocking-time": {"numericValue": 120.4},
                "render-blocking-resources": {
                    "title": "Eliminate render-blocking resources",
                    "score": 0.3,
                    "details": {"overallSavingsMs": 900},
                },
                "modern-image-formats": {
                    "title": "Serve images in next-gen formats",
                    "score": 0.5,
                    "details": {"overallSavingsMs": 0, "overallSavingsBytes": 250_000},
                },
                "uses-text-compression": {"title": "Enable text compression", "score": 1, "details": {}},
                # Lighthouse 13: an insight gives its time only in metricSavings
                "font-display-insight": {"title": "Font display", "score": 0.5, "metricSavings": {"FCP": 0}},
                "lcp-discovery-insight": {
                    "title": "LCP request discovery",
                    "score": 0,
                    "metricSavings": {"LCP": 300, "FCP": 120, "CLS": 0.2},
                    "details": {"type": "list"},
                },
            },
        },
        "loadingExperience": page,
        "originLoadingExperience": experience({"lcp": 2000, "inp": 150, "cls": 5}, "FAST"),
    }


@pytest.fixture(autouse=True)
def keyless(monkeypatch, tmp_path):
    monkeypatch.delenv("MONTAIGNE_PAGESPEED_KEY", raising=False)
    monkeypatch.setattr(pagespeed, "DEFAULT_KEY", str(tmp_path / "no-key.txt"))
    monkeypatch.setattr(pagespeed, "RETRY_WAIT", 0)


def test_summary_of_an_answer():
    found = pagespeed.summarize(answer(0.72, 3100.6, {"lcp": 3100, "inp": 240, "cls": 12}))
    assert found["scores"] == {"performance": 72, "seo": 100}
    assert found["lab"] == {"lcp_ms": 3101, "cls": 0.041, "tbt_ms": 120}
    assert found["field"] == {"lcp_ms": 3100, "inp_ms": 240, "cls": 0.12, "overall": "needs improvement"}
    assert found["origin"]["overall"] == "good"
    assert [(o["id"], o["ms"]) for o in found["opportunities"]] == [
        ("render-blocking-resources", 900),
        ("lcp-discovery-insight", 300),  # the largest of LCP and FCP, never CLS
        ("modern-image-formats", 0),
    ]


def test_origin_fallback_is_not_the_page_own_data():
    assert pagespeed.summarize(answer(0.9, 1800, origin_fallback=True))["field"] is None


@pytest.mark.parametrize(
    "metric, value, verdict",
    [
        ("lcp_ms", 2500, "good"),
        ("lcp_ms", 2501, "needs improvement"),
        ("lcp_ms", 4001, "poor"),
        ("inp_ms", 200, "good"),
        ("cls", 0.26, "poor"),
        ("tbt_ms", 100, None),
    ],
)
def test_ratings(metric, value, verdict):
    assert pagespeed.rating(metric, value) == verdict


def test_the_key_stays_outside_the_repository(blog, monkeypatch, tmp_path):
    assert pagespeed.api_key(blog) == ""
    monkeypatch.setenv("MONTAIGNE_PAGESPEED_KEY", " from-env ")
    assert pagespeed.api_key(blog) == "from-env"
    monkeypatch.delenv("MONTAIGNE_PAGESPEED_KEY")
    outside = tmp_path / "key.txt"
    outside.write_text("from-file\n")
    blog.data["kpi"]["pagespeed_key"] = str(outside)
    assert pagespeed.api_key(blog) == "from-file"
    blog.data["kpi"]["pagespeed_key"] = str(blog.root / "key.txt")
    with pytest.raises(pagespeed.PageSpeedError, match="inside the blog's repository"):
        pagespeed.api_key(blog)


def test_a_sweep_keeps_each_page_history_and_finds_regressions(blog):
    google = FakeGoogle(
        pagespeed={
            (HOME, "mobile"): answer(0.95, 1500),
            (HOME, "desktop"): answer(0.99, 800),
            (POST, "mobile"): answer(0.80, 2600, {"lcp": 2400, "inp": 150, "cls": 5}),
            (POST, "desktop"): answer(0.97, 900),
        }
    )
    first = pagespeed.sweep(blog, [HOME, POST], pagespeed.STRATEGIES, http=google, workers=2)
    assert first["run"]["tested"] == 4 and first["run"]["failed"] == []
    google.pagespeed[(POST, "mobile")] = answer(0.55, 4200, {"lcp": 4100, "inp": 150, "cls": 5})
    del google.pagespeed[(HOME, "desktop")]  # Lighthouse fails on it, twice
    second = pagespeed.sweep(blog, [HOME, POST], pagespeed.STRATEGIES, http=google, workers=2)
    stored = pagespeed.load(blog)
    assert len(stored["pages"][POST]["history"]) == 2
    assert len(stored["origin"]) == 2 and stored["origin"][-1]["mobile"]["lcp_ms"] == 2000
    assert [f["url"] for f in second["run"]["failed"]] == [HOME]
    found = pagespeed.analyse(stored, [HOME, POST])
    assert found["pages"][0]["url"] == POST  # the slowest first
    assert {(r["what"], r["from"], r["to"]) for r in found["regressions"]} == {
        ("performance", 80, 55),
        ("lcp_ms", 2400, 4100),
    }
    assert found["opportunities"][0]["pages"] == 2
    text = pagespeed.render(second)
    assert "## Slower since the last test" in text and "performance 80 → 55" in text
    assert "## Not tested" in text and "Neither the Google sign-in nor an API key" in text
    assert "- **Serve images in next-gen formats** — on 2 pages; 750 KB less to download in all" in text
    assert "- **LCP request discovery** — on 2 pages; 900 ms to save in all" in text


def test_a_refused_key_stops_the_sweep(blog):
    class Refusing:
        def request(self, *args, **kwargs):
            from fakes import Response

            return Response(400, {"error": {"message": "API key not valid. Please pass a valid API key."}})

    with pytest.raises(pagespeed.PageSpeedError, match="API key was refused"):
        pagespeed.sweep(blog, [HOME], ["mobile"], http=Refusing())


def test_quick_pages_one_per_template(blog):
    sitemap = [HOME, POST, "https://example.com/about/", "https://example.com/tags/"]
    assert pagespeed.quick_pages(blog, sitemap) == [
        HOME,
        "https://example.com/docker-compose-volumes/",
        "https://example.com/about/",
    ]


def test_a_post_by_slug_is_tested_at_its_live_url(blog):
    assert pagespeed.target_url(blog, "docker-volumes") == POST
    assert pagespeed.target_url(blog, "https://other.example/x") == "https://other.example/x"


def test_origin_now_for_the_monthly_kpis(blog):
    google = FakeGoogle(pagespeed={(HOME, s): answer(0.9, 1500) for s in pagespeed.STRATEGIES})
    found = pagespeed.origin_now(blog, http=google)
    assert found["mobile"]["inp_ms"] == 150 and found["desktop"]["overall"] == "good"


def test_the_daily_quota_stops_the_sweep(blog):
    class Exhausted:
        calls = 0

        def request(self, *args, **kwargs):
            from fakes import Response

            Exhausted.calls += 1
            message = "Quota exceeded for quota metric 'Queries' and limit 'Queries per day'"
            return Response(429, {"error": {"message": message}})

    with pytest.raises(pagespeed.PageSpeedError, match="without the Google sign-in or a key"):
        pagespeed.sweep(blog, [HOME], ["mobile"], http=Exhausted())
    assert Exhausted.calls == 1  # no retry: tomorrow, or a key


# ------------------------------------------------------------------------------------- the sign-in


def test_without_a_key_the_google_sign_in_runs_the_tests(blog, monkeypatch):
    google = FakeGoogle(pagespeed={(HOME, "mobile"): answer(0.9, 1500)})
    google.headers = {}
    monkeypatch.delenv("MONTAIGNE_PAGESPEED_KEY", raising=False)
    monkeypatch.setattr(kpi, "pagespeed_session", lambda profile: google)
    found = pagespeed.sweep(blog, [HOME], ["mobile"])
    assert found["run"]["authorized"] == "sign-in" and found["run"]["tested"] == 1
    assert "key=" not in str(google.calls)
    assert "Neither the Google sign-in" not in pagespeed.render(found)


def signed_in(tmp_path, monkeypatch, scopes: list[str]):
    """An OAuth client and its token, outside the blog, with the scopes the sign-in granted."""
    folder = tmp_path / "google"
    folder.mkdir()
    (folder / "credentials.json").write_text(json.dumps({"installed": {"client_id": "id", "client_secret": "s"}}))
    token = {
        "token": "t",
        "refresh_token": "r",
        "client_id": "id",
        "client_secret": "s",
        "token_uri": "https://oauth2.googleapis.com/token",
        "scopes": scopes,
        "expiry": "2099-01-01T00:00:00Z",
    }
    (folder / "token.json").write_text(json.dumps(token))
    monkeypatch.setenv("MONTAIGNE_GOOGLE_CREDENTIALS", str(folder / "credentials.json"))


def test_a_sign_in_from_before_pagespeed_is_not_used(blog, tmp_path, monkeypatch):
    signed_in(tmp_path, monkeypatch, kpi.SCOPES[:2])
    assert kpi.pagespeed_session(blog) is None
    assert kpi.session(blog) is not None  # GA4 and Search Console go on working with it


def test_a_sign_in_with_openid_serves_pagespeed(blog, tmp_path, monkeypatch):
    signed_in(tmp_path, monkeypatch, kpi.SCOPES)
    assert kpi.pagespeed_session(blog) is not None


def test_no_credentials_no_sign_in(blog, tmp_path, monkeypatch):
    monkeypatch.setenv("MONTAIGNE_GOOGLE_CREDENTIALS", str(tmp_path / "nowhere.json"))
    assert kpi.pagespeed_session(blog) is None


def test_a_sign_in_without_the_scope_stops_the_sweep(blog):
    class Unscoped:
        def request(self, *args, **kwargs):
            from fakes import Response

            return Response(403, {"error": {"message": "Request had insufficient authentication scopes."}})

    with pytest.raises(pagespeed.PageSpeedError, match="run `kpi.py auth` again"):
        pagespeed.sweep(blog, [HOME], ["mobile"], http=Unscoped())
