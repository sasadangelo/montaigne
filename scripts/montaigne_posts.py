"""
montaigne_posts.py — read a blog's posts: front matter, Markdown body, prose, links and URLs.

Shared by the scripts that check, score and link posts (review, writer, and the blog-wide audit
to come). It knows the Markdown and the Liquid of the blog's platform (Jekyll) only as far as
the scripts need: what is prose, what is a link, where a post is served.

  import sys
  from pathlib import Path
  sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
  from montaigne_posts import find_post, published_posts, post_links, paragraphs

Line numbers are always the line numbers of the post's file, front matter included, so a report
can say "line ~84" and the author finds it in the editor.
"""

import json
import math
import re
import ssl
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qsl, quote, unquote, urlencode, urlparse, urlunparse
import yaml
from montaigne_profile import Profile

DATE_PREFIX = re.compile(r"^(\d{4})-(\d{2})-(\d{2})-(.+)$")

# Words ignored when comparing topics: English always, plus the blog's language.
# fmt: off
STOPWORDS_EN = {
    "a", "an", "the", "and", "or", "in", "on", "to", "of", "for", "with", "how", "what", "why", "when", "is", "are",
    "was", "your", "my", "its", "it", "be", "do", "does", "by", "from", "at", "up", "as", "into", "getting",
    "started", "introduction", "guide", "tutorial", "beginners", "step", "using", "part", "vs", "build", "create",
    "make", "use", "this", "that", "these", "those", "you", "we", "our", "they", "their", "can", "will", "not",
    "but", "all", "one", "two", "more", "most", "also", "than", "then", "there", "here", "which", "who", "has",
    "have", "had", "about", "out", "just", "like", "only", "each", "every", "other", "some", "any", "new", "first",
    "same", "very", "where", "while", "after", "before", "over", "under", "between", "without", "would", "should",
    "could", "been", "being", "were",
}
STOPWORDS_BY_LANGUAGE = {
    "it": {
        "di", "del", "dello", "della", "dei", "degli", "delle", "da", "dal", "dallo", "dalla", "dai", "dagli",
        "dalle", "nel", "nello", "nella", "nei", "negli", "nelle", "con", "sul", "sullo", "sulla", "sull", "sui",
        "sugli", "sulle", "per", "tra", "fra", "gli", "una", "uno", "che", "non", "come", "perché", "cosa",
        "quando", "dove", "mio", "mia", "miei", "mie", "suo", "sua", "suoi", "sue", "sono", "anche", "più", "meno",
        "questo", "questa", "quello", "quella", "post", "articolo", "nelle", "alla", "allo", "alle", "agli", "all",
        "dell", "nell", "era", "essere", "stato", "stata", "hanno", "molto", "tutto", "tutti", "ogni",
    },
}
# fmt: on

# Named permalinks of Jekyll.
NAMED_PERMALINKS = {
    "date": "/:categories/:year/:month/:day/:title:output_ext",
    "pretty": "/:categories/:year/:month/:day/:title/",
    "ordinal": "/:categories/:year/:y_day/:title:output_ext",
    "weekdate": "/:categories/:year/W:week/:short_day/:title:output_ext",
    "none": "/:categories/:title:output_ext",
}

USER_AGENT = "Mozilla/5.0 (compatible; Montaigne/0.2; +https://github.com/sasadangelo/montaigne)"


def stopwords(language: str) -> set[str]:
    """
    Return the stopwords for a blog's language.

    Args:
        language: ISO 639-1 code of the blog's language (blog.language)

    Returns:
        English stopwords plus those of the language, when Montaigne knows them
    """
    return STOPWORDS_EN | STOPWORDS_BY_LANGUAGE.get(language, set())


def tokenize(text: str, words_to_skip: set[str]) -> list[str]:
    """
    Split text into lowercase words of three letters or more, without stopwords.

    Args:
        text: Any text
        words_to_skip: Stopwords to drop

    Returns:
        The words, in order, repeated as often as they appear
    """
    return [w for w in re.findall(r"[^\W_]+", text.lower()) if len(w) > 2 and w not in words_to_skip]


# --------------------------------------------------------------------------------------------- posts


def split_front_matter(text: str) -> tuple[dict, str, int]:
    """
    Split a post into its front matter and its body.

    Args:
        text: The whole file

    Returns:
        The front matter (empty when missing or invalid), the body, and the file line of the body's first line
    """
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return {}, text, 1
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            try:
                data = yaml.safe_load("".join(lines[1:i])) or {}
            except yaml.YAMLError:
                data = {}
            return (data if isinstance(data, dict) else {}), "".join(lines[i + 1 :]), i + 2
    return {}, text, 1


