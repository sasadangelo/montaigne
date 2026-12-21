"""
weight.py — what makes each page of the built site heavy, read from the files, without a browser.

audit.py calls check_site(): for every page of the build, each image's weight and format, its real size against
the size the page shows it at, width and height missing (the layout shifts while it loads; not when the
stylesheet sizes the image's class), the hero image lazy-loaded (a later Largest Contentful Paint) and the images
below it that are not (unless the same file already showed above it), the embeds, and the weight of the whole
page: HTML, styles, scripts and images, as files of the build. What the theme puts on every page (the logo, the
stylesheet) is counted once, as a site finding.

It is the free, fast part of the speed checks: PageSpeed Insights (the kpi skill's pagespeed.py) measures the
live pages, with real Chrome users' data.

Image sizes are read from the file headers (PNG, JPEG, GIF, WebP, AVIF, SVG): no image library is needed.
"""

import re
import struct
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

HEAVY_IMAGE = 200_000  # bytes: an image over this weighs on the page
MODERN_FORMAT_FROM = 100_000  # a PNG or JPEG over this would be much lighter as WebP or AVIF
ENOUGH_RATIO = 2.0  # retina screens need an image twice as wide as shown, not more
OVERSIZED_RATIO = 2.5  # reported from here: a little over twice is not worth a new file
HEAVY_SVG = 100_000
PAGE_IMPORTANT = 2_000_000  # bytes of the whole page
PAGE_MINOR = 1_000_000
SHARED_SHARE = 0.5  # an asset on at least half the pages belongs to the theme


# ------------------------------------------------------------------------------------- image sizes


def image_size(path: Path) -> tuple[int, int] | None:
    """
    The pixel width and height of an image file, from its header.

    Args:
        path: A PNG, JPEG, GIF, WebP, AVIF or SVG file

    Returns:
        (width, height), or None when the format or the file is not understood
    """
    try:
        with open(path, "rb") as handle:
            head = handle.read(65536)
    except OSError:
        return None
    if head.startswith(b"\x89PNG\r\n\x1a\n") and head[12:16] == b"IHDR":
        return struct.unpack(">II", head[16:24])
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return struct.unpack("<HH", head[6:10])
    if head.startswith(b"\xff\xd8"):
        return _jpeg_size(path)
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return _webp_size(head)
    if head[4:8] == b"ftyp" and head[8:12] in (b"avif", b"avis", b"mif1"):
        at = head.find(b"ispe")  # the image spatial extents box: version and flags, then width and height
        return struct.unpack(">II", head[at + 8 : at + 16]) if at > 0 else None
    if path.suffix.lower() == ".svg":
        return _svg_size(head.decode("utf-8", errors="replace"))
    return None


def _jpeg_size(path: Path) -> tuple[int, int] | None:
    """The size in the first start-of-frame marker of a JPEG."""
    data = path.read_bytes()
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        length = struct.unpack(">H", data[i + 2 : i + 4])[0]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            height, width = struct.unpack(">HH", data[i + 5 : i + 9])
            return width, height
        i += 2 + length
    return None


