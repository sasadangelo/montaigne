import json
from datetime import date
from pathlib import Path
import pytest
from montaigne_posts import (
    Fetched,
    Post,
    TopicIndex,
    bare_urls,
    blocks,
    built_page,
    code_blocks,
    dated_mentions,
    find_post,
    kpi_months,
    last_updated,
    link_target,
    load_kpi,
    mask_code,
    page_key,
    plain_text,
    post_key,
    post_links,
    post_path,
    post_url,
    published_posts,
    sentences,
    split_front_matter,
    stopwords,
    strip_liquid,
    words,
)


def make_post(body: str, front_matter: dict | None = None, name: str = "2024-01-02-a-post.md") -> Post:
    return Post(Path(name), front_matter or {}, body, 5, True)


# ------------------------------------------------------------------------------------- reading posts


def test_front_matter_split_and_body_line():
    data, body, line = split_front_matter("---\ntitle: Hi\ntags: [a]\n---\nBody\n")
    assert data == {"title": "Hi", "tags": ["a"]}
    assert body == "Body\n"
    assert line == 5


@pytest.mark.parametrize("text", ["No front matter\n", "---\ntitle: [broken\n---\nBody\n", "---\nunclosed\n"])
def test_front_matter_missing_or_invalid_is_empty(text):
    data, _, _ = split_front_matter(text)
    assert data == {}


def test_post_properties_from_the_file_name():
    post = make_post("", {"categories": "DevOps", "tags": ["a", "b"]})
    assert post.slug == "a-post"
    assert post.date == date(2024, 1, 2)
    assert post.title == "a-post"
    assert post.categories == ["DevOps"]
    assert post.tags == ["a", "b"]
    assert make_post("", {"slug": "custom", "date": "2020-05-06 10:00"}).slug == "custom"
    assert make_post("", {"date": "2020-05-06 10:00"}).date == date(2020, 5, 6)


def test_published_posts_skip_unpublished_and_sort_by_date(blog):
    slugs = [p.slug for p in published_posts(blog)]
    assert slugs == ["python-type-hints", "docker-volumes", "docker-compose-volumes"]
    assert "stub" in [p.slug for p in published_posts(blog, include_unpublished=True)]


def test_find_post_by_slug_stem_and_path(blog):
    assert find_post(blog, "backup-docker-volumes").published is False
    assert find_post(blog, "2024-03-10-docker-volumes").slug == "docker-volumes"
    assert find_post(blog, str(blog.root / "_posts" / "2024-03-10-docker-volumes.md")).published is True
    with pytest.raises(FileNotFoundError):
        find_post(blog, "nothing-like-this")


# --------------------------------------------------------------------------------------------- URLs


@pytest.mark.parametrize(
    "permalink, expected",
    [
        ("/:slug/", "/docker-volumes/"),
        ("pretty", "/devops/2024/03/10/docker-volumes/"),
        ("date", "/devops/2024/03/10/docker-volumes.html"),
        ("/:categories/:title/", "/devops/docker-volumes/"),
        ("/:year/:i_month/:title:output_ext", "/2024/3/docker-volumes.html"),
    ],
)
def test_post_path_follows_the_permalink(blog, permalink, expected):
    blog.data["platform"]["permalink"] = permalink
    post = find_post(blog, "docker-volumes")
    assert post_path(blog, post) == expected


def test_post_url_and_key(blog):
    post = find_post(blog, "docker-volumes")
    assert post_url(blog, post) == "https://example.com/docker-volumes/"
    assert post_key(blog, post) == "/docker-volumes"


def test_built_page(blog):
    page = blog.root / "_site" / "docker-volumes" / "index.html"
    page.parent.mkdir(parents=True)
    page.write_text("<html></html>")
    assert built_page(blog, "/docker-volumes/") == page
    assert built_page(blog, "/missing/") is None