@dataclass
class Post:
    """A post or a draft, read from its file."""

    path: Path
    front_matter: dict
    body: str
    body_line: int
    published: bool

    @property
    def file_stem(self) -> str:
        """The file name without .md, as {% post_url %} names it."""
        return self.path.stem

    @property
    def slug(self) -> str:
        if self.front_matter.get("slug"):
            return str(self.front_matter["slug"])
        match = DATE_PREFIX.match(self.path.stem)
        return match.group(4) if match else self.path.stem

    @property
    def unpublished(self) -> bool:
        """True when the front matter says published: false: the platform does not build the post."""
        return self.front_matter.get("published") is False

    @property
    def title(self) -> str:
        return str(self.front_matter.get("title") or self.slug)

    @property
    def date(self) -> date | None:
        value = self.front_matter.get("date")
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        if isinstance(value, str):
            try:
                return date.fromisoformat(value[:10])
            except ValueError:
                pass
        match = DATE_PREFIX.match(self.path.stem)
        if match:
            return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        return None

    @property
    def categories(self) -> list[str]:
        return _as_list(self.front_matter.get("categories") or self.front_matter.get("category"))

    @property
    def tags(self) -> list[str]:
        return _as_list(self.front_matter.get("tags"))

    def file_line(self, body_line_index: int) -> int:
        """The file line of a 0-based line index of the body."""
        return self.body_line + body_line_index


def _as_list(value: object) -> list[str]:
    if not value:
        return []
    if isinstance(value, str):
        return [value]
    return [str(v) for v in value]


def load_post(path: Path, published: bool) -> Post:
    """
    Read a post or a draft.

    Args:
        path: The Markdown file
        published: True for a file of the posts folder

    Returns:
        The post
    """
    front_matter, body, body_line = split_front_matter(path.read_text(encoding="utf-8"))
    return Post(path, front_matter, body, body_line, published)


def published_posts(profile: Profile, include_unpublished: bool = False) -> list[Post]:
    """
    Every published post of the blog, oldest first.

    Args:
        profile: The blog's profile
        include_unpublished: Also return the posts with published: false, which are not on the site

    Returns:
        The posts of platform.posts_dir
    """
    posts_dir = profile.path_of("platform.posts_dir", "_posts")
    if not posts_dir.is_dir():
        return []
    posts = [load_post(p, True) for p in sorted(posts_dir.rglob("*.md")) + sorted(posts_dir.rglob("*.markdown"))]
    posts = [p for p in posts if include_unpublished or not p.unpublished]
    return sorted(posts, key=lambda p: (p.date or date.min, p.file_stem))


def find_post(profile: Profile, ref: str) -> Post:
    """
    Find a draft or a published post by slug or by path.

    Args:
        profile: The blog's profile
        ref: A slug, or the path of the Markdown file

    Returns:
        The post; a draft wins over a published post with the same slug

    Raises:
        FileNotFoundError: No draft or post matches
    """
    path = Path(ref).resolve()
    if path.suffix in (".md", ".markdown") and path.is_file():
        posts_dir = profile.path_of("platform.posts_dir", "_posts").resolve()
        return load_post(path, posts_dir in path.resolve().parents)
    drafts_dir = profile.path_of("platform.drafts_dir", "_drafts")
    for candidate in (drafts_dir / f"{ref}.md", drafts_dir / f"{ref}.markdown"):
        if candidate.is_file():
            return load_post(candidate, False)
    for post in published_posts(profile, include_unpublished=True):
        if post.slug == ref or post.file_stem == ref:
            return post
    raise FileNotFoundError(f"No draft or post found for '{ref}' in {drafts_dir} or the posts folder.")


# ------------------------------------------------------------------------------------------- URLs


def post_path(profile: Profile, post: Post) -> str:
    """
    The URL path of a post on the site, from platform.permalink (see PLATFORM.md, "Post URL").

    Args:
        profile: The blog's profile
        post: The post

    Returns:
        The path, URL-encoded, starting with "/" (without the site's baseurl)
    """
    pattern = str(post.front_matter.get("permalink") or profile.get("platform.permalink") or "date")
    pattern = NAMED_PERMALINKS.get(pattern, pattern)
    day = post.date or date.today()
    values = {
        ":categories": "/".join(c.lower() for c in post.categories),
        ":year": f"{day.year:04d}",
        ":short_year": f"{day.year % 100:02d}",
        ":month": f"{day.month:02d}",
        ":i_month": str(day.month),
        ":day": f"{day.day:02d}",
        ":i_day": str(day.day),
        ":y_day": f"{day.timetuple().tm_yday:03d}",
        ":title": post.slug,
        ":slug": post.slug,
        ":output_ext": ".html",
    }
    path = pattern
    for key in sorted(values, key=len, reverse=True):
        path = path.replace(key, values[key])
    path = re.sub(r"/{2,}", "/", "/" + path)
    return quote(path, safe="/%:.-_~")


