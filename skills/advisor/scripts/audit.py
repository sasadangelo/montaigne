#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6", "pyphen>=0.14"]
# ///
"""
audit.py — SEO audit of the whole blog.

For every published post: the measured checks of the review (score.py, on the Markdown) and the
on-page SEO check (seo_check.py, on the built page). Then, across the whole built site:

- broken links on every page, menus, sidebars and footers included: internal links to pages the
  site does not have, external links that do not answer (unless --offline);
- duplicate <title>s and meta descriptions among the indexable pages;
- orphan posts: no other post and no page of the site links to them in its text;
- stale posts: not updated for --stale-months (default 24), with the passages that may have aged;
- decaying posts, when the kpi skill has stored monthly figures;
- the weight of every page (weight.py): images too heavy, in an old format or larger than shown, without width
  and height, a lazy-loaded hero, images below it loaded at once, embeds, and the page's total.

Findings that repeat on most posts come from the theme or the configuration: they are reported once,
as site fixes. Build the site first, with production URLs:

  JEKYLL_ENV=production bundle exec jekyll build

Usage:
  uv run audit.py                       # Markdown report
  uv run audit.py --offline             # do not fetch external links (much faster)
  uv run audit.py --stale-months 18 --site <folder> --json --out <file>
"""

import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "review" / "scripts"))
import score  # noqa: E402
import seo_check  # noqa: E402
import weight  # noqa: E402
from montaigne_posts import (  # noqa: E402
    Post,
    dated_mentions,
    fetch_all,
    last_updated,
    link_target,
    load_kpi,
    load_post,
    post_links,
    post_path,
    published_posts,
    site_base_path,
)
from montaigne_profile import Profile, load_profile_or_exit  # noqa: E402

SITE_WIDE_SHARE = 0.5  # a finding on at least half the posts (and 5 of them) comes from the theme


@dataclass
class PostAudit:
    """The checks of one post."""

    slug: str
    file: str
    title: str
    url: str
    markdown: dict[str, int] = field(default_factory=dict)  # findings by severity, score.py
    page: dict[str, int] = field(default_factory=dict)  # findings by severity, seo_check.py
    points_lost: int = 0  # rubric points the measured caps take away
    readability: float | None = None
    top: list[str] = field(default_factory=list)  # the worst findings
    page_error: str = ""


@dataclass
class BrokenLink:
    """A link target that does not work, and where it appears."""

    target: str
    kind: str  # internal, external
    status: str
    pages: list[str] = field(default_factory=list)
    texts: list[str] = field(default_factory=list)


@dataclass
class Report:
    """The audit of the blog."""

    date: str
    posts: list[PostAudit] = field(default_factory=list)
    site_wide: list[dict[str, object]] = field(default_factory=list)
    broken_links: list[BrokenLink] = field(default_factory=list)
    links_checked: dict[str, object] = field(default_factory=dict)
    duplicate_titles: dict[str, list[str]] = field(default_factory=dict)
    duplicate_descriptions: dict[str, list[str]] = field(default_factory=dict)
    orphans: list[dict[str, str]] = field(default_factory=list)
    stale: list[dict[str, object]] = field(default_factory=list)
    decaying: list[dict[str, object]] = field(default_factory=list)
    weight: dict[str, object] = field(default_factory=dict)  # pages heaviest first, and the theme's findings
    notes: list[str] = field(default_factory=list)


# ------------------------------------------------------------------------------------------ posts