@pytest.mark.parametrize(
    "url, kind, path",
    [
        ("{{ site.baseurl }}/docker-volumes/", "internal", "/docker-volumes/"),
        ('{{ "/docker-volumes/" | relative_url }}', "internal", "/docker-volumes/"),
        ("{% post_url 2024-03-10-docker-volumes %}", "internal", "/docker-volumes/"),
        ("{% post_url 2099-01-01-nothing %}", "internal", "post_url:2099-01-01-nothing"),
        ("https://www.example.com/docker-volumes/", "internal", "/docker-volumes/"),
        ("/about/", "internal", "/about/"),
        ("https://docs.docker.com/", "external", "https://docs.docker.com/"),
        ("#named-volumes", "anchor", "#named-volumes"),
        ("mailto:jane@example.com", "mail", "mailto:jane@example.com"),
        ("ftp://example.org/file", "other", "ftp://example.org/file"),
    ],
)
def test_link_target(blog, url, kind, path):
    target = link_target(url, blog, published_posts(blog))
    assert (target.kind, target.path) == (kind, path)


def test_link_target_finds_the_post(blog):
    posts = published_posts(blog)
    assert link_target("/docker-volumes", blog, posts).post.slug == "docker-volumes"
    assert link_target("/about/", blog, posts).post is None


def test_strip_liquid():
    assert strip_liquid("{{ site.url }}{{ site.baseurl }}/x/") == "/x/"
    assert strip_liquid("{{- '/x/' | absolute_url -}}#top") == "/x/#top"


def test_page_key_matches_analytics_and_search_console():
    assert page_key("https://example.com/caf%C3%A9/?utm_source=x") == "/café"
    assert page_key("/café/#top") == "/café"
    assert page_key("https://example.com/") == "/"


# ----------------------------------------------------------------------------------------- Markdown


def test_code_blocks_fenced_and_highlight():
    body = "Text\n```python\nx = 1\n```\n{% highlight ruby %}\nputs 1\n{% endhighlight %}\n```\nbare\n```\n"
    found = code_blocks(make_post(body))
    assert [(b.language, b.lines) for b in found] == [("python", 1), ("ruby", 1), ("", 1)]
    assert found[0].line == 6  # body line 1 is file line 5


def test_mask_code_keeps_line_numbers():
    body = "a [link](x) `[no](y)`\n```\n[nor](z)\n```\n"
    masked = mask_code(body)
    assert masked.count("\n") == body.count("\n")
    assert "[nor]" not in masked and "[no]" not in masked and "[link]" in masked


def test_post_links_every_form():
    body = (
        "An [inline](https://a.example/) link and a [ref][r].\n"
        '<a href="https://b.example/">html <b>bold</b></a> and <https://c.example/>.\n'
        '![Alt](/img/x.png){:width="760"} <img src="/img/y.png" alt="Why">\n'
        "`[code](https://skip.example/)`\n"
        "[r]: https://d.example/\n"
    )
    links = post_links(make_post(body))
    assert [(link.url, link.image) for link in links] == [
        ("https://a.example/", False),
        ("https://d.example/", False),
        ("https://b.example/", False),
        ("https://c.example/", False),
        ("/img/x.png", True),
        ("/img/y.png", True),
    ]
    assert links[2].text == "html bold"
    assert links[4].attributes == '{:width="760"}'
    assert links[0].line == 5


def test_bare_urls_outside_links():
    body = "See https://bare.example/page. And [x](https://linked.example/).\n`https://code.example/`\n"
    assert bare_urls(make_post(body)) == [(5, "https://bare.example/page")]


def test_blocks_kinds_and_plain_text():
    body = (
        "# Title\n\nA **bold** [link](x) paragraph\ncontinued.\n\n- item one\n- item two\n\n> quoted\n\n"
        "| a | b |\n|---|---|\n| 1 | 2 |\n\n![img](x.png)\n*A caption*\n"
    )
    found = blocks(make_post(body))
    assert [b.kind for b in found] == ["heading", "paragraph", "item", "item", "quote", "table", "table", "caption"]
    assert found[0].level == 1
    assert found[1].text == "A bold link paragraph continued."
    assert plain_text("{% raw %}`code` and _em_ {{ x }}") == "code and em"