def post_url(profile: Profile, post: Post) -> str:
    """The public URL of a post: blog.url followed by its path."""
    return str(profile.get("blog.url", "")).rstrip("/") + post_path(profile, post)


# The utm_medium of each channel's links, so GA4 puts their readers in the right channel group.
UTM_MEDIUM = {
    "twitter": "social",
    "linkedin": "social",
    "facebook": "social",
    "instagram": "social",
    "mastodon": "social",
    "bluesky": "social",
    "substack": "email",
    "newsletter": "email",
    "medium": "referral",
    "youtube": "video",
    "shorts": "video",
    "tiktok": "social",
}


def tagged_url(url: str, channel: str, campaign: str) -> str:
    """
    A link to the blog tagged for the channel that shares it, so its readers are counted there and not as direct.

    Args:
        url: The post's URL (a query and an anchor are kept)
        channel: The channel's name in the profile: utm_source
        campaign: The post's slug: utm_campaign

    Returns:
        The URL with utm_source, utm_medium (social, email or referral) and utm_campaign
    """
    parts = urlparse(url)
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not k.startswith("utm_")]
    query += [("utm_source", channel), ("utm_medium", UTM_MEDIUM.get(channel, "referral")), ("utm_campaign", campaign)]
    return urlunparse(parts._replace(query=urlencode(query)))


def site_base_path(profile: Profile) -> str:
    """The path part of blog.url (the site's baseurl), without a trailing slash."""
    return urlparse(str(profile.get("blog.url", ""))).path.rstrip("/")


def built_page(profile: Profile, path: str) -> Path | None:
    """
    The file of the built site (_site) that serves a URL path.

    Args:
        profile: The blog's profile
        path: A URL path without the baseurl, e.g. "/my-post/"

    Returns:
        The HTML file, or None when the site is not built or the page is missing
    """
    site = profile.root / "_site"
    relative = unquote(path).split("#")[0].split("?")[0].lstrip("/")
    candidates = [site / relative] if relative else []
    candidates += [site / relative / "index.html", site / f"{relative.rstrip('/')}.html"]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


# ------------------------------------------------------------------------------------- Markdown


FENCE = re.compile(r"^\s*(```|~~~)")
HIGHLIGHT_START = re.compile(r"^\s*\{%-?\s*highlight\s+(\S+)?.*?-?%\}\s*$")
HIGHLIGHT_END = re.compile(r"^\s*\{%-?\s*endhighlight\s*-?%\}\s*$")


@dataclass
class CodeBlock:
    """A code block: fenced, or between Liquid highlight tags."""

    line: int  # file line of the opening fence or tag
    language: str  # "" when the block has no language tag
    lines: int
    first: int = 0  # 0-based body index of the opening line
    last: int = 0  # 0-based body index of the closing line


def _code_blocks(body: str) -> list[CodeBlock]:
    """The code blocks of a body, with body line indexes (line is filled in by code_blocks)."""
    found = []
    closing = None
    start = 0
    language = ""
    lines = body.split("\n")
    for i, line in enumerate(lines):
        if closing is not None:
            if closing.match(line):
                found.append(CodeBlock(0, language, i - start - 1, start, i))
                closing = None
            continue
        fence = FENCE.match(line)
        highlight = HIGHLIGHT_START.match(line)
        if fence:
            marker = fence.group(1)
            closing = re.compile(r"^\s*" + re.escape(marker) + r"\s*$")
            info = line.strip()[3:].strip().strip("{}")
            language = info.split()[0].lstrip(".") if info else ""
            start = i
        elif highlight:
            closing = HIGHLIGHT_END
            language = highlight.group(1) or ""
            start = i
    if closing is not None:  # an unclosed block runs to the end
        found.append(CodeBlock(0, language, len(lines) - start - 1, start, len(lines) - 1))
    return found


def code_blocks(post: Post) -> list[CodeBlock]:
    """Every code block of a post (fenced or Liquid highlight), with its language tag ("" when missing)."""
    blocks_found = _code_blocks(post.body)
    for block in blocks_found:
        block.line = post.file_line(block.first)
    return blocks_found


def mask_code(body: str, inline: bool = True) -> str:
    """
    Blank out code blocks (and inline code) so that links and prose inside them are ignored.

    Line numbers do not change: each line of a code block becomes an empty line.

    Args:
        body: Markdown
        inline: Also blank inline code spans

    Returns:
        The Markdown without code
    """
    lines = body.split("\n")
    for block in _code_blocks(body):
        for i in range(block.first, block.last + 1):
            lines[i] = ""
    if inline:
        lines = [re.sub(r"(`+)(.+?)\1", lambda m: " " * len(m.group(0)), line) for line in lines]
    return "\n".join(lines)


