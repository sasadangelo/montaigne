"""weight.py: the page weight checks of the audit, on the files of a build."""

import struct
import audit
import seo_check
import weight
from sites import DEFAULT_BODY, page, png, write_site


def test_image_sizes_from_the_headers(tmp_path):
    files = {
        "a.png": png(760, 400),
        "b.gif": b"GIF89a" + struct.pack("<HH", 32, 16) + b"\x00" * 10,
        "c.jpg": b"\xff\xd8\xff\xe0"
        + struct.pack(">H", 16)
        + b"\x00" * 14
        + b"\xff\xc0"
        + struct.pack(">HBHH", 17, 8, 300, 1200)
        + b"\x00" * 12,
        "d.webp": b"RIFF"
        + b"\x00" * 4
        + b"WEBPVP8X"
        + b"\x00" * 8
        + (1599).to_bytes(3, "little")
        + (899).to_bytes(3, "little"),
        "e.svg": b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 400"></svg>',
        "f.svg": b'<svg width="120px" height="60" xmlns="http://www.w3.org/2000/svg"></svg>',
        "g.avif": b"\x00\x00\x00\x1cftypavif" + b"\x00" * 16 + b"ispe" + b"\x00" * 4 + struct.pack(">II", 640, 480),
        "h.txt": b"not an image",
    }
    sizes = {}
    for name, data in files.items():
        (tmp_path / name).write_bytes(data)
        sizes[name] = weight.image_size(tmp_path / name)
    assert sizes == {
        "a.png": (760, 400),
        "b.gif": (32, 16),
        "c.jpg": (1200, 300),
        "d.webp": (1600, 900),
        "e.svg": (760, 400),
        "f.svg": (120, 60),
        "g.avif": (640, 480),
        "h.txt": None,
    }


def weigh(blog, site, path):
    file = site / path.lstrip("/") / "index.html"
    found, _ = weight.check_page(
        site, file, "https://example.com" + path, "https://example.com", 760, seo_check.parse, seo_check.article_region
    )
    return found


def test_a_light_page_has_nothing_to_fix(blog):
    site = write_site(blog)
    found = weigh(blog, site, "/docker-volumes/")
    assert found.findings == []
    assert found.images == 2
    assert found.bytes["images"] == (site / "assets/img/hero.png").stat().st_size
    assert found.bytes["lazy images"] == (site / "assets/img/diagram.png").stat().st_size
    assert found.bytes["css"] == 1400
    assert found.total == found.bytes["html"] + found.bytes["css"] + found.bytes["images"]


def test_what_makes_a_page_slow(blog):
    body = (
        "<h1>Slow</h1>"
        '<img class="avatar" src="/assets/img/avatar.png" alt="Jane">'  # small: not the hero
        '<img src="/assets/img/big.png" alt="Hero" loading="lazy">'  # lazy hero, no size, larger than shown
        '<img src="/assets/img/diagram.png" alt="Below" width="760" height="300">'  # below the hero, not lazy
        '<iframe src="https://www.youtube.com/embed/x"></iframe>'
    )
    site = write_site(blog, overrides={"/slow/": page("Slow page", body, "https://example.com/slow/")})
    (site / "assets/img/big.png").write_bytes(png(2400, 1200, noise=300_000))
    (site / "assets/img/avatar.png").write_bytes(png(80, 80))
    found = weigh(blog, site, "/slow/")
    assert {(f.check, f.asset) for f in found.findings} == {
        ("hero image", "/assets/img/big.png"),
        ("layout shift", "/assets/img/avatar.png"),
        ("layout shift", "/assets/img/big.png"),
        ("image size", "/assets/img/big.png"),
        ("lazy loading", "/assets/img/diagram.png"),
        ("embed", "https://www.youtube.com/embed/x"),
    }
    assert "www.youtube.com" in found.external
    assert "2400×1200 shown at 760 px wide" in next(f.detail for f in found.findings if f.check == "image size")
    assert {f.check for f in weight.check_image(site / "assets/img/big.png")} == {"image weight", "image format"}


def test_a_heavy_page(blog):
    body = '<img src="/assets/img/big.png" alt="Hero" width="760" height="400">'
    site = write_site(blog, overrides={"/heavy/": page("Heavy page", body, "https://example.com/heavy/")})
    (site / "assets/img/big.png").write_bytes(png(760, 400, noise=2_100_000))
    found = weigh(blog, site, "/heavy/")
    assert [(f.check, f.severity) for f in found.findings] == [("page weight", "important")]


