#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""
seo_check.py — on-page SEO check of a post's built page.

score.py reads the Markdown; this script reads what search engines and social sites receive: the
HTML page of the post in the built site (_site/), or the live page with --url. It checks:

- <title>, meta description, canonical link (absolute, on the blog's domain, the post's own URL),
  robots meta, robots.txt rules, the sitemap;
- one H1 on the page and the heading levels of the article (H2 under H1, H3 under H2, ...);
- every link of the article: internal links resolve to a page of the site, external links answer,
  #anchors exist on the page, nothing points to localhost;
- images: alt text, width and height, lazy loading (never on the first), files that exist;
- Open Graph and Twitter tags, with an og:image social sites can show (absolute, not SVG);
- JSON-LD: valid, one BlogPosting (or Article) with headline, image, dates, author, publisher;
  BreadcrumbList;
- html lang, meta viewport, the article's word count, and the main keyword's placement with
  --keyword.

Build the site first, with production URLs (drafts included when the post is a draft):

  JEKYLL_ENV=production bundle exec jekyll build --drafts

Usage:
  uv run seo_check.py <slug or path>                    # the page in _site/
  uv run seo_check.py <slug or path> --keyword "docker volumes"
  uv run seo_check.py <slug or path> --url <live URL>   # the live page instead of _site/
  uv run seo_check.py <slug or path> --site <folder>    # a site built elsewhere (destination: in _config.yml)
  uv run seo_check.py <slug or path> --offline          # do not fetch external links
  uv run seo_check.py <slug or path> --json
"""

import html
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from montaigne_posts import (  # noqa: E402
    Post,
    fetch,
    fetch_all,
    find_post,
    post_path,
    site_base_path,
    stopwords,
    tokenize,
)
from montaigne_profile import Profile, load_profile_or_exit  # noqa: E402

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
CONTENT_CLASS = re.compile(
    r"\b(post[-_]?(content|body|main)|entry[-_]?content|article[-_]?(content|body)|markdown-body|prose|e-content)\b",
    re.I,
)
LOCALHOST = re.compile(r"^https?://(localhost|127\.0\.0\.1|0\.0\.0\.0)(:\d+)?", re.I)
SOCIAL_IMAGE_TYPES = (".png", ".jpg", ".jpeg", ".webp", ".gif")


# ------------------------------------------------------------------------------------------ HTML


@dataclass
class Node:
    """An element of the page."""

    tag: str
    attrs: dict[str, str]
    children: list["Node | str"] = field(default_factory=list)
    parent: "Node | None" = None

    def find_all(self, tags: str | set[str]) -> list["Node"]:
        """Every element below this one with one of the tags, in document order."""
        wanted = {tags} if isinstance(tags, str) else tags
        found = []
        for child in self.children:
            if isinstance(child, Node):
                if child.tag in wanted:
                    found.append(child)
                found += child.find_all(wanted)
        return found

    def elements(self) -> list["Node"]:
        """Every element below this one."""
        found = []
        for child in self.children:
            if isinstance(child, Node):
                found.append(child)
                found += child.elements()
        return found

    def text(self) -> str:
        """The element's text, scripts and styles excluded."""
        parts = []
        for child in self.children:
            if isinstance(child, str):
                parts.append(child)
            elif child.tag not in ("script", "style", "noscript", "template"):
                parts.append(child.text())
                if child.tag in ("p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "br", "div", "tr"):
                    parts.append(" ")
        return re.sub(r"\s+", " ", "".join(parts)).strip()

    def get(self, name: str) -> str:
        return self.attrs.get(name, "") or ""


class _TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("document", {})
        self.stack = [self.root]
        self.scripts: list[tuple[dict[str, str], str]] = []
        self._script: tuple[dict[str, str], list[str]] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = Node(tag, {k: v or "" for k, v in attrs}, parent=self.stack[-1])
        self.stack[-1].children.append(node)
        if tag == "script":
            self._script = (node.attrs, [])
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in VOID and self.stack[-1].tag == tag:
            self.stack.pop()

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._script:
            self.scripts.append((self._script[0], "".join(self._script[1])))
            self._script = None
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data: str) -> None:
        if self._script is not None:
            self._script[1].append(data)
            return
        self.stack[-1].children.append(data)


