#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6", "pyphen>=0.14"]
# ///
"""
score.py — the measured part of a post's quality score.

Runs the "Quick automated checks" of the review's scoring rubric
(skills/review/references/quality-scoring.md) on a draft or a published post's Markdown:
readability, sentence and paragraph length, passive voice, heading levels, title, excerpt, slug,
internal and external links, images and alt text, code blocks, front matter, robots.txt.

It prints the measurements, every problem with its line number, and the "measured cap" of each
rubric item: the most points that item can get given the numbers. The review scores within the
caps instead of estimating; items with no cap are judged by reading the post.

Usage:
  uv run score.py <slug or path>             # Markdown report
  uv run score.py <slug or path> --json      # the same data as JSON
"""

import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from montaigne_posts import (  # noqa: E402
    Post,
    bare_urls,
    blocks,
    built_page,
    code_blocks,
    find_post,
    link_target,
    post_links,
    published_posts,
    sentences,
    strip_liquid,
    words,
)
from montaigne_profile import Profile, load_profile_or_exit  # noqa: E402

# Reading-ease formulas: (pyphen dictionary, name, base, per words-per-sentence, per syllables-per-word).
READABILITY = {
    "en": ("en_US", "Flesch reading ease", 206.835, 1.015, 84.6),
    "it": ("it_IT", "Flesch–Vacca", 217.0, 1.3, 60.0),
    "es": ("es", "Fernández Huerta", 206.84, 1.02, 60.0),
    "fr": ("fr", "Kandel–Moles", 207.0, 1.015, 73.6),
    "de": ("de_DE", "Amstad", 180.0, 1.0, 58.5),
    "nl": ("nl_NL", "Douma", 206.835, 0.93, 77.0),
    "pt": ("pt_PT", "Flesch (Martins)", 248.835, 1.015, 84.6),
}

PASSIVE = {
    "en": re.compile(
        r"\b(?:am|is|are|was|were|be|been|being|gets?|got|gotten)\s+(?:\w+ly\s+)?"
        r"(?:\w+ed|built|made|done|known|shown|given|taken|written|seen|found|kept|left|sent|held|told|paid|"
        r"brought|bought|thought|taught|caught|meant|chosen|driven|hidden|spoken|broken|stolen|grown|drawn)\b",
        re.I,
    ),
    "it": re.compile(
        r"\b(?:viene|vengono|venne|vennero|verrà|verranno|veniva|venivano|è stat[oaie]|sono stat[ie]|"
        r"era stat[oa]|erano stat[ie]|fu|furono|sarà|saranno)\s+(?:\w+mente\s+)?\w+(?:at|it|ut)[oaie]\b",
        re.I,
    ),
}

GENERIC_ANCHORS = {
    "here",
    "click here",
    "this",
    "link",
    "this link",
    "this article",
    "this post",
    "read more",
    "more",
    "qui",
    "clicca qui",
    "questo",
    "questo articolo",
    "questo post",
    "leggi",
    "leggi qui",
}
GENERIC_ALTS = {"image", "img", "picture", "photo", "diagram", "screenshot", "figure", "immagine", "foto", "schema"}