def audit_posts(profile: Profile, posts: list[Post], site: Path | None, report: Report) -> None:
    """score.py and seo_check.py on every post; repeated findings become site-wide ones."""
    per_post: dict[str, list[tuple[str, str, str]]] = {}
    audits: dict[str, PostAudit] = {}
    for post in posts:
        audit = PostAudit(
            post.slug,
            _shown(profile, post.path),
            post.title,
            str(profile.get("blog.url", "")).rstrip("/") + post_path(profile, post),
        )
        measured = score.measure(profile, post, posts)
        findings = [(f.severity, f.check, f.detail, f.line) for f in measured.findings]
        caps = {(c.category, c.item): (c.cap, c.max) for c in measured.caps}
        audit.readability = (measured.measurements.get("readability") or {}).get("score")
        page_findings: list[tuple[str, str, str, int]] = []
        if site is not None:
            try:
                checked = seo_check.run(profile, post, None, None, True, site)
                page_findings = [(f.severity, f.check, f.detail, 0) for f in checked.findings]
                for c in checked.caps:
                    key = (c["category"], c["item"])
                    cap = min(int(c["cap"]), caps.get(key, (99, 0))[0])
                    caps[key] = (cap, int(c["max"]))
            except FileNotFoundError as e:
                audit.page_error = str(e)
        audit.points_lost = sum(maximum - cap for cap, maximum in caps.values())
        audit.markdown = dict(Counter(f[0] for f in findings))
        audit.page = dict(Counter(f[0] for f in page_findings))
        per_post[post.slug] = [(s, c, d) for s, c, d, _ in findings + page_findings]
        audits[post.slug] = audit
        # The page repeats what the Markdown already says (the description is the excerpt): show it once.
        in_markdown = {(s, c) for s, c, _, _ in findings}
        audits[post.slug].top = [
            f"{'🔴' if s == 'critical' else '🟡'} {c}: {d}" + (f" (line ~{line})" if line else "")
            for s, c, d, line in findings + [f for f in page_findings if (f[0], f[1]) not in in_markdown]
            if s in ("critical", "important")
        ]

    counts = Counter(f for findings in per_post.values() for f in set(findings))
    threshold = max(5, int(len(posts) * SITE_WIDE_SHARE))
    site_wide = {f for f, n in counts.items() if n >= threshold}
    rank = {"critical": 0, "important": 1, "minor": 2}
    for (severity, check, detail), n in sorted(counts.items(), key=lambda kv: (rank.get(kv[0][0], 3), -kv[1])):
        if (severity, check, detail) in site_wide:
            report.site_wide.append({"severity": severity, "check": check, "detail": detail, "posts": n})
    for slug, audit in audits.items():
        audit.top = [t for t in audit.top if not any(f"{c}: {d}" in t for _, c, d in site_wide)][:4]
        report.posts.append(audit)
    report.posts.sort(key=lambda a: (-a.markdown.get("critical", 0) - a.page.get("critical", 0), -a.points_lost))


def _shown(profile: Profile, path: Path) -> str:
    return str(path.relative_to(profile.root)) if profile.root in path.parents else str(path)


# ------------------------------------------------------------------------------------------- site


def page_url(profile: Profile, site: Path, file: Path) -> str:
    """The public URL a built file is served at."""
    relative = "/" + str(file.relative_to(site)).replace("\\", "/")
    if relative.endswith("/index.html"):
        relative = relative[: -len("index.html")]
    return str(profile.get("blog.url", "")).rstrip("/") + relative