def parse(markup: str) -> tuple[Node, list[tuple[dict[str, str], str]]]:
    """The page as a tree, and its scripts (attributes, content)."""
    builder = _TreeBuilder()
    builder.feed(markup)
    builder.close()
    return builder.root, builder.scripts


def article_region(root: Node) -> tuple[Node, str]:
    """
    The element that holds the post, without the site's menus and footer.

    Args:
        root: The page

    Returns:
        The element, and how it was found
    """
    for node in root.elements():
        marker = f"{node.get('class')} {node.get('id')}"
        if node.tag in ("div", "section", "article", "main") and CONTENT_CLASS.search(marker):
            return (
                node,
                f"<{node.tag} {('class=' + node.get('class')) if node.get('class') else 'id=' + node.get('id')}>",
            )
    for tag in ("article", "main"):
        found = root.find_all(tag)
        if found:
            return found[0], f"<{tag}>"
    body = root.find_all("body")
    return (body[0] if body else root), "<body>"


# ---------------------------------------------------------------------------------------- report


@dataclass
class Finding:
    """A problem found on the page."""

    severity: str  # critical, important, minor
    check: str
    detail: str


@dataclass
class Report:
    """Everything seo_check.py found on a page."""

    page: str
    expected_url: str
    checks: dict[str, object] = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)
    caps: list[dict[str, object]] = field(default_factory=list)
    passed: list[str] = field(default_factory=list)

    def add(self, severity: str, check: str, detail: str) -> None:
        self.findings.append(Finding(severity, check, detail))

    def ok(self, what: str) -> None:
        self.passed.append(what)

    def cap(self, category: str, item: str, maximum: int, cap: int, why: str) -> None:
        self.caps.append(
            {"category": category, "item": item, "cap": max(0, min(maximum, cap)), "max": maximum, "why": why}
        )


class Page:
    """The page under check: where it comes from, and how its links resolve."""

    def __init__(self, profile: Profile, markup: str, url: str, site: Path | None) -> None:
        self.profile = profile
        self.url = url  # the page's own URL (expected public URL, or the live URL)
        self.site = site  # the built site's folder, None for a live page
        self.root, self.scripts = parse(markup)
        self.head = (self.root.find_all("head") or [self.root])[0]
        # A site built by `jekyll serve` writes http://localhost:4000 in every absolute URL: report it once.
        self.dev_build = site is not None and any(
            LOCALHOST.match(u) for u in self.links("canonical") + self.meta("og:url")
        )

    def meta(self, key: str) -> list[str]:
        """The content of every <meta name|property=key>."""
        return [
            m.get("content")
            for m in self.root.find_all("meta")
            if m.get("name").lower() == key or m.get("property").lower() == key
        ]

    def links(self, rel: str) -> list[str]:
        return [n.get("href") for n in self.root.find_all("link") if rel in n.get("rel").lower().split()]

    def local_path(self, href: str) -> str | None:
        """The site path of an internal link, without baseurl; None for an external one."""
        absolute = urljoin(self.url, href)
        target, page = urlparse(absolute), urlparse(self.url)
        blog = urlparse(str(self.profile.get("blog.url", "")))
        hosts = {page.netloc.lower().removeprefix("www."), blog.netloc.lower().removeprefix("www.")}
        if self.dev_build and LOCALHOST.match(absolute):
            hosts.add(target.netloc.lower())
        if target.scheme not in ("http", "https") or target.netloc.lower().removeprefix("www.") not in hosts:
            return None
        path = target.path
        base = site_base_path(self.profile)
        if base and path.startswith(base):
            path = path[len(base) :] or "/"
        return path

    def site_file(self, path: str) -> Path | None:
        """The built file that serves a site path."""
        if self.site is None:
            return None
        relative = unquote(path).lstrip("/")
        for candidate in (self.site / relative, self.site / relative / "index.html", self.site / f"{relative}.html"):
            if candidate.is_file():
                return candidate
        return None


# ---------------------------------------------------------------------------------------- checks


