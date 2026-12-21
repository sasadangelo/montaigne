"""
A built site for the fixture blog, as `jekyll build` would write it: one page per published post, a home page,
an about page, robots.txt, a sitemap and the images, with real PNG files so their size can be read.
"""

import json
import struct
import zlib
from pathlib import Path
from montaigne_posts import post_path, published_posts
from montaigne_profile import Profile


def png(width: int, height: int, noise: int = 0) -> bytes:
    """A valid PNG of the given size; noise > 0 adds that many bytes of incompressible data to make it heavier."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    rows = b"".join(b"\x00" + b"\x80\x80\x80" * width for _ in range(height))
    extra = chunk(b"tEXt", b"pad\x00" + bytes(i * 7 % 251 for i in range(noise))) if noise else b""
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + extra
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


def page(
    title: str,
    body: str = "",
    canonical: str = "",
    description: str = "Docker volumes keep a container's data, with bind mounts and named volumes compared.",
    image: str = "/assets/img/hero.png",
    head_extra: str = "",
) -> str:
    """A post page with the head jekyll-seo-tag writes, and the body in <div class="post-content">."""
    ld = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": title,
        "image": "https://example.com" + image,
        "datePublished": "2024-03-10",
        "dateModified": "2024-03-10",
        "author": {"@type": "Person", "name": "Jane Doe", "url": "https://example.com/about/"},
        "publisher": {"@type": "Organization", "name": "Test Blog", "logo": "https://example.com/logo.png"},
    }
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": []}
    meta_description = f'<meta name="description" content="{description}">' if description else ""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>{meta_description}
<link rel="canonical" href="{canonical}">
<meta property="og:title" content="{title}"><meta property="og:description" content="{description}">
<meta property="og:image" content="https://example.com{image}"><meta property="og:url" content="{canonical}">
<meta property="og:type" content="article"><meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="https://example.com{image}">
<link rel="stylesheet" href="/assets/css/main.css">
<script type="application/ld+json">{json.dumps(ld)}</script>
<script type="application/ld+json">{json.dumps(crumbs)}</script>{head_extra}
</head><body><nav><a href="/">Home</a> <a href="/about/">About</a></nav>
<div class="post-content">{body}</div>
<footer><a href="/about/">About</a></footer></body></html>
"""


DEFAULT_BODY = """<h1>{title}</h1>
<p><img src="/assets/img/hero.png" alt="Docker volumes hero" width="760" height="400"></p>
<p>A container loses its files when it is removed. Docker volumes keep the data outside the container.</p>
<h2>Named volumes</h2><p>A named volume lives in Docker's own folder.</p>
<p><img src="/assets/img/diagram.png" alt="Diagram of a volume" width="760" height="300" loading="lazy"></p>
<h2>Bind mounts</h2><p>Read the <a href="https://docs.docker.com/storage/volumes/">official guide</a>.</p>
"""


def write_site(blog: Profile, overrides: dict[str, str] | None = None, folder: str = "_site") -> Path:
    """
    Write the built site of the fixture blog.

    Args:
        blog: The fixture blog's profile
        overrides: Pages to write instead of the default ones, by URL path
        folder: The site's folder in the blog

    Returns:
        The site's folder
    """
    site = blog.root / folder
    pages: dict[str, str] = {}
    for post in published_posts(blog):
        path = post_path(blog, post)
        url = "https://example.com" + path
        description = str(post.front_matter.get("excerpt"))
        pages[path] = page(post.title, DEFAULT_BODY.format(title=post.title), url, description)
    pages["/"] = page(
        "Test Blog", "<h1>Test Blog</h1>" + "".join(f'<a href="{p}">post</a>' for p in pages), "https://example.com/"
    )
    pages["/about/"] = page(
        "About Jane Doe, who writes this blog", "<h1>About</h1><p>Jane.</p>", "https://example.com/about/"
    )
    pages.update(overrides or {})
    for path, markup in pages.items():
        file = site / path.lstrip("/") / "index.html"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(markup, encoding="utf-8")
    images = site / "assets" / "img"
    images.mkdir(parents=True, exist_ok=True)
    (images / "hero.png").write_bytes(png(760, 400))
    (images / "diagram.png").write_bytes(png(760, 300))
    (site / "assets" / "css").mkdir(parents=True, exist_ok=True)
    (site / "assets" / "css" / "main.css").write_text("body{margin:0}" * 100, encoding="utf-8")
    (site / "robots.txt").write_text("User-agent: *\nDisallow: /private/\nSitemap: https://example.com/sitemap.xml\n")
    locs = "".join(f"<url><loc>https://example.com{p}</loc></url>" for p in pages)
    (site / "sitemap.xml").write_text(f'<?xml version="1.0"?><urlset>{locs}</urlset>', encoding="utf-8")
    return site
