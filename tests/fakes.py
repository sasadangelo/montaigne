"""
A fake of Google's APIs for kpi.py: an object with the .request() of an AuthorizedSession that answers the GA4 Data
API, Search Console's Search Analytics and URL Inspection, and PageSpeed Insights from canned rows.
"""

import json
from dataclasses import dataclass, field


@dataclass
class Response:
    status_code: int
    body: dict

    def json(self) -> dict:
        return self.body

    @property
    def text(self) -> str:
        return json.dumps(self.body)

    @property
    def ok(self) -> bool:
        return self.status_code < 400


def ga4_rows(dimensions: list[str], metrics: list[str], rows: list[dict]) -> dict:
    """GA4's runReport answer for rows given as plain dicts."""
    return {
        "rows": [
            {
                "dimensionValues": [{"value": str(r.get(d, ""))} for d in dimensions],
                "metricValues": [{"value": str(r.get(m, 0))} for m in metrics],
            }
            for r in rows
        ]
    }


@dataclass
class FakeGoogle:
    """
    Canned answers by API.

    ga4: rows by the tuple of a report's dimensions (and "event:<name>" for an event filter)
    gsc: rows by the tuple of a query's dimensions
    index: URL Inspection results by URL
    pagespeed: PageSpeed Insights answers by (URL, strategy)
    """

    ga4: dict[tuple, list[dict]] = field(default_factory=dict)
    gsc: dict[tuple, list[dict]] = field(default_factory=dict)
    index: dict[str, dict] = field(default_factory=dict)
    pagespeed: dict[tuple, dict] = field(default_factory=dict)
    calls: list[tuple[str, dict | None]] = field(default_factory=list)

    def request(self, method: str, url: str, json: dict | None = None, timeout: float = 0, **kwargs) -> Response:
        self.calls.append((url, json))
        if "runReport" in url:
            dimensions = [d["name"] for d in json["dimensions"]]
            metrics = [m["name"] for m in json["metrics"]]
            key = tuple(dimensions)
            event = json.get("dimensionFilter", {}).get("filter", {})
            if event.get("fieldName") == "eventName":
                key = (*key, "event:" + event["stringFilter"]["value"])
            return Response(200, ga4_rows(dimensions, metrics, self.ga4.get(key, [])))
        if "searchAnalytics" in url:
            rows = self.gsc.get(tuple(json["dimensions"]), [])[json.get("startRow", 0) :][: json["rowLimit"]]
            return Response(
                200, {"rows": [{"keys": [r[d] for d in json["dimensions"]], **r} for r in rows]} if rows else {}
            )
        if "urlInspection" in url:
            found = self.index.get(json["inspectionUrl"], {"verdict": "NEUTRAL", "coverageState": "URL is unknown"})
            return Response(200, {"inspectionResult": {"indexStatusResult": found}})
        if "pagespeedonline" in url:
            params = kwargs.get("params") or {}
            answer = self.pagespeed.get((params.get("url"), params.get("strategy")))
            if answer is None:
                return Response(500, {"error": {"message": "Lighthouse returned error: NO_FCP"}})
            return Response(200, answer)
        return Response(404, {"error": {"message": f"no fake for {url}"}})