# A link target: Liquid expressions may contain spaces, anything else may not.
_TARGET = r"((?:\{\{.*?\}\}|\{%.*?%\}|[^)\s])+)"
INLINE_LINK = re.compile(r"(!?)\[((?:[^\[\]]|\[[^\]]*\])*)\]\(\s*<?" + _TARGET + r">?(?:\s+[\"'(][^)]*)?\s*\)")
REFERENCE_LINK = re.compile(r"(!?)\[((?:[^\[\]]|\[[^\]]*\])*)\]\[([^\]]*)\]")
REFERENCE_DEF = re.compile(r"^\s{0,3}\[([^\]]+)\]:\s*<?(\S+?)>?(?:\s+.*)?$")
HTML_LINK = re.compile(r"<a\s[^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", re.I | re.S)
HTML_IMG = re.compile(r"<img\s[^>]*>", re.I)
AUTOLINK = re.compile(r"<(https?://[^>\s]+)>")
BARE_URL = re.compile(r"(?<![(<\"'=\[])\bhttps?://[^\s)<>\]]+")


@dataclass
class Link:
    """A link or an image of a post."""

    line: int  # file line
    text: str  # anchor text, or alt text for an image
    url: str  # as written, Liquid included
    image: bool = False
    attributes: str = ""  # an image's HTML attributes or the kramdown attribute list after it


def post_links(post: Post) -> list[Link]:
    """
    Every link and image of a post's body, outside code.

    Args:
        post: The post

    Returns:
        The links in order; images have image=True
    """
    body = mask_code(post.body)
    lines = body.split("\n")
    definitions = {}
    for line in lines:
        match = REFERENCE_DEF.match(line)
        if match:
            definitions[match.group(1).lower()] = match.group(2)
    links = []
    for i, line in enumerate(lines):
        if REFERENCE_DEF.match(line):
            continue
        number = post.file_line(i)
        for match in INLINE_LINK.finditer(line):
            after = line[match.end() :]
            attributes = re.match(r"\{:[^}]*\}", after)
            links.append(
                Link(
                    number,
                    match.group(2),
                    match.group(3),
                    match.group(1) == "!",
                    attributes.group(0) if attributes else "",
                )
            )
        for match in REFERENCE_LINK.finditer(line):
            key = (match.group(3) or match.group(2)).lower()
            if key in definitions:
                links.append(Link(number, match.group(2), definitions[key], match.group(1) == "!"))
        for match in HTML_LINK.finditer(line):
            links.append(Link(number, re.sub(r"<[^>]+>", "", match.group(2)), match.group(1)))
        for match in HTML_IMG.finditer(line):
            tag = match.group(0)
            src = re.search(r"src=[\"']([^\"']+)", tag)
            alt = re.search(r"alt=[\"']([^\"']*)", tag)
            if src:
                links.append(Link(number, alt.group(1) if alt else "", src.group(1), True, tag))
        for match in AUTOLINK.finditer(line):
            links.append(Link(number, match.group(1), match.group(1)))
    return links


def bare_urls(post: Post) -> list[tuple[int, str]]:
    """URLs written as plain text in the prose, outside links and code: (file line, URL)."""
    found = []
    for i, line in enumerate(mask_code(post.body).split("\n")):
        if REFERENCE_DEF.match(line) or line.lstrip().startswith("<"):
            continue
        stripped = INLINE_LINK.sub("", AUTOLINK.sub("", HTML_LINK.sub("", line)))
        for match in BARE_URL.finditer(stripped):
            url = match.group(0).split("&lt;")[0].rstrip(".,;:!?")
            if len(url) > len("https://") + 3:
                found.append((post.file_line(i), url))
    return found


@dataclass
class Target:
    """Where a link points."""

    kind: str  # internal, external, anchor, mail, other
    path: str = ""  # internal: the URL path without baseurl, e.g. "/my-post/"; external: the URL
    post: Post | None = None  # internal links to a published post


def strip_liquid(url: str) -> str:
    """
    A link as the built site writes it, for the Liquid forms that only add the site's address.

    {{ site.baseurl }}/x and {{ site.url }}{{ site.baseurl }}/x become /x; {{ "/x" | relative_url }} becomes /x.
    {% post_url %} is left alone: link_target resolves it.

    Args:
        url: The link as written

    Returns:
        The link without that Liquid
    """
    raw = url.strip()
    match = re.match(r"\{\{-?\s*[\"'](.*?)[\"']\s*\|\s*(relative_url|absolute_url)\s*-?\}\}(.*)$", raw)
    if match:
        raw = match.group(1) + match.group(3)
    raw = re.sub(r"\{\{-?\s*site\.url\s*-?\}\}", "", raw)
    return re.sub(r"\{\{-?\s*site\.baseurl\s*-?\}\}", "", raw)