HIGH_TIER = re.compile(
    r"(^|\.)(github\.com|arxiv\.org|w3\.org|ietf\.org|rfc-editor\.org|python\.org|mozilla\.org|kubernetes\.io|"
    r"docker\.com|aws\.amazon\.com|cloud\.google\.com|microsoft\.com|apple\.com|anthropic\.com|openai\.com|"
    r"nature\.com|science\.org|acm\.org|ieee\.org|springer\.com|sciencedirect\.com|britannica\.com|"
    r"wikipedia\.org|who\.int|oecd\.org|europa\.eu|istat\.it|treccani\.it)$|\.(gov|edu|ac\.[a-z]{2}|int)$"
)
LOW_TIER = re.compile(
    r"(^|\.)(medium\.com|dev\.to|reddit\.com|quora\.com|youtube\.com|youtu\.be|x\.com|twitter\.com|"
    r"facebook\.com|instagram\.com|linkedin\.com|pinterest\.com|substack\.com|blogspot\.com|wordpress\.com)$"
)
AI_CRAWLERS = ["Googlebot", "Bingbot", "GPTBot", "ClaudeBot", "Claude-Web", "PerplexityBot", "Google-Extended"]
STATISTIC = re.compile(
    r"\d+(?:[.,]\d+)?\s?%|[$€£]\s?\d|\b\d+(?:[.,]\d+)?\s?(?:million|billion|thousand|milioni|miliardi|mila)\b"
    r"|\b\d{1,3}(?:,\d{3})+\b|\b\d+(?:\.\d+)?x\b",
    re.I,
)
MODERN_IMAGES = (".svg", ".webp", ".avif")


@dataclass
class Finding:
    """A problem found, for the review's fix list."""

    line: int
    severity: str  # critical, important, minor
    check: str
    detail: str


@dataclass
class Cap:
    """The most points a rubric item can get, given the measurements."""

    category: str
    item: str
    max: int
    cap: int
    why: str


@dataclass
class Report:
    """Everything score.py measured on a post."""

    file: str
    title: str
    language: str
    measurements: dict[str, object] = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)
    caps: list[Cap] = field(default_factory=list)

    def add(self, line: int, severity: str, check: str, detail: str) -> None:
        self.findings.append(Finding(line, severity, check, detail))

    def cap(self, category: str, item: str, maximum: int, cap: int, why: str) -> None:
        self.caps.append(Cap(category, item, maximum, max(0, min(maximum, cap)), why))


# -------------------------------------------------------------------------------------- content


class SyllableCounter:
    """Syllables of a word, with the hyphenation dictionary of the blog's language."""

    def __init__(self, dictionary: str) -> None:
        import pyphen

        self._dic = pyphen.Pyphen(lang=dictionary, left=1, right=1)

    def __call__(self, word: str) -> int:
        word = word.lower()
        count = len(self._dic.positions(word)) + 1
        if not re.search(r"[aeiouyàèéìòóù]", word):
            return 1
        return count