def check_head(page: Page, post: Post, report: Report, expected: str) -> None:
    """Title, description, canonical, robots meta, lang, viewport."""
    titles = [t.text() for t in page.head.find_all("title")]
    title = titles[0] if titles else ""
    report.checks["title"] = {"text": title, "chars": len(title), "target": "30–60"}
    if not title:
        report.add("critical", "title", "the page has no <title>: search results will make one up")
    else:
        if len(titles) > 1:
            report.add("important", "title", f"{len(titles)} <title> elements: keep one")
        if len(title) > 70:
            report.add(
                "important",
                "title",
                f"<title> of {len(title)} characters: search results cut it after ~60 "
                "(set a shorter seo_title or title)",
            )
        elif len(title) > 60:
            report.add("minor", "title", f"<title> of {len(title)} characters: may be cut after ~60")
        elif len(title) < 30:
            report.add("minor", "title", f"<title> of {len(title)} characters: room left for the main keyword")
        else:
            report.ok(f"<title> of {len(title)} characters (30–60)")

    descriptions = page.meta("description")
    description = descriptions[0].strip() if descriptions else ""
    report.checks["meta_description"] = {"chars": len(description), "target": "70–160"}
    # jekyll-seo-tag takes the description from `description`, then from `excerpt`.
    source = "description" if post.front_matter.get("description") else "excerpt"
    excerpt = html.unescape(str(post.front_matter.get(source) or "")).strip()
    if not description:
        report.add("critical", "meta description", 'no <meta name="description">: set the post\'s excerpt')
    else:
        if len(descriptions) > 1:
            report.add("important", "meta description", f"{len(descriptions)} meta descriptions: keep one")
        if len(description) > 160:
            report.add(
                "important", "meta description", f"{len(description)} characters: search results cut it after ~160"
            )
        elif len(description) < 50:
            report.add(
                "important",
                "meta description",
                f"only {len(description)} characters: too short to describe the post",
            )
        elif len(description) < 70:
            report.add("minor", "meta description", f"{len(description)} characters: aim for 70–160")
        else:
            report.ok(f"meta description of {len(description)} characters (70–160)")
        if excerpt and _plain(excerpt) != _plain(description):
            report.add(
                "minor",
                "meta description",
                f"differs from the front matter's {source}: the theme takes it from somewhere else",
            )

    canonicals = page.links("canonical")
    report.checks["canonical"] = canonicals
    if not canonicals:
        report.add("critical", "canonical", 'no <link rel="canonical">')
    elif len(canonicals) > 1:
        report.add("critical", "canonical", f"{len(canonicals)} canonical links: {', '.join(canonicals)}")
    else:
        canonical = canonicals[0]
        if LOCALHOST.match(canonical):
            if not page.dev_build:
                report.add("critical", "canonical", f"{canonical} points to localhost")
        elif not canonical.startswith("http"):
            report.add("important", "canonical", f"{canonical} is relative: it must be absolute")
        elif _strip(canonical) != _strip(expected) and not page.dev_build:
            report.add("critical", "canonical", f"{canonical} is not the post's URL {expected}")
        else:
            report.ok("canonical is the post's own URL")
        if canonical.startswith("http://") and str(page.profile.get("blog.url", "")).startswith("https://"):
            if not LOCALHOST.match(canonical):
                report.add("important", "canonical", "http:// on an https:// site")
        og_url = page.meta("og:url")
        if og_url and _strip(og_url[0]) != _strip(canonical):
            report.add("minor", "og:url", f"og:url {og_url[0]} differs from the canonical")

    robots = " ".join(page.meta("robots") + page.meta("googlebot")).lower()
    report.checks["robots_meta"] = robots or None
    if "noindex" in robots:
        report.add("critical", "robots meta", "noindex: the page will not be in search results")
    elif "nofollow" in robots:
        report.add("important", "robots meta", "nofollow: search engines will not follow the post's links")
    else:
        report.ok("robots meta allows indexing")

    html_nodes = page.root.find_all("html")
    lang = html_nodes[0].get("lang") if html_nodes else ""
    language = str(page.profile.get("blog.language", "en")).lower()
    report.checks["lang"] = lang
    if not lang:
        report.add("minor", "lang", "<html> has no lang attribute")
    elif lang.lower().split("-")[0] != language.split("-")[0]:
        report.add("minor", "lang", f"<html lang=\"{lang}\"> but the blog writes in '{language}'")
    viewport = page.meta("viewport")
    if not viewport:
        report.add("important", "viewport", 'no <meta name="viewport">: the page is not mobile-friendly')
        report.cap("Technical Elements", "Mobile-friendliness", 2, 0, "no meta viewport")
    else:
        report.ok("meta viewport")