def crawl(profile: Profile, site: Path, offline: bool, report: Report) -> None:
    """Every link of every page; titles and descriptions of the indexable pages."""
    blog = urlparse(str(profile.get("blog.url", "")))
    base = site_base_path(profile)
    internal: dict[str, list[tuple[str, str]]] = defaultdict(list)
    external: dict[str, list[tuple[str, str]]] = defaultdict(list)
    titles: dict[str, list[str]] = defaultdict(list)
    descriptions: dict[str, list[str]] = defaultdict(list)
    pages = sorted(site.rglob("*.html"))
    weighed: list[tuple[Path, str]] = []
    for file in pages:
        url = page_url(profile, site, file)
        markup = file.read_text(encoding="utf-8", errors="replace")
        if re.search(r'http-equiv=["\']refresh', markup[:3000], re.I):
            continue  # a redirect page
        weighed.append((file, url))
        root, _ = seo_check.parse(markup)
        canonical = next((n.get("href") for n in root.find_all("link") if "canonical" in n.get("rel").lower()), "")
        robots = " ".join(n.get("content") for n in root.find_all("meta") if n.get("name").lower() == "robots")
        indexable = "noindex" not in robots.lower() and (
            not canonical or _norm(urlparse(canonical).path) == _norm(urlparse(url).path)
        )
        if indexable:
            title = next((t.text() for t in root.find_all("title")), "").strip()
            if title:
                titles[title].append(url)
            description = next(
                (n.get("content").strip() for n in root.find_all("meta") if n.get("name").lower() == "description"), ""
            )
            if description:
                descriptions[description].append(url)
        for node in root.find_all({"a", "img"}):
            href = (node.get("href") if node.tag == "a" else node.get("src") or node.get("data-src")).strip()
            if not href or href.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
                continue
            absolute = urljoin(url, href)
            target = urlparse(absolute)
            if target.scheme not in ("http", "https"):
                continue
            text = (node.text() if node.tag == "a" else node.get("alt")) or href
            if target.netloc.lower().removeprefix("www.") == blog.netloc.lower().removeprefix("www.") or re.match(
                r"(localhost|127\.0\.0\.1)(:\d+)?$", target.netloc
            ):
                path = target.path[len(base) :] if base and target.path.startswith(base) else target.path
                internal[path or "/"].append((url, text[:60]))
            else:
                external[absolute.split("#")[0]].append((url, text[:60]))

    for path, where in sorted(internal.items()):
        if _site_file(site, path) is None:
            report.broken_links.append(_broken(path, "internal", "no such page in the built site", where))
    counts: Counter = Counter()
    results: dict = {}
    if not offline:
        results = fetch_all(list(external), workers=16, timeout=10)
        for url, result in results.items():
            counts[result.verdict] += 1
            if result.verdict in ("broken", "error"):
                status = f"HTTP {result.status}" if result.status else result.error
                report.broken_links.append(_broken(url, "external", status, external[url]))
    report.links_checked = {
        "pages": len(pages),
        "internal_targets": len(internal),
        "external_targets": len(external),
        "external_results": dict(counts) if not offline else "not fetched (--offline)",
        "to_check_by_hand": sorted(u for u, r in results.items() if r.verdict in ("blocked", "unverified")),
    }
    report.broken_links.sort(key=lambda b: (b.kind != "internal", -len(b.pages)))
    blog_url = str(profile.get("blog.url", "")).rstrip("/")
    heroes = {
        blog_url + post_path(profile, post): str(post.front_matter.get("image") or "").rsplit("/", 1)[-1]
        for post in published_posts(profile)
    }
    width = int(profile.get("illustrations.width") or 0)
    weights = weight.check_site(site, weighed, blog_url, width, seo_check.parse, seo_check.article_region, heroes)
    report.weight = asdict(weights)
    report.duplicate_titles = _duplicates(titles)
    report.duplicate_descriptions = _duplicates(descriptions)
    paginated = sum(
        1 for urls in list(titles.values()) + list(descriptions.values()) if len(urls) > 1 and _only_pagination(urls)
    )
    if paginated:
        report.notes.append(
            f"{paginated} titles or descriptions repeat only on the pages of a paginated list "
            "(/page/2/, /page/3/…): that is normal and not reported."
        )


PAGE_NUMBER = re.compile(r"/page/\d+/?$")


def _only_pagination(urls: list[str]) -> bool:
    """True when the URLs are one list and its numbered pages."""
    bases = {PAGE_NUMBER.sub("/", urlparse(u).path) for u in urls}
    return len(bases) == 1


def _duplicates(groups: dict[str, list[str]]) -> dict[str, list[str]]:
    """The texts shared by pages that are not just the pages of one paginated list."""
    found = {}
    for text, urls in groups.items():
        if len(urls) < 2:
            continue
        distinct = list(dict.fromkeys(PAGE_NUMBER.sub("/", urlparse(u).path) for u in urls))
        if len(distinct) > 1:
            found[text] = [u for u in urls if not PAGE_NUMBER.search(urlparse(u).path)]
    return found


def _broken(target: str, kind: str, status: str, where: list[tuple[str, str]]) -> BrokenLink:
    pages = list(dict.fromkeys(page for page, _ in where))
    texts = list(dict.fromkeys(text for _, text in where))
    return BrokenLink(target, kind, status, pages, texts[:3])


def _norm(path: str) -> str:
    return unquote(path).rstrip("/").removesuffix("/index.html").removesuffix(".html")


def _site_file(site: Path, path: str) -> Path | None:
    relative = unquote(path).lstrip("/")
    for candidate in (site / relative, site / relative / "index.html", site / f"{relative.rstrip('/')}.html"):
        if candidate.is_file():
            return candidate
    return None


# --------------------------------------------------------------------------------- orphans, stale