def measure_content(post: Post, report: Report, language: str) -> None:
    """Readability, sentences, paragraphs, passive voice, long sections."""
    prose = [b for b in blocks(post) if b.kind in ("paragraph", "item", "quote")]
    all_sentences = [s for b in prose for s in sentences(b.text)]
    all_words = [w for b in prose for w in words(b.text)]
    word_count = sum(len(words(b.text)) for b in blocks(post) if b.kind != "heading")
    report.measurements["words"] = word_count
    report.measurements["reading_minutes"] = max(1, round(word_count / 230))
    report.measurements["sentences"] = len(all_sentences)
    if not all_sentences or not all_words:
        return
    average = len(all_words) / len(all_sentences)
    report.measurements["average_sentence_words"] = round(average, 1)

    readability = READABILITY.get(language)
    score = None
    if readability:
        dictionary, name, base, per_sentence, per_syllable = readability
        count = SyllableCounter(dictionary)
        syllables = sum(count(w) for w in all_words if re.search(r"[^\W\d_]", w))
        score = round(base - per_sentence * average - per_syllable * syllables / len(all_words), 1)
        report.measurements["readability"] = {"formula": name, "score": score, "target": "60–70, 55–75 acceptable"}
    else:
        report.measurements["readability"] = {"formula": None, "score": None, "note": f"no formula for '{language}'"}

    long_paragraphs = [(b.line, len(sentences(b.text))) for b in prose if b.kind == "paragraph"]
    long_paragraphs = [(line, n) for line, n in long_paragraphs if n > 5]
    for line, n in long_paragraphs:
        report.add(line, "minor", "paragraph length", f"{n} sentences in one paragraph (> 5): consider splitting it")
    long_sentences = [(b.line, len(words(s))) for b in prose for s in sentences(b.text) if len(words(s)) > 35]
    for line, n in long_sentences[:10]:
        report.add(line, "minor", "sentence length", f"a sentence of {n} words: consider splitting it")
    report.measurements["paragraphs_over_5_sentences"] = len(long_paragraphs)
    report.measurements["sentences_over_35_words"] = len(long_sentences)

    passive = PASSIVE.get(language)
    passive_share = None
    if passive:
        passive_count = sum(1 for s in all_sentences if passive.search(s))
        passive_share = round(100 * passive_count / len(all_sentences), 1)
        report.measurements["passive_voice_percent"] = passive_share
        if passive_share > 15:
            report.add(0, "important", "passive voice", f"{passive_share}% of sentences look passive (> 15%)")

    long_sections = []
    section_line, section_title, section_words = post.body_line, "(introduction)", 0
    for block in blocks(post) + [None]:
        if block is None or block.kind == "heading":
            if section_words > 300:
                long_sections.append((section_line, section_title, section_words))
            if block is not None:
                section_line, section_title, section_words = block.line, block.text, 0
        elif block.kind != "caption":
            section_words += len(words(block.text))
    for line, title, n in long_sections:
        report.add(line, "minor", "section length", f"'{title}' runs {n} words without a sub-heading (> 300)")
    report.measurements["sections_over_300_words"] = len(long_sections)

    if score is not None:
        if 55 <= score <= 75:
            cap, why = 7, f"{report.measurements['readability']['formula']} {score}, in range"
        elif 50 <= score <= 80:
            cap, why = 5, f"{score}, just outside 55–75"
        else:
            cap, why = 3, f"{score}, far from 55–75"
            report.add(0, "important", "readability", f"readability {score}, outside 55–75 for the blog's audience")
        report.cap("Content Quality", "Readability", 7, cap, why + "; judge the audience fit within it")
    structure = 4 - (average > 22) - bool(long_paragraphs) - bool(long_sections)
    report.cap(
        "Content Quality",
        "Sentence & paragraph structure",
        4,
        max(1, structure),
        f"average sentence {average:.1f} words, {len(long_paragraphs)} long paragraphs, "
        f"{len(long_sections)} long sections",
    )
    if average > 22:
        report.add(0, "minor", "sentence length", f"average sentence {average:.1f} words (> 22)")
    if passive_share is not None:
        report.cap(
            "Content Quality",
            "Grammar / clarity",
            3,
            2 if passive_share > 15 else 3,
            f"passive voice {passive_share}% (estimate); judge the rest by reading",
        )


# -------------------------------------------------------------------------------------------- SEO