def _plain(text: str) -> str:
    """Text compared without the typography Jekyll adds (curly quotes, dashes) or entities."""
    text = html.unescape(text).translate(str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-"}))
    return re.sub(r"\s+", " ", text).strip()


def _strip(url: str) -> str:
    return url.split("#")[0].rstrip("/").lower()


def check_headings(page: Page, region: Node, report: Report) -> None:
    """One H1 on the page; no skipped level in the article."""
    h1s = [h.text() for h in page.root.find_all("h1")]
    report.checks["h1"] = h1s
    problems = 0
    if len(h1s) != 1:
        problems += 1
        report.add(
            "critical", "H1", f"{len(h1s)} H1 on the page ({'; '.join(h1s) or 'none'}): there must be exactly one"
        )
    else:
        report.ok("one H1")
    level = 1
    sequence = []
    for h in region.find_all({"h1", "h2", "h3", "h4", "h5", "h6"}):
        current = int(h.tag[1])
        sequence.append(f"H{current}")
        if current > level + 1:
            problems += 1
            report.add("critical", "heading levels", f"H{current} '{h.text()}' after an H{level}: use H{level + 1}")
        level = current
    report.checks["heading_sequence"] = " ".join(sequence)
    report.cap(
        "SEO Optimization",
        "Heading hierarchy and purpose fit",
        5,
        2 if problems else 5,
        f"{len(h1s)} H1, {problems} level problems on the built page",
    )


def check_links(page: Page, region: Node, report: Report, offline: bool) -> None:
    """Internal links resolve, external links answer, anchors exist, nothing points to localhost."""
    ids = {n.get("id") for n in page.root.elements() if n.get("id")} | {
        n.get("name") for n in page.root.find_all("a") if n.get("name")
    }
    internal, external, anchors = [], {}, 0
    for a in region.find_all("a"):
        href = a.get("href").strip()
        text = a.text() or a.get("aria-label") or href
        if not href or href.startswith(("mailto:", "tel:", "javascript:")):
            continue
        if LOCALHOST.match(href) and not page.dev_build:
            report.add("critical", "link to localhost", f"'{text}' → {href}")
            continue
        if href.startswith("#"):
            anchors += 1
            if unquote(href[1:]) not in ids and href != "#":
                report.add("important", "broken anchor", f"'{text}' → {href}: no element with that id")
            continue
        path = page.local_path(href)
        if path is None:
            external.setdefault(urljoin(page.url, href), text)
            continue
        internal.append((href, path, text))
        fragment = urlparse(href).fragment
        if fragment and _strip(urljoin(page.url, href)) == _strip(page.url) and fragment not in ids:
            report.add("important", "broken anchor", f"'{text}' → {href}: no element with that id")

    broken_internal = 0
    if page.site is not None:
        for href, path, text in internal:
            if page.site_file(path) is None:
                broken_internal += 1
                report.add("critical", "broken internal link", f"'{text}' → {href}: no such page in the built site")
    elif not offline:
        results = fetch_all([urljoin(page.url, h) for h, _, _ in internal])
        for href, path, text in internal:
            result = results[urljoin(page.url, href)]
            if result.verdict in ("broken", "error"):
                broken_internal += 1
                report.add("critical", "broken internal link", f"'{text}' → {href}: {result.status or result.error}")

    counts = {"ok": 0, "redirected": 0, "blocked": 0, "unverified": 0, "broken": 0, "error": 0}
    if not offline and external:
        results = fetch_all(list(external), timeout=10)
        for url, result in results.items():
            counts[result.verdict] += 1
            text = external[url]
            if result.verdict == "broken":
                report.add("important", "broken external link", f"'{text}' → {url}: HTTP {result.status}")
            elif result.verdict == "error":
                report.add("important", "broken external link", f"'{text}' → {url}: {result.error}")
            elif result.verdict == "blocked":
                report.add(
                    "minor",
                    "external link to check",
                    f"'{text}' → {url}: HTTP {result.status} (the site refuses automated clients; open it by hand)",
                )
            elif result.verdict == "unverified":
                report.add("minor", "external link to check", f"'{text}' → {url}: {result.error} (open it by hand)")
            elif result.verdict == "redirected":
                report.add("minor", "redirected link", f"'{text}' → {url} now redirects to {result.final_url}")
    report.checks["links"] = {
        "internal": len(internal),
        "broken_internal": broken_internal,
        "external": len(external),
        "external_results": counts if not offline else "not fetched (--offline)",
        "anchors": anchors,
    }
    if not broken_internal and not counts["broken"] and not counts["error"]:
        report.ok(
            f"{len(internal)} internal and {len(external)} external links, none broken"
            + (" (external not fetched)" if offline else "")
        )


def check_images(page: Page, post: Post, region: Node, report: Report) -> None:
    """Alt text, dimensions, lazy loading, files that exist."""
    images = region.find_all("img")
    no_alt = no_size = missing = 0
    hero_name = str(post.front_matter.get("image") or "").rsplit("/", 1)[-1]
    names = [(img.get("src") or img.get("data-src")).rsplit("/", 1)[-1] for img in images]
    hero = names.index(hero_name) if hero_name in names else 0
    for i, img in enumerate(images):
        src = img.get("src") or img.get("data-src")
        name = src.rsplit("/", 1)[-1] or src
        is_hero = i == hero
        if "alt" not in img.attrs:
            no_alt += 1
            report.add("minor", "alt text", f"{name}: no alt attribute")
        elif not img.get("alt").strip() and is_hero:
            no_alt += 1
            report.add("minor", "alt text", f"{name}: empty alt on the hero image")
        if not (img.get("width") and img.get("height")):
            no_size += 1
            if is_hero:
                report.add("minor", "image size", f"{name}: no width and height, the layout shifts while it loads")
        lazy = img.get("loading").lower() == "lazy"
        if is_hero and lazy:
            report.add("important", "hero image", f'{name}: loading="lazy" on the first image delays the LCP')
            report.cap("Technical Elements", "Page speed signals", 2, 1, "lazy-loaded hero image")
        path = page.local_path(src) if src and not src.startswith("data:") else None
        if path is not None and page.site is not None and page.site_file(path) is None:
            missing += 1
            report.add("critical", "missing image", f"{src}: not in the built site")
    report.checks["images"] = {"count": len(images), "without_alt": no_alt, "without_size": no_size, "missing": missing}
    if images and not (no_alt or missing):
        report.ok(f"{len(images)} images with alt text, all present")


def check_social(page: Page, report: Report) -> None:
    """Open Graph and Twitter tags; an og:image the social sites can show."""
    tags = {
        key: page.meta(key)
        for key in ("og:title", "og:description", "og:image", "og:url", "og:type", "twitter:card", "twitter:image")
    }
    missing = [k for k, v in tags.items() if not v]
    report.checks["social_tags"] = {k: (v[0] if v else None) for k, v in tags.items()}
    for key in missing:
        severity = "important" if key in ("og:title", "og:image", "twitter:card") else "minor"
        report.add(severity, "social tags", f"no {key}")
    image = tags["og:image"][0] if tags["og:image"] else ""
    image_ok = True
    if image:
        if not image.startswith("http"):
            image_ok = False
            report.add("important", "og:image", f"{image} is relative: social sites need an absolute URL")
        elif LOCALHOST.match(image) and not page.dev_build:
            image_ok = False
            report.add("critical", "og:image", f"{image} points to localhost")
        if not urlparse(image).path.lower().endswith(SOCIAL_IMAGE_TYPES):
            image_ok = False
            report.add(
                "important",
                "og:image",
                f"{image.rsplit('/', 1)[-1]}: X, LinkedIn, Facebook and Substack do "
                "not show SVG previews; use a PNG (the social_image.rb plugin renders one)",
            )
        path = page.local_path(image)
        if path is not None and page.site is not None and page.site_file(path) is None:
            image_ok = False
            report.add("critical", "og:image", f"{image}: not in the built site")
    og_type = tags["og:type"][0] if tags["og:type"] else ""
    if og_type and og_type != "article":
        report.add("minor", "og:type", f"og:type is '{og_type}', a post is an 'article'")
    if not missing and image_ok:
        report.ok("Open Graph and Twitter tags, og:image fit for previews")
    report.cap(
        "Technical Elements",
        "OG / social meta tags",
        2,
        0 if not image else 2 if image_ok and not missing else 1,
        f"{len(missing)} tags missing, og:image {'fit' if image_ok else 'not fit'} for previews",
    )


def _flatten(data: object) -> list[dict]:
    """Every JSON-LD object, @graph included."""
    if isinstance(data, list):
        return [o for item in data for o in _flatten(item)]
    if isinstance(data, dict):
        found = [data]
        for key in ("@graph",):
            if key in data:
                found += _flatten(data[key])
        return found
    return []


def _types(obj: dict) -> list[str]:
    value = obj.get("@type", [])
    return value if isinstance(value, list) else [value]


def check_structured_data(page: Page, report: Report) -> None:
    """JSON-LD: valid; BlogPosting with its properties; Person, Organization, BreadcrumbList."""
    objects = []
    for attrs, content in page.scripts:
        if attrs.get("type", "").lower() != "application/ld+json":
            continue
        try:
            objects += _flatten(json.loads(content))
        except json.JSONDecodeError as e:
            report.add("critical", "JSON-LD", f"a JSON-LD block is not valid JSON: {e}")
    types = [t for o in objects for t in _types(o)]
    report.checks["json_ld_types"] = types
    postings = [o for o in objects if {"BlogPosting", "Article", "NewsArticle", "TechArticle"} & set(_types(o))]
    if not postings:
        report.add("important", "JSON-LD", "no BlogPosting or Article: search engines do not see the page as a post")
    elif len(postings) > 1:
        report.add(
            "important",
            "JSON-LD",
            f"{len(postings)} BlogPosting/Article blocks: keep one (the theme and jekyll-seo-tag both write one?)",
        )
    has_person = has_org = False
    for posting in postings[:1]:
        for key in ("headline", "image", "datePublished", "author", "publisher"):
            if not posting.get(key):
                report.add(
                    "important" if key in ("headline", "author", "datePublished") else "minor",
                    "JSON-LD",
                    f"BlogPosting without {key}",
                )
        if len(str(posting.get("headline", ""))) > 110:
            report.add("minor", "JSON-LD", "headline over 110 characters")
        if not posting.get("dateModified"):
            report.add("minor", "JSON-LD", "BlogPosting without dateModified")
        author = posting.get("author")
        authors = author if isinstance(author, list) else [author] if author else []
        has_person = any(isinstance(a, dict) and "Person" in _types(a) for a in authors)
        if authors and not any(isinstance(a, dict) and a.get("url") for a in authors):
            report.add("minor", "JSON-LD", "author without a url (an about page strengthens E-E-A-T)")
        publisher = posting.get("publisher")
        has_org = isinstance(publisher, dict) and "Organization" in _types(publisher)
        if has_org and not publisher.get("logo"):
            report.add("minor", "JSON-LD", "publisher without a logo")
    has_person = has_person or "Person" in types
    has_org = has_org or "Organization" in types
    has_breadcrumb = "BreadcrumbList" in types
    if not has_breadcrumb:
        report.add("minor", "JSON-LD", "no BreadcrumbList")
    localhost = [o for o in objects if LOCALHOST.search(json.dumps(o)) or "localhost:" in json.dumps(o)]
    if localhost and not page.dev_build:
        report.add("critical", "JSON-LD", "JSON-LD URLs point to localhost")
    baseline = sum([bool(postings), has_person, has_org, has_breadcrumb])
    report.cap(
        "Technical Elements",
        "Schema markup baseline",
        4,
        baseline,
        f"BlogPosting {'yes' if postings else 'no'}, Person {'yes' if has_person else 'no'}, "
        f"Organization {'yes' if has_org else 'no'}, BreadcrumbList {'yes' if has_breadcrumb else 'no'}",
    )
    if postings and len(postings) == 1 and not localhost:
        report.ok("one BlogPosting in valid JSON-LD")


def _robots_rules(text: str) -> list[tuple[str, str]]:
    """The allow/disallow rules that apply to every crawler (*) and to Googlebot."""
    rules, agents, in_rules = [], [], False
    for raw in text.splitlines():
        key, _, value = raw.split("#")[0].partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            if in_rules:
                agents, in_rules = [], False
            agents.append(value.lower())
        elif key in ("allow", "disallow"):
            in_rules = True
            if value and ("*" in agents or "googlebot" in agents):
                rules.append((key, value))
    return rules


def _robots_blocks(rules: list[tuple[str, str]], path: str) -> str | None:
    """The disallow rule that blocks the path, or None. The longest matching rule wins."""
    best = None
    for kind, pattern in rules:
        regex = "^" + re.escape(pattern).replace(r"\*", ".*").replace(r"\$", "$")
        if re.match(regex, path) and (best is None or len(pattern) > len(best[1])):
            best = (kind, pattern)
    return best[1] if best and best[0] == "disallow" else None


def check_crawling(page: Page, report: Report, path: str) -> None:
    """robots.txt does not block the page; the sitemap lists it."""
    robots = ""
    if page.site is not None and (page.site / "robots.txt").is_file():
        robots = (page.site / "robots.txt").read_text(encoding="utf-8", errors="replace")
    elif page.site is None:
        result = fetch(urljoin(page.url, "/robots.txt"))
        robots = result.body if result.verdict == "ok" else ""
    rule = _robots_blocks(_robots_rules(robots), unquote(site_base_path(page.profile) + path)) if robots else None
    if rule:
        report.add("critical", "robots.txt", f"'Disallow: {rule}' blocks this page")
        report.cap("AI Citation Readiness", "AI crawler accessibility", 2, 0, f"robots.txt Disallow: {rule}")
    else:
        report.ok("robots.txt allows the page")

    if page.site is None:
        return
    locations = []
    for sitemap in page.site.glob("*sitemap*.xml"):
        locations += re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sitemap.read_text(encoding="utf-8", errors="replace"))
    if not locations:
        report.add("minor", "sitemap", "no sitemap in the built site (jekyll-sitemap writes one)")
        return
    wanted = {_strip(site_base_path(page.profile) + path)}
    if page.dev_build:  # `jekyll serve` writes the sitemap without the baseurl
        wanted.add(_strip(path))
    listed = any(
        _strip(unquote(urlparse(loc).path)) in wanted or _strip(urlparse(loc).path) in wanted for loc in locations
    )
    report.checks["in_sitemap"] = listed
    if listed:
        report.ok("listed in the sitemap")
    else:
        report.add("important", "sitemap", "the sitemap does not list the page")