def site_pages(profile: Profile) -> list[Post]:
    """The site's own pages written in Markdown or HTML at the repository's root (about, start here...)."""
    pages = []
    for path in sorted(list(profile.root.glob("*.md")) + list(profile.root.glob("*.html"))):
        if path.name.lower() in ("readme.md", "changelog.md", "license.md"):
            continue
        page = load_post(path, False)
        if page.front_matter:
            pages.append(page)
    return pages


def find_orphans(profile: Profile, posts: list[Post], report: Report) -> None:
    """Posts that no other post and no root page links to in its text."""
    incoming: Counter = Counter()
    for source in posts + site_pages(profile):
        targets = set()
        for link in post_links(source):
            if link.image:
                continue
            target = link_target(link.url, profile, posts)
            if target.post is not None and target.post is not source:
                targets.add(target.post.slug)
        incoming.update(targets)
    for post in posts:
        if not incoming[post.slug]:
            report.orphans.append({"slug": post.slug, "title": post.title, "file": _shown(profile, post.path)})


def find_stale(profile: Profile, posts: list[Post], months: int, report: Report) -> None:
    """Posts not updated for `months`, with the passages that may have aged, most at risk first."""
    today = date.today()
    language = str(profile.get("blog.language", "en")).split("-")[0].lower()
    for post in posts:
        updated = last_updated(profile, post)
        if updated is None:
            continue
        age = (today.year - updated.year) * 12 + today.month - updated.month
        if age < months:
            continue
        mentions = dated_mentions(post, language, today)
        kinds = Counter(m.kind for m in mentions)
        risk = 2 * kinds["version"] + 2 * kinds["relative time"] + 0.5 * kinds["year"]
        report.stale.append(
            {
                "slug": post.slug,
                "title": post.title,
                "updated": updated.isoformat(),
                "months": age,
                "versions": kinds["version"],
                "time_words": kinds["relative time"],
                "years": kinds["year"],
                "risk": risk,
                "examples": [f"line ~{m.line}: {m.text}" for m in mentions if m.kind != "year"][:3],
            }
        )
    report.stale.sort(key=lambda s: (-s["risk"], -s["months"]))


def read_decay(profile: Profile, report: Report) -> None:
    """The decaying posts of the latest month the kpi skill stored, if any."""
    data = load_kpi(profile)
    if data is None:
        report.notes.append("No monthly KPIs stored: run /montaigne:kpi to see which posts lose traffic.")
        return
    for item in data.get("analysis", {}).get("decay", []):
        report.decaying.append({**item, "month": data.get("month")})


# ------------------------------------------------------------------------------------------ output


def run(profile: Profile, site: Path | None, offline: bool, stale_months: int) -> Report:
    """
    Audit the blog.

    Args:
        profile: The blog's profile
        site: The built site's folder, or None when the site is not built (page checks are skipped)
        offline: Do not fetch external links
        stale_months: Months without an update after which a post is stale

    Returns:
        The report
    """
    report = Report(date.today().isoformat())
    posts = published_posts(profile)
    if site is None:
        report.notes.append(
            "The site is not built: the on-page checks, broken links on the pages and duplicates were skipped. "
            "Build it with JEKYLL_ENV=production bundle exec jekyll build and run the audit again."
        )
    else:
        crawl(profile, site, offline, report)
    audit_posts(profile, posts, site, report)
    find_orphans(profile, posts, report)
    find_stale(profile, posts, stale_months, report)
    read_decay(profile, report)
    return report