def measure_seo(profile: Profile, post: Post, posts: list[Post], report: Report) -> None:
    """Headings, title, excerpt, slug, internal and external links."""
    headings = [b for b in blocks(post) if b.kind == "heading"]
    level = 1  # the page's H1 is the post title, written by the layout
    problems = 0
    for h in headings:
        if h.level == 1:
            report.add(h.line, "critical", "heading levels", f"H1 '{h.text}' in the body: the title is the only H1")
            problems += 1
        elif h.level > level + 1:
            report.add(
                h.line, "critical", "heading levels", f"H{h.level} '{h.text}' right after an H{level}: use H{level + 1}"
            )
            problems += 1
        level = h.level
    report.measurements["headings"] = {f"h{n}": sum(1 for h in headings if h.level == n) for n in range(1, 7)}
    report.cap(
        "SEO Optimization",
        "Heading hierarchy and purpose fit",
        5,
        2 if problems else 5,
        f"{problems} heading-level problems" + ("" if problems else "; judge whether headings describe the task"),
    )

    title = str(post.front_matter.get("title") or "")
    seo_title = str(post.front_matter.get("seo_title") or "")
    shown_title = seo_title or title
    report.measurements["title_chars"] = len(shown_title)
    if not title:
        report.add(1, "critical", "title", "no title in the front matter")
        report.cap("SEO Optimization", "Title clarity and purpose fit", 4, 0, "no title")
    elif len(shown_title) > 70:
        report.add(
            1,
            "important",
            "title",
            f"title of {len(shown_title)} characters: search results cut it after ~60 "
            "(add a shorter seo_title if the style guide has one)",
        )
        report.cap("SEO Optimization", "Title clarity and purpose fit", 4, 2, "title over 70 characters")
    elif len(shown_title) > 60:
        report.add(1, "minor", "title", f"title of {len(shown_title)} characters: may be cut after ~60")
        report.cap("SEO Optimization", "Title clarity and purpose fit", 4, 3, "title over 60 characters")
    elif len(shown_title) < 30:
        report.add(1, "minor", "title", f"title of {len(shown_title)} characters: room left for the main keyword")

    excerpt = post.front_matter.get("description") or post.front_matter.get("excerpt")
    if not excerpt:
        report.add(1, "critical", "meta description", "no excerpt: the page has no meta description")
        report.cap("SEO Optimization", "Meta description (excerpt)", 3, 0, "no excerpt")
    else:
        excerpt = str(excerpt).strip()
        report.measurements["excerpt_chars"] = len(excerpt)
        has_markdown = bool(re.search(r"[*_`\[\]#]|\{\{|\{%", excerpt))
        if has_markdown:
            report.add(1, "important", "meta description", "the excerpt contains Markdown or Liquid")
        if len(excerpt) > 160:
            report.add(
                1,
                "important",
                "meta description",
                f"excerpt of {len(excerpt)} characters: search results cut it after ~160",
            )
        elif len(excerpt) < 50:
            report.add(1, "important", "meta description", f"excerpt of {len(excerpt)} characters: too short")
        elif len(excerpt) < 70:
            report.add(1, "minor", "meta description", f"excerpt of {len(excerpt)} characters: aim for 70–160")
        cap = 1 if has_markdown or len(excerpt) > 160 or len(excerpt) < 50 else 2 if len(excerpt) < 70 else 3
        report.cap(
            "SEO Optimization",
            "Meta description (excerpt)",
            3,
            cap,
            f"{len(excerpt)} characters" + (", Markdown inside" if has_markdown else ""),
        )

    slug = post.slug
    slug_ok = bool(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug))
    report.measurements["slug"] = slug
    if not slug_ok:
        report.add(1, "important", "slug", f"slug '{slug}' is not lowercase kebab-case")
    if len(slug) > 60:
        report.add(1, "minor", "slug", f"slug of {len(slug)} characters: keep it short and readable")
    report.cap(
        "SEO Optimization",
        "URL / slug structure",
        3,
        1 if not slug_ok else 2 if len(slug) > 60 else 3,
        f"'{slug}'",
    )

    links = [link for link in post_links(post) if not link.image]
    internal, external, broken = [], [], []
    site_built = (profile.root / "_site").is_dir()
    for link in links:
        target = link_target(link.url, profile, posts)
        if target.kind == "internal":
            if target.post and target.post.slug == post.slug:
                continue
            internal.append((link, target))
            resolved = target.post is not None or (site_built and built_page(profile, target.path) is not None)
            if target.path.startswith("post_url:") or (site_built and not resolved):
                broken.append((link, target))
            if re.match(r"https?://", link.url):
                report.add(link.line, "important", "internal links", f"'{link.url}' hard-codes the domain")
        elif target.kind == "external":
            external.append((link, target))
        if link.text.strip().lower().strip(".:") in GENERIC_ANCHORS:
            report.add(link.line, "minor", "anchor text", f"'{link.text}' says nothing about the page it opens")
    for link, target in broken:
        report.add(link.line, "critical", "broken internal link", f"'{link.url}' points to no page of the site")
    unique_internal = {t.path for _, t in internal}
    report.measurements["internal_links"] = {
        "links": len(internal),
        "pages": len(unique_internal),
        "broken": len(broken),
    }
    if not site_built:
        report.measurements["internal_links"]["note"] = "site not built: only links to posts were checked"
    n = len(unique_internal)
    if n == 0:
        report.add(0, "important", "internal links", "no internal link: run internal_links.py for suggestions")
    elif n < 3:
        report.add(0, "minor", "internal links", f"{n} internal links (the rubric wants 3–10)")
    cap = 0 if n == 0 else 2 if n < 3 else 3 if n > 10 else 4
    if broken:
        cap = min(cap, 1)
    report.cap(
        "SEO Optimization", "Internal linking (3–10 contextual)", 4, cap, f"{n} pages linked, {len(broken)} broken"
    )

    domains = {}
    for link, target in external:
        host = re.sub(r"^www\.", "", re.sub(r"^https?://", "", target.path).split("/")[0].lower())
        tier = "high" if HIGH_TIER.search(host) else "low" if LOW_TIER.search(host) else "other"
        domains.setdefault(host, tier)
    tiers = {t: sum(1 for d in domains.values() if d == t) for t in ("high", "other", "low")}
    report.measurements["external_links"] = {"links": len(external), "domains": len(domains), "tiers": tiers}
    authoritative = tiers["high"] + tiers["other"]
    if authoritative < 3:
        report.add(
            0, "important", "external links", f"{authoritative} external sources besides social sites (wants 3–8)"
        )
    cap = 0 if not external else 1 if authoritative < 3 else 2
    report.cap(
        "SEO Optimization",
        "External linking (tier 1–3)",
        2,
        cap,
        f"{len(domains)} domains: {tiers['high']} official, {tiers['other']} other, {tiers['low']} social/UGC (rough)",
    )
    for line, url in bare_urls(post):
        report.add(line, "important", "bare URL", f"{url} → give it descriptive link text")