def check_keyword(page: Page, post: Post, region: Node, report: Report, keyword: str) -> None:
    """Where the main keyword appears: title, H1, slug, description, first 100 words, an H2, an image alt."""
    terms = tokenize(keyword, stopwords(str(page.profile.get("blog.language", "en"))))
    if not terms:
        return

    def has(text: str) -> bool:
        found = set(tokenize(text, set()))
        return all(t in found or any(f.startswith(t[:5]) for f in found if len(t) > 5) for t in terms)

    titles = page.head.find_all("title")
    h1s = page.root.find_all("h1")
    text = region.text()
    placement = {
        "the <title>": has(titles[0].text()) if titles else False,
        "the H1": any(has(h.text()) for h in h1s),
        "the slug": has(post.slug.replace("-", " ")),
        "the meta description": has(" ".join(page.meta("description"))),
        "the first 100 words": has(" ".join(text.split()[:100])),
        "any H2": any(has(h.text()) for h in region.find_all("h2")),
        "any image alt": any(has(i.get("alt")) for i in region.find_all("img")),
    }
    report.checks["keyword"] = {"keyword": keyword, **placement}
    missing = [k for k, v in placement.items() if not v]
    for where in missing:
        severity = "important" if where in ("the <title>", "the H1", "the first 100 words") else "minor"
        report.add(severity, "keyword", f"'{keyword}' is not in {where}")
    if not missing:
        report.ok(f"'{keyword}' in title, H1, slug, description, opening, an H2 and an image alt")