def month_of_google(clicks: int) -> FakeGoogle:
    """One month: two posts read, sources from search, X and Medium, and queries."""
    return FakeGoogle(
        ga4={
            (): [{"sessions": 300, "totalUsers": 250, "screenPageViews": 420, "engagedSessions": 180}],
            ("pagePath",): [
                {
                    "pagePath": "/docker-volumes/",
                    "screenPageViews": 300,
                    "totalUsers": 200,
                    "userEngagementDuration": 27000,
                },
                {
                    "pagePath": "/python-type-hints/",
                    "screenPageViews": 100,
                    "totalUsers": 90,
                    "userEngagementDuration": 3000,
                },
            ],
            ("pagePath", "event:scroll"): [{"pagePath": "/docker-volumes/", "eventCount": 150}],
            ("sessionDefaultChannelGroup",): [
                {
                    "sessionDefaultChannelGroup": "Organic Search",
                    "sessions": 200,
                    "engagedSessions": 120,
                    "userEngagementDuration": 24000,
                    "screenPageViews": 300,
                },
                {"sessionDefaultChannelGroup": "Referral", "sessions": 60, "screenPageViews": 70},
            ],
            ("sessionDefaultChannelGroup", "event:scroll"): [
                {"sessionDefaultChannelGroup": "Organic Search", "eventCount": 90}
            ],
            ("newVsReturning",): [
                {"newVsReturning": "new", "totalUsers": 200, "sessions": 220},
                {"newVsReturning": "returning", "totalUsers": 50, "sessions": 80},
            ],
            ("pageReferrer", "pagePath", "event:page_view"): [
                {
                    "pageReferrer": "https://medium.com/@jane/docker-volumes-123",
                    "pagePath": "/docker-volumes/",
                    "eventCount": 55,
                },
                {"pageReferrer": "https://example.com/", "pagePath": "/docker-volumes/", "eventCount": 300},
                {"pageReferrer": "https://www.google.com/", "pagePath": "/docker-volumes/", "eventCount": 100},
                {"pageReferrer": "", "pagePath": "/python-type-hints/", "eventCount": 80},
            ],
            ("sessionCampaignName", "sessionSource", "sessionMedium", "sessionDefaultChannelGroup"): [
                {
                    "sessionCampaignName": "docker-volumes",
                    "sessionSource": "twitter",
                    "sessionMedium": "social",
                    "sessionDefaultChannelGroup": "Organic Social",
                    "sessions": 70,
                    "engagedSessions": 30,
                },
                {
                    "sessionCampaignName": "(organic)",
                    "sessionSource": "google",
                    "sessionMedium": "organic",
                    "sessionDefaultChannelGroup": "Organic Search",
                    "sessions": 200,
                    "engagedSessions": 120,
                },
            ],
            (
                "pagePath",
                "sessionSource",
                "sessionDefaultChannelGroup",
                "sessionCampaignName",
                "event:newsletter_signup",
            ): [
                {
                    "pagePath": "/docker-volumes/",
                    "sessionSource": "google",
                    "sessionDefaultChannelGroup": "Organic Search",
                    "sessionCampaignName": "(organic)",
                    "eventCount": 4,
                },
                {
                    "pagePath": "/docker-volumes/",
                    "sessionSource": "twitter",
                    "sessionDefaultChannelGroup": "Organic Social",
                    "sessionCampaignName": "docker-volumes",
                    "eventCount": 2,
                },
            ],
            ("sessionSource", "sessionMedium", "sessionDefaultChannelGroup"): [
                {
                    "sessionSource": "google",
                    "sessionMedium": "organic",
                    "sessionDefaultChannelGroup": "Organic Search",
                    "sessions": 200,
                    "engagedSessions": 120,
                },
                {
                    "sessionSource": "t.co",
                    "sessionMedium": "referral",
                    "sessionDefaultChannelGroup": "Organic Social",
                    "sessions": 40,
                    "engagedSessions": 10,
                },
                {
                    "sessionSource": "medium.com",
                    "sessionMedium": "referral",
                    "sessionDefaultChannelGroup": "Referral",
                    "sessions": 60,
                    "engagedSessions": 50,
                },
            ],
            ("landingPage", "sessionSource", "sessionDefaultChannelGroup"): [
                {
                    "landingPage": "/docker-volumes/",
                    "sessionSource": "t.co",
                    "sessionDefaultChannelGroup": "Organic Social",
                    "sessions": 40,
                },
                {
                    "landingPage": "/docker-volumes/",
                    "sessionSource": "google",
                    "sessionDefaultChannelGroup": "Organic Search",
                    "sessions": 150,
                },
            ],
        },
        gsc={
            (): [{"clicks": clicks, "impressions": 5000, "ctr": clicks / 5000, "position": 12.3}],
            ("page",): [
                {
                    "page": "https://example.com/docker-volumes/",
                    "clicks": clicks,
                    "impressions": 3000,
                    "ctr": clicks / 3000,
                    "position": 9.5,
                },
                {
                    "page": "https://example.com/python-type-hints/",
                    "clicks": 2,
                    "impressions": 2000,
                    "ctr": 0.001,
                    "position": 25.0,
                },
            ],
            ("query",): [
                {
                    "query": "docker volumes",
                    "clicks": clicks,
                    "impressions": 2500,
                    "ctr": clicks / 2500,
                    "position": 9.0,
                },
                {"query": "python typing", "clicks": 1, "impressions": 900, "ctr": 0.0011, "position": 25.0},
            ],
            ("page", "query"): [
                {
                    "page": "https://example.com/docker-volumes/",
                    "query": "docker volumes",
                    "clicks": clicks,
                    "impressions": 2500,
                    "ctr": clicks / 2500,
                    "position": 9.0,
                },
                {
                    "page": "https://example.com/python-type-hints/",
                    "query": "python typing",
                    "clicks": 1,
                    "impressions": 900,
                    "ctr": 0.0011,
                    "position": 25.0,
                },
            ],
        },
    )