def test_noindex_pages_are_left_out(blog):
    noindex = page("Medium edition", "<p>x</p>", "", head_extra='<meta name="robots" content="noindex">')
    site = write_site(blog, overrides={"/medium/x/": noindex})
    assert weigh(blog, site, "/medium/x/") is None


def test_the_theme_is_reported_once(blog):
    logo = '<img src="/assets/img/logo.png" alt="Logo">'  # no width and height, on every page
    overrides = {}
    for path in ("/a/", "/b/", "/c/", "/d/"):
        markup = page("A page", DEFAULT_BODY.format(title="A page"), "https://example.com" + path)
        overrides[path] = markup.replace("<nav>", "<nav>" + logo)  # in the menu, not the article
    site = write_site(blog, overrides=overrides)
    (site / "assets/img/logo.png").write_bytes(png(40, 40))
    files = [(site / p.lstrip("/") / "index.html", "https://example.com" + p) for p in overrides]
    found = weight.check_site(site, files, "https://example.com", 760, seo_check.parse, seo_check.article_region)
    assert [(s["check"], s["pages"]) for s in found.site_wide] == [("layout shift", 4)]
    assert all(not p.findings for p in found.pages)


def test_the_audit_has_a_page_weight_section(blog):
    site = write_site(blog)
    report = audit.run(blog, site, offline=True, stale_months=24)
    assert len(report.weight["pages"]) == 5  # three posts, the home page, the about page
    assert "## Page weight" in audit.render(report, 24)


def test_images_are_reported_once_and_findings_grouped(blog):
    overrides = {}
    for path in ("/a/", "/b/"):
        body = "".join(f'<img src="/assets/img/n{i}.png" alt="{i}">' for i in range(4))
        overrides[path] = page("A page", body, "https://example.com" + path)
    site = write_site(blog, overrides=overrides)
    for i in range(4):
        (site / f"assets/img/n{i}.png").write_bytes(png(300, 200, noise=250_000 if i == 0 else 0))
    files = [(site / p.lstrip("/") / "index.html", "https://example.com" + p) for p in overrides]
    found = weight.check_site(site, files, "https://example.com", 760, seo_check.parse, seo_check.article_region)
    assert [(i.path, i.pages) for i in found.images] == [("/assets/img/n0.png", 2)]
    lines = {f.check: f.detail for f in found.pages[0].findings}
    assert lines["layout shift"].startswith("4 images without width and height")
    assert lines["lazy loading"].startswith('3 images below the first screen without loading="lazy"')


def test_an_image_sized_by_the_stylesheet_or_shown_again_is_fine(blog):
    body = (
        '<img class="byline-avatar" src="/assets/img/me.png" alt="Me">'  # sized by the CSS, above the hero
        '<img src="/assets/img/hero.png" alt="Hero" width="760" height="400">'
        '<img class="bio-avatar" src="/assets/img/me.png" alt="Me">'  # below the hero, but already loaded
        '<img class="thumb" src="/assets/img/t.png" alt="T">'  # the CSS gives only a width: it still jumps
    )
    site = write_site(blog, overrides={"/p/": page("A post", body, "https://example.com/p/")})
    (site / "assets/img/me.png").write_bytes(png(80, 80))
    (site / "assets/img/t.png").write_bytes(png(120, 80))
    (site / "assets/css/main.css").write_text(
        "/* .thumb{height:9px} */ .post .byline-avatar,.x{width:40px;height:40px}"
        "@media (min-width:600px){.bio-avatar{width:4rem}} .bio-avatar{height:4rem} .thumb{width:120px;max-height:9px}"
    )
    found = weigh(blog, site, "/p/")
    assert {(f.check, f.asset) for f in found.findings} == {
        ("layout shift", "/assets/img/t.png"),
        ("lazy loading", "/assets/img/t.png"),
    }


def test_the_pages_of_a_list_are_one_row(blog):
    def heavy(path):
        return {
            "url": "https://example.com" + path,
            "total": 900_000,
            "images": 8,
            "findings": [{"severity": "minor", "check": "lazy loading", "detail": "6 images…"}],
        }

    found = {"pages": [heavy("/blog/page/6/"), heavy("/post/"), heavy("/blog/page/2/"), heavy("/blog/")], "images": []}
    rows = [line for line in audit.render_weight(found) if line.startswith("| /")]
    assert [row.split(" | ")[0] for row in rows] == [
        "| /blog/page/6/ (and 1 more pages of /blog/)",
        "| /post/",
        "| /blog/",
    ]