# ------------------------------------------------------------------------------ E-E-A-T, technical


def measure_trust(profile: Profile, post: Post, report: Report) -> None:
    """Author, numbers without a source in their paragraph."""
    if not post.front_matter.get("author"):
        report.add(1, "critical", "author", "no author in the front matter")
        report.cap("E-E-A-T Signals", "Author attribution", 4, 0, "no author field")
    unsourced = []
    for block in blocks(post):
        if block.kind not in ("paragraph", "item", "quote", "table"):
            continue
        if STATISTIC.search(block.text) and not re.search(r"\]\(|href=|<https?://", block.markdown):
            figures = ", ".join(sorted(set(m.group(0).strip() for m in STATISTIC.finditer(block.text)))[:4])
            unsourced.append(block.line)
            report.add(block.line, "important", "unsourced figure", f"{figures}: no link to a source in this paragraph")
    report.measurements["figures_without_a_link"] = len(unsourced)


def image_file(profile: Profile, url: str) -> Path | None:
    """The repository file an image URL points to, when it is local."""
    path = strip_liquid(url).split("?")[0].split("#")[0]
    if "{{" in path or "{%" in path:
        return None
    if re.match(r"^[a-z]+://", path):
        blog = str(profile.get("blog.url", "")).rstrip("/")
        if not path.startswith(blog):
            return None
        path = path[len(blog) :]
    return profile.root / path.lstrip("/")


def _has_hero_attributes(attributes: str, template: str) -> bool:
    """
    Whether a hero image has what the blog's template asks for: a width, a height and the template's classes.

    The values may differ from the template: an older image keeps its own size, which is what the
    browser needs to reserve its space.
    """
    if template and "width" in template and not re.search(r"\bwidth\s*=", attributes):
        return False
    if template and "height" in template and not re.search(r"\bheight\s*=", attributes):
        return False
    classes = re.findall(r"(?<![\w-])\.([\w-]+)", template)
    return all(re.search(rf"(?<![\w-])\.{re.escape(c)}\b", attributes) for c in classes)


