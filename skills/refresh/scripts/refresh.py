#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""
refresh.py — what may need updating in a published post.

Gathers in one report what the refresh skill works from:

- the post's age: published, last updated (platform.modified_key, default last_modified_at);
- passages that may have aged: versions, years, words such as "currently" or "the latest";
- links: broken, redirected (to update to the final address), and those to check by hand;
- internal links to add: related posts the post does not link to yet (newer ones first), and
  related posts that could link to it;
- search, when the kpi skill has stored months: clicks month by month, the queries the page
  appears for, and which of them the title and the excerpt do not answer;
- the excerpt, with its length.

The script changes nothing: the skill proposes each change and the author decides.

Usage:
  uv run refresh.py <slug or path>
  uv run refresh.py <slug or path> --offline --json
"""

import json
import sys
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "writer" / "scripts"))
import internal_links  # noqa: E402
from montaigne_posts import (  # noqa: E402
    built_page,
    dated_mentions,
    fetch_all,
    find_post,
    kpi_months,
    last_updated,
    link_target,
    page_key,
    post_key,
    post_links,
    published_posts,
    stopwords,
    tokenize,
)
from montaigne_profile import Profile, load_profile_or_exit  # noqa: E402

EXCERPT_RANGE = (70, 160)


@dataclass
class LinkIssue:
    line: int
    url: str
    text: str
    verdict: str  # broken, error, redirected, blocked, unverified, missing (internal)
    detail: str = ""


@dataclass
class NewLink:
    direction: str  # from this post / to this post
    post: str
    slug: str
    published: str
    newer: bool  # published after this post was last updated
    file: str
    line: int
    anchor: str
    markup: str
    paragraph: str


@dataclass
class Report:
    file: str
    title: str
    slug: str
    published: str
    updated: str
    modified_key: str
    months_old: int
    dated: list[dict] = field(default_factory=list)
    links: list[LinkIssue] = field(default_factory=list)
    links_checked: int = 0
    new_links: list[NewLink] = field(default_factory=list)
    excerpt: str = ""
    excerpt_length: int = 0
    clicks_by_month: list[dict] = field(default_factory=list)
    queries: list[dict] = field(default_factory=list)
    unanswered_queries: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def check_links(profile: Profile, post, posts, offline: bool, report: Report) -> None:
    """Broken and redirected links of the post, internal and external."""
    site_built = (profile.root / "_site").is_dir()
    external = {}
    for link in post_links(post):
        target = link_target(link.url, profile, posts)
        if target.kind == "internal":
            report.links_checked += 1
            if target.post is None and site_built and built_page(profile, target.path) is None:
                report.links.append(LinkIssue(link.line, link.url, link.text, "missing", "no such page in _site"))
        elif target.kind == "external":
            external.setdefault(target.path, link)
    if not site_built:
        report.notes.append("The site is not built: internal links to pages other than posts were not checked.")
    if offline or not external:
        if offline:
            report.notes.append("Offline: external links were not checked.")
        return
    results = fetch_all(list(external), workers=16, timeout=10)
    report.links_checked += len(external)
    for url, link in external.items():
        result = results[url]
        verdict = result.verdict
        if verdict == "ok":
            continue
        detail = {
            "redirected": f"now at {result.final_url}",
            "broken": f"HTTP {result.status}",
            "blocked": f"HTTP {result.status}: the site refuses automated clients, open it by hand",
        }.get(verdict, result.error)
        report.links.append(LinkIssue(link.line, url, link.text, verdict, detail))
    order = {"missing": 0, "broken": 1, "error": 2, "redirected": 3, "unverified": 4, "blocked": 5}
    report.links.sort(key=lambda i: (order.get(i.verdict, 9), i.line))


def find_new_links(profile: Profile, post, posts, updated: date, report: Report) -> None:
    """Internal links the post could gain, both ways, from internal_links.py."""
    suggestions = internal_links.suggest(profile, post, 6)
    by_title = {p.title: p for p in posts}
    for direction, items in (("from this post", suggestions.outgoing), ("to this post", suggestions.incoming)):
        for s in items:
            if s.already_linked or not s.line:
                continue
            other = by_title.get(s.post)
            published = other.date if other and other.date else None
            report.new_links.append(
                NewLink(
                    direction=direction,
                    post=s.post,
                    slug=other.slug if other else "",
                    published=published.isoformat() if published else "",
                    newer=bool(published and published > updated),
                    file=s.file,
                    line=s.line,
                    anchor=s.anchor,
                    markup=s.markup,
                    paragraph=s.paragraph,
                )
            )
    report.new_links.sort(key=lambda n: (n.direction != "from this post", not n.newer))


def read_search(profile: Profile, post, report: Report) -> None:
    """Clicks month by month and the latest month's queries, from the stored KPIs."""
    files = kpi_months(profile)
    if not files:
        report.notes.append("No monthly KPIs stored: run /montaigne:kpi to see the queries this post appears for.")
        return
    key = post_key(profile, post)
    latest = {}
    for path in files[-13:]:
        data = json.loads(path.read_text(encoding="utf-8"))
        pages = {page_key(r["page"]): r for r in data.get("search_console", {}).get("pages", [])}
        row = pages.get(key, {})
        report.clicks_by_month.append(
            {
                "month": path.stem,
                "clicks": row.get("clicks", 0),
                "impressions": row.get("impressions", 0),
                "position": row.get("position"),
            }
        )
        latest = data
    rows = [r for r in latest.get("search_console", {}).get("page_queries", []) if page_key(r["page"]) == key]
    rows.sort(key=lambda r: -r["impressions"])
    report.queries = [{k: r[k] for k in ("query", "clicks", "impressions", "ctr", "position")} for r in rows[:15]]
    language = str(profile.get("blog.language", "en")).split("-")[0].lower()
    skip = stopwords(language)
    shown = set(tokenize(f"{post.title} {post.front_matter.get('description') or ''} {report.excerpt}", skip))
    for r in rows[:10]:
        terms = set(tokenize(r["query"], skip))
        if terms and not terms <= shown:
            report.unanswered_queries.append(r["query"])