def link_target(url: str, profile: Profile, posts: list[Post] | None = None) -> Target:
    """
    Classify a link and, for an internal one, resolve its path on the site.

    Understands the Jekyll forms {{ site.baseurl }}/path, {% post_url stem %},
    {{ "/path" | relative_url }}, /path, and absolute URLs on the blog's own domain.

    Args:
        url: The link as written
        profile: The blog's profile
        posts: The published posts, to resolve {% post_url %} and to find the post a path serves

    Returns:
        The link's target
    """
    posts = posts or []
    raw = url.strip()
    match = re.match(r"\{%-?\s*post_url\s+(\S+?)\s*-?%\}(.*)$", raw)
    if match:
        stem = match.group(1).split("/")[-1]
        for post in posts:
            if post.file_stem == stem:
                return Target("internal", post_path(profile, post) + match.group(2), post)
        return Target("internal", f"post_url:{stem}")
    raw = strip_liquid(raw)
    if raw.startswith("#"):
        return Target("anchor", raw)
    if raw.startswith("mailto:") or raw.startswith("tel:"):
        return Target("mail", raw)
    parsed = urlparse(raw)
    blog = urlparse(str(profile.get("blog.url", "")))
    if parsed.scheme in ("http", "https"):
        same_host = parsed.netloc.lower().removeprefix("www.") == blog.netloc.lower().removeprefix("www.")
        if not same_host:
            return Target("external", raw)
        path = parsed.path
        base = site_base_path(profile)
        if base and path.startswith(base):
            path = path[len(base) :] or "/"
    elif parsed.scheme:
        return Target("other", raw)
    else:
        path = raw.split("#")[0].split("?")[0] if not raw.startswith("#") else raw
        if not path.startswith("/"):
            path = "/" + path
    path = path or "/"
    for post in posts:
        if _same_path(post_path(profile, post), path):
            return Target("internal", path, post)
    return Target("internal", path)


def _same_path(a: str, b: str) -> bool:
    def norm(p: str) -> str:
        p = unquote(p.split("#")[0]).rstrip("/")
        return p.removesuffix("/index.html").removesuffix(".html")

    return norm(a) == norm(b)


# ------------------------------------------------------------------------------------------ prose


@dataclass
class Block:
    """A block of a post's body: a paragraph, a list item, a heading, a quote, a table row, a caption."""

    line: int  # file line of its first line
    kind: str  # paragraph, item, heading, quote, table, caption
    markdown: str
    text: str  # plain text, without markup
    level: int = 0  # heading level


def plain_text(markdown: str) -> str:
    """
    Turn a piece of Markdown into plain text: link text stays, images, Liquid and HTML go.

    Args:
        markdown: Markdown of a paragraph or a line

    Returns:
        The text a reader reads
    """
    text = re.sub(r"\{%.*?%\}", "", markdown)
    text = re.sub(r"\{\{.*?\}\}", "", text)
    text = re.sub(r"\{:[^}]*\}", "", text)
    text = INLINE_LINK.sub(lambda m: "" if m.group(1) else m.group(2), text)
    text = REFERENCE_LINK.sub(lambda m: "" if m.group(1) else m.group(2), text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"(`+)(.+?)\1", lambda m: m.group(2), text)
    text = re.sub(r"(\*\*|__|\*|_|~~)(?=\S)(.+?)(?<=\S)\1", r"\2", text)
    return re.sub(r"\s+", " ", text).strip()


def blocks(post: Post) -> list[Block]:
    """
    The blocks of a post's body, outside code blocks, in order.

    Args:
        post: The post

    Returns:
        Paragraphs, list items, headings, quotes, table rows and image captions
    """
    lines = mask_code(post.body, inline=False).split("\n")
    result: list[Block] = []
    current: list[str] = []
    start = 0
    kind = "paragraph"
    previous_image = False

    def flush() -> None:
        nonlocal current
        if current:
            markdown = " ".join(s.strip() for s in current)
            text = plain_text(markdown)
            if text:
                result.append(Block(post.file_line(start), kind, markdown, text))
        current = []

    for i, line in enumerate(lines):
        stripped = line.strip()
        heading = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", stripped)
        only_image = re.fullmatch(r"(!\[[^\]]*\]\([^)]*\)(\{:[^}]*\})?\s*)+", stripped) or stripped.startswith("<img")
        if not stripped or stripped in ("---", "***", "___") or REFERENCE_DEF.match(line):
            flush()
            previous_image = False
            continue
        if heading:
            flush()
            result.append(
                Block(post.file_line(i), "heading", stripped, plain_text(heading.group(2)), len(heading.group(1)))
            )
            previous_image = False
            continue
        if only_image or re.fullmatch(r"\{%.*%\}|\{:.*\}|<[^>]+>", stripped):
            flush()
            previous_image = bool(only_image)
            continue
        item = re.match(r"^\s*([-*+]|\d+[.)])\s+(.*)$", line)
        if stripped.startswith("|"):
            flush()
            if not re.fullmatch(r"\|?[\s:|-]+\|?", stripped):
                start, kind, current = i, "table", [stripped.strip("|").replace("|", " · ")]
                flush()
        elif item:
            flush()
            start, kind, current = i, "item", [item.group(2)]
        elif stripped.startswith(">"):
            if kind != "quote" or not current:
                flush()
                start, kind = i, "quote"
            current.append(stripped.lstrip("> "))
        elif previous_image and re.fullmatch(r"[*_].+[*_]", stripped):
            flush()
            start, kind, current = i, "caption", [stripped]
            flush()
        else:
            if not current or kind in ("quote", "table", "caption"):
                flush()
                start, kind = i, ("item" if current and kind == "item" else "paragraph")
            current.append(stripped)
        previous_image = False
    flush()
    return result