def measure_technical(profile: Profile, post: Post, report: Report) -> None:
    """Images, hero, OG image, code blocks, tables."""
    images = [link for link in post_links(post) if link.image]
    hero_attributes = str(profile.get("platform.image_attributes") or "").strip()
    missing_alt = missing_file = old_format = heavy = 0
    for i, image in enumerate(images):
        alt = image.text.strip()
        if not alt:
            missing_alt += 1
            report.add(image.line, "minor", "alt text", f"no alt text for {image.url}")
        elif alt.lower() in GENERIC_ALTS or re.fullmatch(r"[\w-]+\.(png|jpe?g|svg|webp|gif)", alt.lower()):
            missing_alt += 1
            report.add(image.line, "minor", "alt text", f"alt text '{alt}' → describe what the image shows")
        path = image_file(profile, image.url)
        if path is not None:
            if not path.is_file():
                missing_file += 1
                report.add(image.line, "critical", "missing image", f"{image.url} does not exist in the repository")
            elif path.stat().st_size > 200_000:
                heavy += 1
                report.add(image.line, "minor", "image weight", f"{path.name} weighs {path.stat().st_size // 1024} KB")
        if not image.url.lower().split("?")[0].endswith(MODERN_IMAGES):
            old_format += 1
            report.add(image.line, "minor", "image format", f"{image.url}: prefer WebP or AVIF (SVG for diagrams)")
        lazy = "lazy" in image.attributes
        if i == 0 and lazy:
            report.add(image.line, "important", "hero image", 'loading="lazy" on the first image delays the LCP')
        if i == 0 and hero_attributes and not _has_hero_attributes(image.attributes, hero_attributes):
            report.add(
                image.line,
                "minor",
                "hero image",
                f"the first image lacks a width, a height or the blog's class (new posts use {hero_attributes})",
            )
        if i > 0 and not lazy:
            report.add(image.line, "minor", "lazy loading", f'{image.url}: add loading="lazy" (not the hero)')
    report.measurements["images"] = {
        "count": len(images),
        "without_good_alt": missing_alt,
        "missing_files": missing_file,
        "not_webp_avif_svg": old_format,
        "over_200_kb": heavy,
    }
    cap = 3 - bool(missing_alt) - bool(old_format) - bool(images and "lazy" in images[0].attributes)
    report.cap(
        "Technical Elements",
        "Image optimization",
        3,
        0 if missing_file else cap,
        f"{len(images)} images, {missing_alt} weak alts, {old_format} old formats, {missing_file} missing",
    )

    og = post.front_matter.get("image")
    if isinstance(og, dict):
        og = og.get("path") or og.get("feature")
    if not og:
        report.add(1, "important", "og:image", "no image in the front matter: link previews will have no picture")
        report.cap("Technical Elements", "OG / social meta tags", 2, 0, "no image in the front matter")
    else:
        path = image_file(profile, str(og))
        if path is not None and not path.is_file():
            report.add(1, "critical", "og:image", f"the front matter image {og} does not exist")
            report.cap("Technical Elements", "OG / social meta tags", 2, 1, "front matter image missing")
        else:
            report.cap(
                "Technical Elements",
                "OG / social meta tags",
                2,
                2,
                "front matter image set; seo_check.py checks the tags",
            )

    blocks_of_code = code_blocks(post)
    untagged = [b for b in blocks_of_code if not b.language]
    for b in untagged:
        report.add(b.line, "important", "code language", "code block without a language tag")
    report.measurements["code_blocks"] = {"count": len(blocks_of_code), "without_language": len(untagged)}
    tables = sum(1 for line in post.body.split("\n") if re.fullmatch(r"\s*\|?[\s:|-]*-{3,}[\s:|-]*\|?\s*", line))
    report.measurements["tables"] = tables