# ------------------------------------------------------------------------------------------- run


def locate_built_page(profile: Profile, post: Post, site: Path) -> tuple[Path | None, str]:
    """The post's page in the built site, and the URL path it was found at."""
    path = post_path(profile, post)
    relative = unquote(path).lstrip("/")
    for candidate in (site / relative / "index.html", site / relative, site / f"{relative.rstrip('/')}.html"):
        if candidate.is_file():
            return candidate, path
    # Drafts built with --drafts take their date from the file: look for the slug instead.
    for candidate in sorted(site.rglob(f"{post.slug}/index.html")) + sorted(site.rglob(f"{post.slug}.html")):
        return candidate, "/" + str(candidate.relative_to(site)).removesuffix("index.html")
    return None, path


def run(
    profile: Profile, post: Post, url: str | None, keyword: str | None, offline: bool, site: Path | None = None
) -> Report:
    """
    Check the post's page.

    Args:
        profile: The blog's profile
        post: The draft or post
        url: The live URL to check instead of the built site
        keyword: The post's main keyword, or None
        offline: Do not fetch external links
        site: The built site's folder (default _site/ of the blog)

    Returns:
        The report

    Raises:
        FileNotFoundError: The site is not built, or the page is not in it
    """
    blog = str(profile.get("blog.url", "")).rstrip("/")
    if post.unpublished:
        raise FileNotFoundError(f"'{post.slug}' has published: false in its front matter: it is not on the site")
    if url:
        result = fetch(url)
        if result.verdict not in ("ok", "redirected") or not result.body:
            raise FileNotFoundError(f"{url} answered {result.status or result.error}")
        path = urlparse(result.final_url or url).path
        base = site_base_path(profile)
        path = path[len(base) :] if base and path.startswith(base) else path
        page = Page(profile, result.body, result.final_url or url, None)
        report = Report(url, blog + path)
    else:
        site = site or profile.root / "_site"
        if not site.is_dir():
            raise FileNotFoundError(
                "the site is not built: run JEKYLL_ENV=production bundle exec jekyll build --drafts"
            )
        file, path = locate_built_page(profile, post, site)
        if file is None:
            raise FileNotFoundError(
                f"no page for '{post.slug}' in _site/ (expected {path}): build the site again, "
                "with --drafts for a draft"
            )
        page = Page(profile, file.read_text(encoding="utf-8", errors="replace"), blog + path, site)
        shown = file.relative_to(profile.root) if profile.root in file.parents else file
        report = Report(str(shown), blog + path)

    region, how = article_region(page.root)
    report.checks["article"] = how
    report.checks["words"] = len(region.text().split())
    if page.dev_build:
        report.add(
            "critical",
            "build",
            "the site was built for development (URLs point to localhost): rebuild it "
            "with JEKYLL_ENV=production bundle exec jekyll build --drafts, then check again",
        )
    check_head(page, post, report, blog + path)
    check_headings(page, region, report)
    check_links(page, region, report, offline)
    check_images(page, post, region, report)
    check_social(page, report)
    check_structured_data(page, report)
    check_crawling(page, report, path)
    if keyword:
        check_keyword(page, post, region, report, keyword)
    order = {"critical": 0, "important": 1, "minor": 2}
    report.findings.sort(key=lambda f: order[f.severity])
    return report


