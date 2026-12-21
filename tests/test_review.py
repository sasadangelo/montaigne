"""The review's measured checks: score.py on the Markdown, seo_check.py on the built page, fact_check.py's claims."""

import fact_check
import pytest
import score
import seo_check
from montaigne_posts import find_post
from sites import page, write_site


def checks(report) -> set[str]:
    return {f.check for f in report.findings}


# ---------------------------------------------------------------------------------------- score.py


def test_score_measures_a_post(blog):
    report = score.measure(blog, find_post(blog, "docker-volumes"))
    m = report.measurements
    assert m["words"] > 80
    assert m["code_blocks"]["without_language"] == 0
    assert m["external_links"]["links"] == 1
    assert m["readability"]["formula"].startswith("Flesch")
    assert report.language == "en"


def test_score_findings_of_a_rough_draft(blog):
    report = score.measure(blog, find_post(blog, "backup-docker-volumes"))
    found = checks(report)
    assert {"author", "internal links", "code language", "og:image"} <= found
    severities = [f.severity for f in report.findings]
    assert severities == sorted(severities, key=["critical", "important", "minor"].index)
    assert all(0 <= c.cap <= c.max for c in report.caps)


def test_score_without_robots_txt(blog):
    (blog.root / "robots.txt").unlink()
    assert "robots_txt" in score.measure(blog, find_post(blog, "docker-volumes")).measurements


def test_score_render_is_markdown(blog):
    text = score.render(score.measure(blog, find_post(blog, "docker-volumes")))
    assert text.startswith("#")


# ------------------------------------------------------------------------------------- seo_check.py


def test_seo_check_of_a_good_page(blog):
    site = write_site(blog)
    report = seo_check.run(blog, find_post(blog, "docker-volumes"), None, "docker volumes", True, site)
    assert report.expected_url == "https://example.com/docker-volumes/"
    assert not [f for f in report.findings if f.severity == "critical"], report.findings
    assert report.checks["images"]["count"] == 2
    assert report.checks["title"]["chars"] <= 60


def test_seo_check_finds_the_page_problems(blog):
    site = write_site(
        blog,
        overrides={
            "/docker-volumes/": page(
                "Docker volumes",
                body=(
                    "<h1>One</h1><h1>Two</h1><h3>Skipped a level</h3>"
                    '<img src="/assets/img/hero.png" alt="Hero" loading="lazy">'
                    '<img src="/assets/img/gone.png" alt="Gone">'
                    '<a href="/no-such-page/">broken</a><a href="#nowhere">anchor</a>'
                ),
                canonical="http://localhost:4000/docker-volumes/",
                description="",
                image="/assets/img/hero.svg",
            )
        },
    )
    report = seo_check.run(blog, find_post(blog, "docker-volumes"), None, None, True, site)
    found = checks(report)
    assert {"build", "hero image", "missing image"} <= found
    assert any("H1" in f.detail or "h1" in f.check.lower() for f in report.findings)
    assert any(c["item"] == "Page speed signals" for c in report.caps)


def test_seo_check_without_a_built_site(blog):
    with pytest.raises(FileNotFoundError, match="not built"):
        seo_check.run(blog, find_post(blog, "docker-volumes"), None, None, True, blog.root / "_nowhere")


def test_seo_check_refuses_an_unpublished_post(blog):
    with pytest.raises(FileNotFoundError, match="published: false"):
        seo_check.run(blog, find_post(blog, "stub"), None, None, True, write_site(blog))


def test_article_region_prefers_the_post_content():
    root, _ = seo_check.parse('<body><nav>menu</nav><div class="post-content"><p>text</p></div></body>')
    region, how = seo_check.article_region(root)
    assert region.text() == "text"
    assert "post-content" in how


# ------------------------------------------------------------------------------------ fact_check.py


def test_fact_check_finds_unsourced_figures(blog):
    claims = fact_check.find_claims(blog, find_post(blog, "docker-compose-volumes"))
    assert len(claims) == 1
    assert claims[0].figures == ["2.24.0", "16"]
    assert claims[0].sourced_by == "none"


@pytest.mark.parametrize(
    "figure, text, found",
    [("1,500", "about 1500 users", True), ("2.24.0", "release 2.24.0 is out", True), ("42%", "only 41%", False)],
)
def test_fact_check_figure_variants(figure, text, found):
    assert fact_check.has_figure(figure, text) is found