def _webp_size(head: bytes) -> tuple[int, int] | None:
    kind = head[12:16]
    if kind == b"VP8 " and len(head) >= 30:
        width, height = struct.unpack("<HH", head[26:30])
        return width & 0x3FFF, height & 0x3FFF
    if kind == b"VP8L" and len(head) >= 25:
        bits = int.from_bytes(head[21:25], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if kind == b"VP8X" and len(head) >= 30:
        return int.from_bytes(head[24:27], "little") + 1, int.from_bytes(head[27:30], "little") + 1
    return None


def _svg_size(text: str) -> tuple[int, int] | None:
    tag = re.search(r"<svg\b[^>]*>", text, re.S)
    if not tag:
        return None
    attrs = tag.group(0)
    width = re.search(r'\bwidth=["\']\s*([\d.]+)(px)?\s*["\']', attrs)
    height = re.search(r'\bheight=["\']\s*([\d.]+)(px)?\s*["\']', attrs)
    if width and height:
        return round(float(width.group(1))), round(float(height.group(1)))
    box = re.search(r'\bviewBox=["\']\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', attrs)
    if box:
        return round(float(box.group(1))), round(float(box.group(2)))
    return None


# ------------------------------------------------------------------------------------------ pages


@dataclass
class Finding:
    """A problem of a page, or of an image wherever it appears."""

    severity: str  # important, minor
    check: str  # page: hero image, lazy loading, layout shift, image size, embed, page weight; image: weight, format
    detail: str
    asset: str = ""  # the file it is about, as a path of the build; "" for the page itself


@dataclass
class PageWeight:
    """What a page of the build loads, and what makes it heavy."""

    url: str
    bytes: dict[str, int] = field(default_factory=dict)  # html, css, js, images (loaded at once), lazy images
    total: int = 0  # what loads at once: html, css, js and the images not lazy-loaded
    images: int = 0
    external: list[str] = field(default_factory=list)  # hosts of third-party scripts, styles, images and embeds
    findings: list[Finding] = field(default_factory=list)


@dataclass
class ImageWeight:
    """An image of the build that weighs too much, wherever it is shown."""

    path: str  # in the build, e.g. /assets/img/hero.png
    bytes: int
    size: tuple[int, int] | None
    pages: int  # pages that show it
    findings: list[Finding] = field(default_factory=list)


@dataclass
class SiteWeight:
    """Every page's weight, the images to make lighter, and the findings that belong to the theme."""

    pages: list[PageWeight] = field(default_factory=list)
    images: list[ImageWeight] = field(default_factory=list)
    site_wide: list[dict[str, object]] = field(default_factory=list)  # findings on most pages: check, detail, pages
    skipped: int = 0  # noindex pages, which readers do not come to


def _kb(size: int) -> str:
    return f"{size / 1000:,.0f} KB" if size < 1_000_000 else f"{size / 1_000_000:.1f} MB"


def _local_file(site: Path, base: str, host: str, page_url: str, src: str) -> Path | None:
    """The file of the build that a src or href points to; None for another site's, or a file the build lacks."""
    target = urlparse(urljoin(page_url, src))
    netloc = target.netloc.lower().removeprefix("www.")
    if target.scheme not in ("http", "https"):
        return None
    if netloc != host and not re.match(r"(localhost|127\.0\.0\.1)(:\d+)?$", netloc):
        return None
    path = target.path[len(base) :] if base and target.path.startswith(base) else target.path
    relative = unquote(path).lstrip("/")
    for candidate in (site / relative, site / relative / "index.html"):
        if candidate.is_file():
            return candidate
    return None


def _number(value: str) -> int | None:
    value = (value or "").strip().removesuffix("px")
    return int(value) if value.isdigit() else None


def _shown_width(img, content_width: int) -> int | None:
    """The width the page shows an image at: its width attribute or style, else the content column's."""
    width = _number(img.get("width"))
    if width:
        return width
    style = re.search(r"(?:^|;)\s*width\s*:\s*(\d+)px", img.get("style") or "")
    if style:
        return int(style.group(1))
    return content_width or None


RULE = re.compile(r"([^{}]+)\{([^{}]*)\}")
FIXED = r"\s*:\s*[\d.]+(?:px|rem|em)\b"


def _sized_classes(path: Path) -> frozenset[str]:
    """
    The classes a stylesheet gives a fixed width and height (or an aspect ratio): an image of one of them keeps its
    place while it loads, without width and height in the HTML. Read once for all the pages that load it.
    """
    stat = path.stat()
    return _sized_classes_of(path, stat.st_mtime_ns, stat.st_size)


@lru_cache(maxsize=64)
def _sized_classes_of(path: Path, mtime: int, size: int) -> frozenset[str]:
    props: dict[str, set[str]] = {}
    text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8", errors="replace"), flags=re.S)
    for selectors, body in RULE.findall(text):
        found = {
            prop
            for prop, pattern in (("width", "(?<![-\\w])width" + FIXED), ("height", "(?<![-\\w])height" + FIXED))
            if re.search(pattern, body, re.I)
        }
        if re.search(r"aspect-ratio\s*:", body, re.I):
            found.add("ratio")
        if not found:
            continue
        for selector in selectors.split(","):
            last = re.split(r"[\s>+~]+", selector.strip())[-1]  # the element the rule sizes
            for name in re.findall(r"\.([\w-]+)", last):
                props.setdefault(name, set()).update(found)
    return frozenset(name for name, found in props.items() if {"width", "height"} <= found or "ratio" in found)


def _keeps_place(img, sized: set[str]) -> bool:
    """Whether the browser knows an image's box before it loads: width and height, a fixed style, or its class."""
    if img.get("width") and img.get("height"):
        return True
    style = img.get("style") or ""
    if re.search("(?<![-\\w])width" + FIXED, style) and re.search("(?<![-\\w])height" + FIXED, style):
        return True
    return bool(set((img.get("class") or "").split()) & sized)


SMALL = re.compile(r"avatar|logo|icon|emoji|badge|author|profile|gravatar", re.I)


def _hero(images: list, hero_name: str):
    """
    The image the reader sees first and largest, the likely Largest Contentful Paint.

    The post's own image (its front matter's), when the page shows it; else the first image of the article that is
    not small (an avatar, a logo, an icon: by its class, its name, or a width or height under 200).
    """
    if hero_name:
        for img in images:
            if (img.get("src") or img.get("data-src") or "").split("?")[0].endswith("/" + hero_name):
                return img
    for img in images:
        marker = f"{img.get('class')} {img.get('src')} {img.get('alt')}"
        if SMALL.search(marker):
            continue
        sizes = [n for n in (_number(img.get("width")), _number(img.get("height"))) if n]
        if sizes and min(sizes) < 200:
            continue
        return img
    return None


def check_page(
    site: Path,
    file: Path,
    url: str,
    blog_url: str,
    content_width: int,
    parse,
    article_region,
    hero_name: str = "",
) -> tuple[PageWeight | None, dict[str, Path]]:
    """
    Weigh one page of the build.

    Args:
        site: The build folder
        file: The page's HTML file
        url: The page's public URL
        blog_url: The profile's blog.url
        content_width: The width of the blog's content column (illustrations.width), for images without width
        parse: seo_check.parse
        article_region: seo_check.article_region
        hero_name: The file name of the post's own image (its front matter's image), when the page is a post

    Returns:
        The page's weight (None for a noindex page, which readers do not come to), and the images it shows, by
        their path in the build
    """
    blog = urlparse(blog_url)
    host, base = blog.netloc.lower().removeprefix("www."), blog.path.rstrip("/")
    markup = file.read_text(encoding="utf-8", errors="replace")
    root, scripts = parse(markup)
    robots = " ".join(n.get("content") for n in root.find_all("meta") if n.get("name").lower() == "robots")
    if "noindex" in robots.lower():
        return None, {}
    report = PageWeight(url, {"html": len(markup.encode("utf-8")), "css": 0, "js": 0, "images": 0, "lazy images": 0})
    counted: set[Path] = set()
    shown: dict[str, Path] = {}

    def load(kind: str, src: str) -> Path | None:
        """Count a file the page loads, once; note the host of another site's."""
        path = _local_file(site, base, host, url, src)
        if path is None:
            netloc = urlparse(urljoin(url, src)).netloc.lower()
            if netloc and netloc.removeprefix("www.") != host:
                report.external.append(netloc)
            return None
        if path not in counted:
            counted.add(path)
            report.bytes[kind] += path.stat().st_size
        return path

    sized: set[str] = set()
    for link in root.find_all("link"):
        if "stylesheet" in (link.get("rel") or "").lower().split():
            sheet = load("css", link.get("href"))
            if sheet is not None:
                sized |= _sized_classes(sheet)
    for attrs, _ in scripts:
        if attrs.get("src"):
            load("js", attrs["src"])

    region, _ = article_region(root)
    in_article = [img for img in region.find_all("img")]
    hero = _hero(in_article, hero_name)
    after_hero = {id(img) for img in in_article[in_article.index(hero) + 1 :]} if hero is not None else set()
    images = root.find_all("img")
    report.images = len(images)
    loaded: set[str] = set()  # the files already shown higher up: the browser does not fetch them again
    for img in images:
        src = img.get("src") or img.get("data-src")
        if not src or src.startswith("data:"):
            continue
        name = unquote(src.rsplit("/", 1)[-1].split("?")[0]) or src
        lazy = (img.get("loading") or "").lower() == "lazy" or bool(img.get("data-src") and not img.get("src"))
        path = load("lazy images" if lazy else "images", src)
        asset = "/" + str(path.relative_to(site)) if path else src
        again = asset in loaded
        loaded.add(asset)
        if img is hero and lazy:
            report.findings.append(
                Finding("important", "hero image", f'{name}: loading="lazy" on the first image delays the LCP', asset)
            )
        elif id(img) in after_hero and not lazy and not again:
            report.findings.append(
                Finding("minor", "lazy loading", f'{name}: below the first screen without loading="lazy"', asset)
            )
        if not _keeps_place(img, sized):
            report.findings.append(
                Finding("minor", "layout shift", f"{name}: no width and height, the page jumps while it loads", asset)
            )
        if path is None:
            continue
        shown[asset] = path
        real = image_size(path) if path.suffix.lower() != ".svg" else None
        width = _shown_width(img, content_width)
        if real and width and real[0] > OVERSIZED_RATIO * width and not img.get("srcset"):
            report.findings.append(
                Finding(
                    "minor",
                    "image size",
                    f"{name}: {real[0]}×{real[1]} shown at {width} px wide; {round(ENOUGH_RATIO * width)} px is "
                    "enough (or a srcset)",
                    asset,
                )
            )

    for frame in root.find_all({"iframe", "video"}):
        src = frame.get("src") or frame.get("data-src")
        target = urlparse(urljoin(url, src or ""))
        if target.netloc and target.netloc.lower().removeprefix("www.") != host:
            report.external.append(target.netloc.lower())
        if frame.tag == "iframe" and (frame.get("loading") or "").lower() != "lazy":
            where = target.netloc or "the site"
            report.findings.append(
                Finding("minor", "embed", f'<iframe> from {where} without loading="lazy"', src or "")
            )
    report.total = sum(v for k, v in report.bytes.items() if k != "lazy images")
    report.external = sorted(set(report.external))
    if report.total >= PAGE_MINOR:
        severity = "important" if report.total >= PAGE_IMPORTANT else "minor"
        heaviest = max(((k, v) for k, v in report.bytes.items() if k != "lazy images"), key=lambda kv: kv[1])
        report.findings.append(
            Finding(
                severity, "page weight", f"{_kb(report.total)} at first load, {_kb(heaviest[1])} of it {heaviest[0]}"
            )
        )
    return report, shown


def check_image(path: Path) -> list[Finding]:
    """What makes an image heavy wherever it is shown: its weight and its format."""
    size = path.stat().st_size
    suffix = path.suffix.lower()
    name = path.name
    found = []
    if size >= (HEAVY_SVG if suffix == ".svg" else HEAVY_IMAGE):
        found.append(Finding("important", "image weight", f"{name}: {_kb(size)}"))
    if suffix in (".png", ".jpg", ".jpeg") and size >= MODERN_FORMAT_FROM:
        found.append(
            Finding("minor", "image format", f"{name}: {suffix[1:].upper()}; WebP or AVIF would weigh much less")
        )
    return found


GROUPED = {
    "lazy loading": 'images below the first screen without loading="lazy"',
    "layout shift": "images without width and height: the page jumps while they load",
    "image size": "images larger than shown",
}


def _grouped(findings: list[Finding]) -> list[Finding]:
    """A page's findings, with three or more of the same kind of image problem said once, with examples."""
    out, by_check = [], {}
    for f in findings:
        by_check.setdefault(f.check, []).append(f)
    for check, group in by_check.items():
        if check in GROUPED and len(group) >= 3:
            names = ", ".join(f.detail.split(":", 1)[0] for f in group[:2])
            out.append(Finding(group[0].severity, check, f"{len(group)} {GROUPED[check]} ({names}…)"))
        else:
            out += group
    return out


def check_site(
    site: Path,
    files: list[tuple[Path, str]],
    blog_url: str,
    content_width: int,
    parse,
    article_region,
    heroes: dict[str, str] | None = None,
) -> SiteWeight:
    """
    Weigh every page of the build: the pages, the images, and once what the theme puts on most pages.

    Args:
        site: The build folder
        files: The pages to weigh, with their public URLs
        blog_url: The profile's blog.url
        content_width: The width of the content column in pixels (illustrations.width)
        parse: seo_check.parse
        article_region: seo_check.article_region
        heroes: The file name of each post's own image, by the post's URL

    Returns:
        The pages, heaviest first, without the theme's findings; the images to make lighter, the most bytes
        served first (weight × pages);
        the theme's findings
    """
    result = SiteWeight()
    heroes = heroes or {}
    on_pages: Counter = Counter()
    image_pages: Counter = Counter()
    image_files: dict[str, Path] = {}
    for file, url in files:
        page, shown = check_page(site, file, url, blog_url, content_width, parse, article_region, heroes.get(url, ""))
        if page is None:
            result.skipped += 1
            continue
        result.pages.append(page)
        on_pages.update({(f.check, f.asset) for f in page.findings if f.asset})
        image_pages.update(shown.keys())
        image_files.update(shown)
    threshold = max(3, int(len(result.pages) * SHARED_SHARE))
    shared = {key for key, n in on_pages.items() if n >= threshold}
    seen = set()
    for page in result.pages:
        for f in page.findings:
            key = (f.check, f.asset)
            if key in shared and key not in seen:
                seen.add(key)
                result.site_wide.append(
                    {"severity": f.severity, "check": f.check, "detail": f.detail, "pages": on_pages[key]}
                )
        page.findings = _grouped([f for f in page.findings if (f.check, f.asset) not in shared])
    for asset, path in image_files.items():
        findings = check_image(path)
        if findings:
            size = image_size(path) if path.suffix.lower() != ".svg" else None
            result.images.append(ImageWeight(asset, path.stat().st_size, size, image_pages[asset], findings))
    result.images.sort(key=lambda i: -i.pages * i.bytes)
    result.pages.sort(key=lambda p: -p.total)
    return result