def test_sentences_and_words():
    assert sentences("Use e.g. Docker 2.5 here. Then stop! Why? Done") == [
        "Use e.g. Docker 2.5 here.",
        "Then stop!",
        "Why?",
        "Done",
    ]
    assert words("L'arte e la co-op, 42 volte") == ["L'arte", "e", "la", "co-op", "42", "volte"]


def test_stopwords_by_language():
    assert "della" in stopwords("it") and "the" in stopwords("it")
    assert "della" not in stopwords("en")


# -------------------------------------------------------------------------------------------- dates


def test_last_updated_reads_the_modified_key(blog):
    assert last_updated(blog, find_post(blog, "docker-compose-volumes")) == date(2024, 6, 1)
    assert last_updated(blog, find_post(blog, "docker-volumes")) == date(2024, 3, 10)
    blog.data["platform"]["modified_key"] = "sitemap.lastmod"
    post = make_post("", {"sitemap": {"lastmod": "2025-02-03"}})
    assert last_updated(blog, post) == date(2025, 2, 3)


def test_dated_mentions(blog):
    post = find_post(blog, "docker-compose-volumes")
    found = dated_mentions(post, "en", today=date(2026, 12, 1))
    kinds = {(m.kind, m.text) for m in found}
    assert ("relative time", "Currently") in kinds
    assert ("relative time", "the latest") in kinds
    assert ("version", "Compose 2.24.0") in kinds
    history = make_post("Linux was created in 1991. In 2023 it changed.", {"date": "2023-05-01"})
    years = [m.text for m in dated_mentions(history, "en", today=date(2026, 1, 1)) if m.kind == "year"]
    assert years == ["2023"]


# ------------------------------------------------------------------------------------------- topics


def test_topic_index_finds_the_closest_post(blog):
    posts = published_posts(blog)
    index = TopicIndex(posts, stopwords("en"))
    volumes, compose, python = (
        next(p for p in posts if p.slug == s) for s in ("docker-volumes", "docker-compose-volumes", "python-type-hints")
    )
    assert index.similarity(volumes, compose) > index.similarity(volumes, python)
    assert "docker" in " ".join(index.key_terms(volumes))


# --------------------------------------------------------------------------------------------- KPIs


def test_kpi_months_and_load(blog):
    assert kpi_months(blog) == [] and load_kpi(blog) is None
    folder = blog.root / ".montaigne" / "kpi"
    folder.mkdir(parents=True)
    for month in ("2026-10", "2026-11"):
        (folder / f"{month}.json").write_text(json.dumps({"month": month}))
    (folder / "index.json").write_text("{}")
    assert [p.stem for p in kpi_months(blog)] == ["2026-10", "2026-11"]
    assert load_kpi(blog)["month"] == "2026-11"
    assert load_kpi(blog, "2026-10")["month"] == "2026-10"
    assert load_kpi(blog, "2025-01") is None


# ---------------------------------------------------------------------------------------------- web


@pytest.mark.parametrize(
    "fetched, verdict",
    [
        (Fetched("https://a/", 200, "https://a/"), "ok"),
        (Fetched("https://a/", 200, "https://a/?x=1"), "ok"),
        (Fetched("https://a/", 200, "https://b/"), "redirected"),
        (Fetched("https://a/", 404), "broken"),
        (Fetched("https://a/", 999), "blocked"),
        (Fetched("https://a/", None, error="timed out"), "unverified"),
        (Fetched("https://a/", None, error="Name or service not known"), "error"),
    ],
)
def test_fetch_verdicts(fetched, verdict):
    assert fetched.verdict == verdict