def measure_robots(profile: Profile, report: Report) -> None:
    """Whether robots.txt blocks search or AI crawlers from the whole site."""
    robots = next(
        (p for p in (profile.root / "robots.txt", profile.root / "_site" / "robots.txt") if p.is_file()), None
    )
    if robots is None:
        report.measurements["robots_txt"] = "none (everything allowed)"
        report.cap("AI Citation Readiness", "AI crawler accessibility", 2, 2, "no robots.txt")
        return
    blocked = []
    agents: list[str] = []
    in_rules = False
    for raw in robots.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.split("#")[0].strip()
        key, _, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            agents = [] if in_rules else agents
            agents.append(value)
            in_rules = False
        elif key in ("disallow", "allow"):
            in_rules = True
            if key == "disallow" and value == "/":
                blocked += [a for a in agents if a == "*" or a.lower() in (c.lower() for c in AI_CRAWLERS)]
    report.measurements["robots_txt"] = {
        "file": str(robots.relative_to(profile.root)),
        "blocks_everything_for": blocked,
    }
    if blocked:
        report.add(
            0,
            "critical" if "*" in blocked or "Googlebot" in blocked else "important",
            "robots.txt",
            f"robots.txt blocks the whole site for {', '.join(blocked)}",
        )
    report.cap(
        "AI Citation Readiness",
        "AI crawler accessibility",
        2,
        0 if blocked else 2,
        f"robots.txt blocks {', '.join(blocked)}" if blocked else "robots.txt allows the crawlers",
    )


# ----------------------------------------------------------------------------------------- report


def measure(profile: Profile, post: Post, posts: list[Post] | None = None) -> Report:
    """
    Run every check on a post.

    Args:
        profile: The blog's profile
        post: The draft or post
        posts: The blog's published posts (read when not given)

    Returns:
        The measurements, the findings and the caps
    """
    language = str(profile.get("blog.language", "en")).split("-")[0].lower()
    shown = post.path.relative_to(profile.root) if profile.root in post.path.parents else post.path
    report = Report(str(shown), post.title, language)
    posts = published_posts(profile) if posts is None else posts
    measure_content(post, report, language)
    measure_seo(profile, post, posts, report)
    measure_trust(profile, post, report)
    measure_technical(profile, post, report)
    measure_robots(profile, report)
    order = {"critical": 0, "important": 1, "minor": 2}
    report.findings.sort(key=lambda f: (order[f.severity], f.line))
    return report


def render(report: Report) -> str:
    """The report as Markdown, for the review."""
    m = report.measurements
    out = [f'# Measured checks: "{report.title}"', ""]
    out.append(
        f"File: `{report.file}` · language `{report.language}` · {m.get('words', 0)} words · "
        f"~{m.get('reading_minutes', 0)} min read"
    )
    out += ["", "## Measurements", "", "| Measurement | Value |", "| --- | --- |"]
    for key, value in m.items():
        if isinstance(value, dict):
            value = ", ".join(f"{k}: {v}" for k, v in value.items() if v is not None)
        out.append(f"| {key.replace('_', ' ')} | {value} |")
    icons = {"critical": "🔴", "important": "🟡", "minor": "🔵"}
    out += ["", f"## Findings ({len(report.findings)})", ""]
    for f in report.findings:
        where = f"[line ~{f.line}] " if f.line else ""
        out.append(f"- {icons[f.severity]} {where}**{f.check}**: {f.detail}")
    if not report.findings:
        out.append("None.")
    out += [
        "",
        "## Measured caps",
        "",
        "Score each item at most its cap; items not listed are judged by reading.",
        "",
        "| Category | Item | Cap | Max | Why |",
        "| --- | --- | --- | --- | --- |",
    ]
    for c in report.caps:
        out.append(f"| {c.category} | {c.item} | {c.cap} | {c.max} | {c.why} |")
    return "\n".join(out)


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        print("Usage: uv run score.py <slug or path> [--json]", file=sys.stderr)
        sys.exit(1)
    profile = load_profile_or_exit()
    try:
        post = find_post(profile, args[0])
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    report = measure(profile, post)
    if "--json" in sys.argv:
        print(json.dumps(asdict(report), indent=2, ensure_ascii=False, default=str))
    else:
        print(render(report))


if __name__ == "__main__":
    main()