ABBREVIATIONS = re.compile(r"\b(e\.g|i\.e|vs|etc|cf|Mr|Mrs|Dr|Prof|Inc|Ltd|No|Fig|ecc|es|pag)\.", re.I)


def sentences(text: str) -> list[str]:
    """
    Split plain text into sentences.

    Args:
        text: Plain text of a block

    Returns:
        The sentences, without empty ones
    """
    protected = ABBREVIATIONS.sub(lambda m: m.group(0).replace(".", "\u2024"), text)
    protected = re.sub(r"(\d)\.(\d)", "\\1\u2024\\2", protected)
    parts = re.split(r"(?<=[.!?…])[\"”’)\]]*\s+(?=[\"“‘(\[]?[A-ZÀ-Ý0-9])", protected)
    return [p.replace("\u2024", ".").strip() for p in parts if p.strip()]


def words(text: str) -> list[str]:
    """The words of a text: letters and digits, apostrophes and hyphens inside a word."""
    return re.findall(r"[^\W_]+(?:['’-][^\W_]+)*", text)


# ------------------------------------------------------------------------------------------ dates


def last_updated(profile: Profile, post: Post) -> date | None:
    """
    When the post was last changed: the front matter field named by platform.modified_key
    (default last_modified_at; a dotted path such as sitemap.lastmod works), else its date.

    Args:
        profile: The blog's profile
        post: The post

    Returns:
        The date, or None when the post has none
    """
    node: object = post.front_matter
    for key in str(profile.get("platform.modified_key") or "last_modified_at").split("."):
        node = node.get(key) if isinstance(node, dict) else None
    if isinstance(node, datetime):
        return node.date()
    if isinstance(node, date):
        return node
    if isinstance(node, str):
        try:
            return date.fromisoformat(node[:10])
        except ValueError:
            pass
    return post.date


VERSION_IN_TEXT = re.compile(
    r"\b(?:[A-Z][\w.+#-]*(?: [A-Z][\w.+#-]*)?\s+v?\d+(?:\.\d+){1,2}|v\d+(?:\.\d+){1,2}|"
    r"(?:version|versione)\s+v?\d+(?:\.\d+)*)\b(?![.\d])"  # not an IP address
)
VERSION_IN_CODE = re.compile(
    r"(?:\b(?!localhost\b|https?\b)[a-z][\w./-]*:(?!\d{3,}\b)\d+(?:\.\d+)*(?:-[\w.]+)?\b|[\w-]+==\d+(?:\.\d+)*"
    r"|\b(?:node|python|java|go|ruby|php)\s*\d+(?:\.\d+)*)",
    re.I,
)
RELATIVE_TIME = {
    "en": re.compile(
        r"\b(currently|nowadays|these days|at the moment|as of (?:today|now|\d{4})|this year|last year|next year|"
        r"recently|the latest|the newest|the most recent|upcoming|coming soon|new release|just released|"
        r"is still in (?:beta|preview))\b",
        re.I,
    ),
    "it": re.compile(
        r"\b(attualmente|oggi|al momento|di recente|recentemente|quest'anno|l'anno scorso|il prossimo anno|"
        r"l'ultima versione|la più recente|prossimamente|appena uscit[oa]|ancora in beta)\b",
        re.I,
    ),
}


@dataclass
class Dated:
    """A passage of a post that may have aged."""

    line: int
    kind: str  # version, year, relative time
    text: str  # what was found
    context: str  # the line, shortened