def build(profile: Profile, target: str, offline: bool) -> Report:
    """
    The refresh report of a published post.

    Args:
        profile: The blog's profile
        target: The post's slug or path
        offline: Do not fetch external links

    Returns:
        The report
    """
    post = find_post(profile, target)
    posts = published_posts(profile)
    today = date.today()
    published = post.date or today
    updated = last_updated(profile, post) or published
    language = str(profile.get("blog.language", "en")).split("-")[0].lower()
    root = profile.root
    excerpt = str(post.front_matter.get("description") or post.front_matter.get("excerpt") or "").strip()
    report = Report(
        file=str(post.path.relative_to(root)) if root in post.path.parents else str(post.path),
        title=post.title,
        slug=post.slug,
        published=published.isoformat(),
        updated=updated.isoformat(),
        modified_key=str(profile.get("platform.modified_key") or "last_modified_at"),
        months_old=(today.year - updated.year) * 12 + today.month - updated.month,
        excerpt=excerpt,
        excerpt_length=len(excerpt),
    )
    if not post.published:
        report.notes.append("This is a draft: refresh is for published posts; the review checks drafts.")
    report.dated = [asdict(d) for d in dated_mentions(post, language, today)]
    check_links(profile, post, posts, offline, report)
    find_new_links(profile, post, posts, updated, report)
    read_search(profile, post, report)
    return report


def render(r: Report) -> str:
    out = [
        f"# Refresh: {r.title}",
        "",
        f"`{r.file}` · published {r.published} · last updated {r.updated} ({r.months_old} months ago) · "
        f"date field `{r.modified_key}`",
        "",
    ]
    out += [f"> {n}" for n in r.notes] + ([""] if r.notes else [])

    if r.clicks_by_month:
        out += ["## Search", "", "| Month | Clicks | Impressions | Position |", "| --- | --- | --- | --- |"]
        out += [
            f"| {m['month']} | {m['clicks']} | {m['impressions']} | {m['position'] if m['position'] else '—'} |"
            for m in r.clicks_by_month
        ]
        if r.queries:
            out += ["", "Queries of the latest month (clicks / impressions / position):", ""]
            out += [
                f'- "{q["query"]}" — {q["clicks"]} / {q["impressions"]} / {q["position"]}'
                + (" · not in the title or the excerpt" if q["query"] in r.unanswered_queries else "")
                for q in r.queries
            ]
        out.append("")

    out += ["## Passages that may have aged", ""]
    out += [f"- line {d['line']} ({d['kind']}): **{d['text']}** — {d['context']}" for d in r.dated] or ["None found."]

    out += ["", f"## Links ({r.links_checked} checked)", ""]
    out += [f"- line {i.line} · {i.verdict}: `{i.url}` ({i.text}) — {i.detail}" for i in r.links] or [
        "No broken or redirected link."
    ]

    out += ["", "## Internal links to add", ""]
    for n in r.new_links:
        newer = " · published after the last update" if n.newer else ""
        where = f"in `{n.file}` line {n.line}"
        if n.direction == "from this post":
            out.append(f'- to **{n.post}**{newer}: {where}, anchor "{n.anchor}" → `{n.markup}`')
        else:
            out.append(f'- from **{n.post}** to this post: {where}, anchor "{n.anchor}" → `{n.markup}`')
    if not r.new_links:
        out.append("None.")

    low, high = EXCERPT_RANGE
    state = "missing" if not r.excerpt else ("ok" if low <= r.excerpt_length <= high else f"outside {low}–{high}")
    out += ["", "## Excerpt", "", f"{r.excerpt_length} characters ({state}): {r.excerpt or '—'}"]
    if r.unanswered_queries:
        out.append(f"Queries it does not answer: {', '.join(r.unanswered_queries[:5])}")
    return "\n".join(out) + "\n"


def main() -> None:
    args = sys.argv[1:]
    positional = [a for a in args if not a.startswith("--")]
    if len(positional) != 1:
        print("Usage: uv run refresh.py <slug or path> [--offline] [--json]", file=sys.stderr)
        sys.exit(1)
    profile = load_profile_or_exit()
    try:
        report = build(profile, positional[0], "--offline" in args)
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(asdict(report), indent=2, ensure_ascii=False) if "--json" in args else render(report))


if __name__ == "__main__":
    main()
