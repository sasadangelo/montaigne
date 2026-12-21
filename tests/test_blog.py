"""The scripts that look after the whole blog: the audit, overlapping posts, internal links, refresh."""

import json
import audit
import internal_links
import overlap
import refresh
from montaigne_posts import find_post
from sites import page, write_site

# ------------------------------------------------------------------------------------------ audit.py


def test_audit_of_a_built_site(blog):
    site = write_site(
        blog,
        overrides={
            "/about/": page(
                "Test Blog",  # the same title as the home page
                '<h1>About</h1><a href="/gone/">a dead link</a>',
                "https://example.com/about/",
            ),
        },
    )
    report = audit.run(blog, site, offline=True, stale_months=24)
    assert [b.target for b in report.broken_links] == ["/gone/"]
    assert report.broken_links[0].pages == ["https://example.com/about/"]
    assert list(report.duplicate_titles) == ["Test Blog"]
    assert len(report.posts) == 3
    assert report.links_checked["external_results"] == "not fetched (--offline)"
    # Nothing links to the Python post in its text; the Compose post links to the volumes post.
    orphans = {o["slug"] for o in report.orphans}
    assert "python-type-hints" in orphans and "docker-volumes" not in orphans
    stale = {s["slug"]: s for s in report.stale}
    assert stale["docker-compose-volumes"]["versions"] >= 1
    assert any("No monthly KPIs" in n for n in report.notes)
    text = audit.render(report, 24)
    assert "## Broken links" in text and "`/gone/`" in text


def test_audit_without_a_built_site(blog):
    report = audit.run(blog, None, offline=True, stale_months=24)
    assert any("not built" in n for n in report.notes)
    assert all(p.page == {} for p in report.posts)


def test_audit_reports_repeated_findings_once(blog):
    for n in range(6):  # enough posts for a finding on all of them to be a theme's
        (blog.root / "_posts" / f"2024-07-0{n + 1}-note-{n}.md").write_text(
            f"---\ntitle: Note number {n} on containers\ndate: 2024-07-0{n + 1}\n---\nShort note {n}.\n"
        )
    report = audit.run(blog, None, offline=True, stale_months=24)
    assert any(s["check"] == "author" for s in report.site_wide)
    assert not any("author" in t for p in report.posts for t in p.top)


def test_audit_reads_decay_from_the_kpis(blog):
    folder = blog.root / ".montaigne" / "kpi"
    folder.mkdir(parents=True)
    decay = [{"slug": "docker-volumes", "page": "/docker-volumes", "clicks": 5, "change_month": -50}]
    (folder / "2026-11.json").write_text(json.dumps({"month": "2026-11", "analysis": {"decay": decay}}))
    report = audit.run(blog, None, offline=True, stale_months=24)
    assert report.decaying[0]["slug"] == "docker-volumes" and report.decaying[0]["month"] == "2026-11"


# ---------------------------------------------------------------------------------------- overlap.py


def test_overlap_pairs_the_posts_on_the_same_topic(blog):
    report = overlap.find_pairs(blog, 0.05)
    pairs = [{p.a.slug, p.b.slug} for p in report.pairs]
    assert {"docker-volumes", "docker-compose-volumes"} in pairs
    first = report.pairs[0]
    assert first.action in ("merge", "differentiate", "link")
    assert overlap.render(report, 10).startswith("#")


# --------------------------------------------------------------------------------- internal_links.py


def test_internal_links_both_ways(blog):
    report = internal_links.suggest(blog, find_post(blog, "backup-docker-volumes"), 5)
    targets = [s.post for s in report.outgoing]
    assert targets[0].startswith("Docker")
    assert all("post_url" in s.markup for s in report.outgoing)
    assert "Type hints" not in " ".join(targets)


def test_internal_links_know_what_is_already_linked(blog):
    report = internal_links.suggest(blog, find_post(blog, "docker-compose-volumes"), 5)
    linked = {s.post: s.already_linked for s in report.outgoing}
    assert linked.get("Docker volumes: keep your data when a container goes away") is True


# ---------------------------------------------------------------------------------------- refresh.py


def test_refresh_finds_what_aged(blog):
    report = refresh.build(blog, "docker-compose-volumes", True)
    assert report.updated == "2024-06-01"
    kinds = {d["kind"] for d in report.dated}
    assert {"version", "relative time"} <= kinds
    assert any("Offline" in n for n in report.notes)
    assert "Compose 2.24.0" in refresh.render(report)