def dated_mentions(post: Post, language: str, today: date | None = None) -> list[Dated]:
    """
    The passages of a post that may be out of date: product versions (in the text and in code), years at least two
    years old and no older than the year before the post (history does not age), and words such as "currently".

    Args:
        post: The post
        language: The blog's language, for the time words
        today: The reference date (default today)

    Returns:
        The passages, in order
    """
    today = today or date.today()
    written = post.date or today
    found: list[Dated] = []
    code_lines = set()
    for block in _code_blocks(post.body):
        code_lines.update(range(block.first + 1, block.last))
    relative = RELATIVE_TIME.get(language, RELATIVE_TIME["en"])
    for i, line in enumerate(post.body.split("\n")):
        number = post.file_line(i)
        context = line.strip()[:160]
        if i in code_lines:
            for match in VERSION_IN_CODE.finditer(line):
                found.append(Dated(number, "version", match.group(0), context))
            continue
        text = plain_text(line)
        for match in VERSION_IN_TEXT.finditer(text):
            found.append(Dated(number, "version", match.group(0), context))
        for match in re.finditer(r"\b(?:19|20)\d{2}\b", text):
            # "in 2023" in a post of 2023 ages; "created in 1991" is history and does not.
            if written.year - 1 <= int(match.group(0)) <= today.year - 2:
                found.append(Dated(number, "year", match.group(0), context))
        for match in relative.finditer(text):
            found.append(Dated(number, "relative time", match.group(0), context))
    return found


# ----------------------------------------------------------------------------------------- topics


class TopicIndex:
    """
    TF-IDF vectors of posts, from their title, tags, categories, excerpt, headings and text.

    Used to find the posts closest to a post (internal links) and the pairs of posts on the same topic (overlaps).
    """

    def __init__(self, posts: list[Post], skip: set[str]) -> None:
        self.skip = skip
        self.terms = {id(p): self.document(p) for p in posts}
        frequency = Counter(t for terms in self.terms.values() for t in set(terms))
        self.count = len(posts)
        self.idf = {t: math.log((1 + self.count) / (1 + n)) + 1 for t, n in frequency.items()}
        self.vectors = {key: self.vector(terms) for key, terms in self.terms.items()}

    def document(self, post: Post) -> Counter:
        """The weighted terms of a post: what it is about counts more than what it mentions."""
        heads = [b.text for b in blocks(post) if b.kind == "heading"]
        body = " ".join(b.text for b in blocks(post) if b.kind != "heading")
        weighted = [
            (post.title, 4),
            (" ".join(post.tags), 3),
            (" ".join(post.categories), 1),
            (str(post.front_matter.get("excerpt") or ""), 2),
            (" ".join(heads), 2),
            (body, 1),
        ]
        terms: Counter = Counter()
        for text, weight in weighted:
            for term in self.terms_of(text):
                terms[term] += weight
        return terms

    def terms_of(self, text: str) -> list[str]:
        """Words and two-word phrases of a text, without stopwords."""
        tokens = tokenize(text, self.skip)
        return tokens + [f"{a} {b}" for a, b in zip(tokens, tokens[1:])]

    def vector(self, terms: Counter) -> dict[str, float]:
        vector = {t: (1 + math.log(n)) * self.idf.get(t, 1.0) for t, n in terms.items()}
        norm = math.sqrt(sum(v * v for v in vector.values())) or 1.0
        return {t: v / norm for t, v in vector.items()}

    def similarity(self, a: Post, b: Post) -> float:
        va, vb = self.vectors[id(a)], self.vectors[id(b)]
        if len(va) > len(vb):
            va, vb = vb, va
        return sum(v * vb.get(t, 0.0) for t, v in va.items())

    def key_terms(self, post: Post, n: int = 12) -> list[str]:
        """The terms that say most about a post: high weight, rare in the blog."""
        vector = self.vectors[id(post)]
        return [t for t, _ in sorted(vector.items(), key=lambda kv: kv[1], reverse=True)[:n]]

    def distinctive(self, post: Post, n: int = 25) -> dict[str, float]:
        """
        The post's key terms that few posts share (in less than a quarter of them), with their weight.

        A link is placed where these terms are, never on a word every post uses.
        """
        common = math.log((1 + self.count) / (1 + 0.25 * self.count)) + 1
        return {
            t: self.idf[t] * (1.5 if " " in t else 1.0) for t in self.key_terms(post, n) if self.idf.get(t, 0) > common
        }


# ---------------------------------------------------------------------------------- monthly KPIs


def kpi_months(profile: Profile) -> list[Path]:
    """The monthly KPI files the kpi skill stored (kpi.dir, YYYY-MM.json), oldest first."""
    folder = profile.path_of("kpi.dir", ".montaigne/kpi")
    return sorted(folder.glob("[0-9][0-9][0-9][0-9]-[0-9][0-9].json")) if folder.is_dir() else []