def render(report: Report) -> str:
    """The report as Markdown."""
    icons = {"critical": "🔴", "important": "🟡", "minor": "🔵"}
    out = [
        f"# On-page SEO: {report.expected_url}",
        "",
        f"Page: `{report.page}` · article found as {report.checks.get('article')} · {report.checks.get('words')} words",
        "",
    ]
    out += [f"## Findings ({len(report.findings)})", ""]
    out += [f"- {icons[f.severity]} **{f.check}**: {f.detail}" for f in report.findings] or ["None."]
    out += ["", "## Passed", ""] + [f"- ✅ {p}" for p in report.passed]
    out += ["", "## Details", "", "| Check | Value |", "| --- | --- |"]
    for key, value in report.checks.items():
        if isinstance(value, dict):
            value = ", ".join(f"{k}: {v}" for k, v in value.items())
        elif isinstance(value, list):
            value = "; ".join(str(v) for v in value) or "none"
        out.append(f"| {key.replace('_', ' ')} | {str(value).replace('|', '/')} |")
    if report.caps:
        out += ["", "## Measured caps", "", "| Category | Item | Cap | Max | Why |", "| --- | --- | --- | --- | --- |"]
        out += [f"| {c['category']} | {c['item']} | {c['cap']} | {c['max']} | {c['why']} |" for c in report.caps]
    return "\n".join(out)


def main() -> None:
    args = sys.argv[1:]
    options = {"--url": None, "--keyword": None, "--site": None}
    positional = []
    i = 0
    while i < len(args):
        if args[i] in options and i + 1 < len(args):
            options[args[i]] = args[i + 1]
            i += 2
            continue
        if not args[i].startswith("--"):
            positional.append(args[i])
        i += 1
    if len(positional) != 1:
        print(
            "Usage: uv run seo_check.py <slug or path> [--keyword K] [--url URL | --site DIR] [--offline] [--json]",
            file=sys.stderr,
        )
        sys.exit(1)
    profile = load_profile_or_exit()
    try:
        post = find_post(profile, positional[0])
        site = Path(options["--site"]).resolve() if options["--site"] else None
        report = run(profile, post, options["--url"], options["--keyword"], "--offline" in args, site)
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(asdict(report), indent=2, ensure_ascii=False) if "--json" in args else render(report))


if __name__ == "__main__":
    main()