def render(report: Report, stale_months: int) -> str:
    """The audit as Markdown."""
    out = [f"# Blog audit — {report.date}", ""]
    posts = report.posts
    critical = sum(1 for p in posts if p.markdown.get("critical") or p.page.get("critical"))
    out += [
        f"{len(posts)} posts · {critical} with critical issues · {len(report.broken_links)} broken links · "
        f"{len(report.duplicate_titles)} duplicate titles · {len(report.duplicate_descriptions)} duplicate "
        f"descriptions · {len(report.orphans)} orphans · {len(report.stale)} stale"
        + (f" · {len(report.decaying)} decaying" if report.decaying else ""),
        "",
    ]
    out += [f"> {n}" for n in report.notes]
    if report.site_wide:
        out += ["", "## Site-wide issues (fix once in the theme or the configuration)", ""]
        out += [
            f"- {_icon(s['severity'])} **{s['check']}**: {s['detail']} — on {s['posts']} posts"
            for s in report.site_wide
        ]
    out += ["", "## Broken links", ""]
    if report.links_checked:
        out.append(
            f"Checked {report.links_checked['pages']} pages: {report.links_checked['internal_targets']} internal and "
            f"{report.links_checked['external_targets']} external targets "
            f"({report.links_checked['external_results']})."
        )
        out.append("")
    to_check = report.links_checked.get("to_check_by_hand") or []
    if to_check:
        out.append(
            f"{len(to_check)} external links could not be verified (the site refuses automated clients, a "
            "timeout, or a certificate this client cannot verify): open them by hand. The JSON report "
            "(--json) lists them under links_checked."
        )
        out.append("")
    for b in report.broken_links:
        where = ", ".join(urlparse(p).path or "/" for p in b.pages[:4]) + (
            f" and {len(b.pages) - 4} more" if len(b.pages) > 4 else ""
        )
        out.append(
            f"- {'🔴' if b.kind == 'internal' else '🟡'} `{b.target}` ({b.status}) — on {len(b.pages)} "
            f"page(s): {where}; text: {' / '.join(b.texts)}"
        )
    if not report.broken_links:
        out.append("None." if report.links_checked else "Not checked.")
    for name, groups in (("titles", report.duplicate_titles), ("meta descriptions", report.duplicate_descriptions)):
        out += ["", f"## Duplicate {name}", ""]
        for text, urls in groups.items():
            out.append(f'- "{text[:100]}" — {", ".join(urlparse(u).path for u in urls)}')
        if not groups:
            out.append("None.")
    out += [
        "",
        "## Posts",
        "",
        "Worst first: critical issues, then the rubric points the measured checks take away.",
        "",
        "| Post | Markdown 🔴/🟡/🔵 | Page 🔴/🟡/🔵 | Points lost | Readability | Main issues |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for p in posts:
        md = f"{p.markdown.get('critical', 0)}/{p.markdown.get('important', 0)}/{p.markdown.get('minor', 0)}"
        page = (
            "—"
            if p.page_error
            else f"{p.page.get('critical', 0)}/{p.page.get('important', 0)}/{p.page.get('minor', 0)}"
        )
        issues = "<br>".join(t.replace("|", "/") for t in p.top) or "—"
        out.append(f"| `{p.slug}` | {md} | {page} | {p.points_lost} | {p.readability or '—'} | {issues} |")
    out += render_weight(report.weight)
    out += [
        "",
        "## Orphan posts",
        "",
        "No other post or page links to them in its text: link them from related posts (internal_links.py, part 2).",
        "",
    ]
    out += [f"- `{o['slug']}` — {o['title']}" for o in report.orphans] or ["None."]
    out += [
        "",
        f"## Stale posts (not updated for {stale_months} months)",
        "",
        "Most at risk first: product versions "
        'and words like "currently" age faster than years. Refresh with `/montaigne:refresh <slug>`.',
        "",
    ]
    for s in report.stale[:25]:
        hint = f" — e.g. {'; '.join(s['examples'])}" if s["examples"] else ""
        out.append(
            f"- `{s['slug']}` — {s['months']} months; {s['versions']} versions, {s['time_words']} time words, "
            f"{s['years']} years{hint}"
        )
    if len(report.stale) > 25:
        out.append(f"- … and {len(report.stale) - 25} more")
    if not report.stale:
        out.append("None.")
    if report.decaying:
        out += ["", f"## Decaying posts (KPIs of {report.decaying[0].get('month')})", ""]
        out += [
            "Posts losing Search Console clicks: refresh them first (/montaigne:refresh <slug>).",
            "",
        ]
        out += [
            f"- `{d.get('slug') or d.get('page')}` — {d.get('clicks')} clicks; {_change(d.get('change_month'))} vs "
            f"the previous month, {_change(d.get('change_year'))} vs the same month last year"
            for d in report.decaying
        ]
    return "\n".join(out)


def render_weight(found: dict, limit: int = 15) -> list[str]:
    """The page weight section: the theme's findings once, the images to make lighter, the heaviest pages."""
    if not found:
        return []
    pages = found.get("pages", [])
    out = ["", "## Page weight", ""]
    if pages:
        sizes = sorted(p["total"] for p in pages)
        out.append(
            f"{len(pages)} pages weighed as files of the build, at first load (lazy images apart): median "
            f"{weight._kb(sizes[len(sizes) // 2])}, heaviest {weight._kb(sizes[-1])}."
            + (f" {found['skipped']} noindex pages left out." if found.get("skipped") else "")
            + " PageSpeed Insights measures the live pages (`/montaigne:kpi`, Step 6)."
        )
    if found.get("site_wide"):
        out += ["", "From the theme (fix once):", ""]
        out += [
            f"- {_icon(s['severity'])} **{s['check']}**: {s['detail']} — on {s['pages']} pages"
            for s in found["site_wide"]
        ]
    images = found.get("images", [])
    if images:
        out += [
            "",
            f"Images to make lighter ({len(images)}), the most bytes served first (weight × pages): each fix helps "
            "every page that shows it.",
            "",
            "| Image | Weight | Size | Pages | What to do |",
            "| --- | --- | --- | --- | --- |",
        ]
        for i in images[:limit]:
            size = f"{i['size'][0]}×{i['size'][1]}" if i.get("size") else "—"
            todo = "<br>".join(f"{_icon(f['severity'])} {f['check']}" for f in i["findings"])
            out.append(f"| {i['path']} | {weight._kb(i['bytes'])} | {size} | {i['pages']} | {todo} |")
        if len(images) > limit:
            out.append(f"| … {len(images) - limit} more (`--json`) | | | | |")
    heavy = _lists_folded([p for p in pages if p["findings"]])[:limit]
    if heavy:
        out += ["", "| Page | At first load | Images | What weighs |", "| --- | --- | --- | --- |"]
        rank = {"important": 0, "minor": 1}
        for p in heavy:
            issues = sorted(p["findings"], key=lambda f: rank.get(f["severity"], 2))
            shown = "<br>".join(
                f"{_icon(f['severity'])} {f['check']}: {f['detail']}".replace("|", "/") for f in issues[:4]
            )
            more = f"<br>… {len(issues) - 4} more" if len(issues) > 4 else ""
            path = urlparse(p["url"]).path or "/"
            if p.get("same_list"):
                path += f" (and {p['same_list']} more pages of {_list_of(path)})"
            out.append(f"| {path} | {weight._kb(p['total'])} | {p['images']} | {shown}{more} |")
    elif pages and not images:
        out += ["", "Nothing to make lighter."]
    return out


PAGINATED = re.compile(r"page/?\d+/?$")


def _list_of(path: str) -> str:
    """The list a page belongs to: /blog/ for /blog/page/3/; the page itself when it is not paginated."""
    return PAGINATED.sub("", path) or "/"


def _lists_folded(pages: list[dict]) -> list[dict]:
    """
    The pages, with the pages of one paginated list (/blog/, /blog/page/2/…) as one row, its heaviest: the same
    template, the same fix.
    """
    rows, by_list = [], {}
    for page in pages:
        path = urlparse(page["url"]).path or "/"
        if not PAGINATED.search(path):
            rows.append(page)
            continue
        key = _list_of(path)
        if key in by_list:
            by_list[key]["same_list"] += 1
        else:
            by_list[key] = {**page, "same_list": 0}
            rows.append(by_list[key])
    return rows


def _change(percent: object) -> str:
    return f"{int(percent):+d}%" if isinstance(percent, (int, float)) else "n/a"


def _icon(severity: object) -> str:
    return {"critical": "🔴", "important": "🟡"}.get(str(severity), "🔵")


def main() -> None:
    args = sys.argv[1:]
    options = {"--site": None, "--stale-months": "24", "--out": None}
    i = 0
    while i < len(args):
        if args[i] in options and i + 1 < len(args):
            options[args[i]] = args[i + 1]
            i += 2
        else:
            i += 1
    profile = load_profile_or_exit()
    site = Path(options["--site"]).resolve() if options["--site"] else profile.root / "_site"
    stale_months = int(options["--stale-months"] or 24)
    report = run(profile, site if site.is_dir() else None, "--offline" in args, stale_months)
    text = (
        json.dumps(asdict(report), indent=2, ensure_ascii=False) if "--json" in args else render(report, stale_months)
    )
    if options["--out"]:
        Path(options["--out"]).write_text(text + "\n", encoding="utf-8")
        print(f"Audit written to {options['--out']}")
    else:
        print(text)


if __name__ == "__main__":
    main()