def load_kpi(profile: Profile, month: str | None = None) -> dict | None:
    """
    One month of KPIs, as the kpi skill stored it.

    Args:
        profile: The blog's profile
        month: YYYY-MM; None for the latest month stored

    Returns:
        The month's data, or None when it is not stored
    """
    files = kpi_months(profile)
    if month:
        files = [f for f in files if f.stem == month]
    if not files:
        return None
    return json.loads(files[-1].read_text(encoding="utf-8"))


def page_key(url: str) -> str:
    """
    A page as Google Analytics and Search Console both name it: its URL path, decoded, without a trailing slash.

    Search Console gives full URLs, Analytics gives paths: both become the same key.
    """
    path = urlparse(url).path if "://" in url else url.split("?")[0].split("#")[0]
    return unquote(path).rstrip("/") or "/"


def post_key(profile: Profile, post: Post) -> str:
    """The page_key of a published post."""
    return page_key(post_url(profile, post))


# -------------------------------------------------------------------------------------- the web


class _TextParser(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "template", "head"}
    BLOCK = {
        "p",
        "div",
        "br",
        "li",
        "tr",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "section",
        "article",
        "blockquote",
        "pre",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skipping = 0
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "title":
            self._in_title = True
        if tag in self.SKIP:
            self.skipping += 1
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        if tag in self.SKIP and self.skipping:
            self.skipping -= 1
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        if not self.skipping:
            self.parts.append(data)


def html_to_text(html: str) -> tuple[str, str]:
    """
    The readable text of an HTML page.

    Args:
        html: The page

    Returns:
        The page's title and its text, one block per line
    """
    parser = _TextParser()
    try:
        parser.feed(html)
    except AssertionError:
        pass
    text = "".join(parser.parts)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return parser.title.strip(), text.strip()


@dataclass
class Fetched:
    """The result of fetching a URL."""

    url: str
    status: int | None = None  # HTTP status; None when the request failed
    final_url: str = ""  # after redirects
    content_type: str = ""
    body: str = ""  # decoded text for text/* and HTML; empty otherwise
    data: bytes = b""  # the raw body of a PDF
    error: str = ""

    @property
    def verdict(self) -> str:
        """
        ok, redirected, broken, blocked, unverified or error.

        blocked: 401, 403, 429 and 999 usually mean the site refuses automated clients, not that the page is gone.
        unverified: a timeout or a certificate this client cannot verify (browsers often can): check those by hand.
        error: the request failed otherwise (the domain does not exist, the connection is refused).
        """
        if self.status is None:
            if re.search(r"timed out|CERTIFICATE|SSL|handshake", self.error, re.I):
                return "unverified"
            return "error"
        if self.status in (401, 403, 429, 999):
            return "blocked"
        if self.status >= 400:
            return "broken"
        if self.final_url and _strip_slash(self.final_url) != _strip_slash(self.url):
            return "redirected"
        return "ok"


def _strip_slash(url: str) -> str:
    """A URL without fragment, query and trailing slash: redirects that only add a query are not reported."""
    return url.split("#")[0].split("?")[0].rstrip("/")


def fetch(url: str, timeout: float = 20, max_bytes: int = 5_000_000, read_body: bool = True) -> Fetched:
    """
    Fetch a URL with a GET request, following redirects.

    Args:
        url: An http(s) URL
        timeout: Seconds before giving up
        max_bytes: Bytes of the body read at most
        read_body: False to check only the status

    Returns:
        What came back; never raises for network or HTTP errors
    """
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"}
    )
    result = Fetched(url)
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=ssl.create_default_context()) as response:
            result.status = response.status
            result.final_url = response.geturl()
            result.content_type = response.headers.get("Content-Type", "")
            kind = result.content_type.lower()
            if read_body and ("text" in kind or "xml" in kind or not kind):
                raw = response.read(max_bytes)
                charset = response.headers.get_content_charset() or "utf-8"
                result.body = raw.decode(charset, errors="replace")
            elif read_body and "pdf" in kind:
                result.data = response.read(max_bytes)
    except urllib.error.HTTPError as e:
        result.status = e.code
        result.final_url = e.geturl() or url
    except (urllib.error.URLError, TimeoutError, ssl.SSLError, ConnectionError, ValueError) as e:
        result.error = str(getattr(e, "reason", e))
    return result


def fetch_all(urls: list[str], read_body: bool = False, workers: int = 8, timeout: float = 20) -> dict[str, Fetched]:
    """
    Fetch many URLs in parallel, each once.

    Args:
        urls: http(s) URLs, duplicates allowed
        read_body: Also read the bodies
        workers: Requests at the same time
        timeout: Seconds before giving up on one URL

    Returns:
        What each URL returned, by URL
    """
    unique = list(dict.fromkeys(urls))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = pool.map(lambda u: fetch(u, timeout=timeout, read_body=read_body), unique)
    return dict(zip(unique, results))
