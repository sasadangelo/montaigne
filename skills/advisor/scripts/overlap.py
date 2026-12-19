#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""
overlap.py — pairs of published posts on the same topic, which may compete in search.

The idea skill checks a new idea against the roadmap; this script checks the posts already
published against each other. A pair is a candidate when the two posts are close in topic (TF-IDF
over titles, tags, excerpts, headings and text) and each is among the other's closest posts. When
the kpi skill has stored a month of Search Console data, the queries both pages appear for are the
evidence that they compete (cannibalization).

For every pair it proposes one action, for the advisor and the author to confirm by reading both:

- merge: the posts say the same thing; fold the weaker into the stronger and redirect its URL;
- set apart: they share a topic but can serve different searches; give each its own angle and keyword;
- link: they complement each other; make sure each links to the other.

Usage:
  uv run overlap.py
  uv run overlap.py --min 0.1 --limit 20 --json
"""

import json
import sys
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from montaigne_posts import (  # noqa: E402
    Post,
    TopicIndex,
    blocks,
    last_updated,
    link_target,
    load_kpi,
    page_key,
    post_key,
    post_links,
    published_posts,
    stopwords,
    words,
)
from montaigne_profile import Profile, load_profile_or_exit  # noqa: E402

MIN_SIMILARITY = 0.12  # below this, two posts of the same blog rarely share more than a field
SET_APART = 0.15  # close enough to share searches
MERGE = 0.2  # close enough to say the same thing
NEIGHBOURS = 3  # a pair counts when one post is among the other's closest
MIN_IMPRESSIONS = 10  # a query both pages appear for, with at least these impressions each
SAME_TITLE = 0.5  # share of the shorter title's words the other title uses: they target the same search
# Words of a title that say what kind of post it is, not what it is about.
GENERIC = {
    "beginners", "beginner", "guide", "tutorial", "step", "introduction", "intro", "basics", "practice",
    "practical", "complete", "definitive", "ultimate", "part", "first", "getting", "started", "explained",
    "understanding", "building", "build", "create", "using", "use", "work", "works", "real", "modern",
}  # fmt: skip


@dataclass
class Side:
    """One post of a pair."""

    slug: str
    title: str
    file: str
    published: str
    updated: str
    words: int
    links_to_other: bool
    clicks: int | None = None
    impressions: int | None = None
    own_terms: list[str] = field(default_factory=list)


@dataclass
class SharedQuery:
    """A Search Console query both pages appear for."""

    query: str
    a_clicks: int
    a_impressions: int
    a_position: float
    b_clicks: int
    b_impressions: int
    b_position: float


@dataclass
class Pair:
    """Two posts on the same topic, and what to do about them."""

    similarity: float
    a: Side
    b: Side
    same_series: bool
    shared_terms: list[str]
    title_overlap: float
    queries: list[SharedQuery]
    action: str
    why: str
    keep: str = ""  # for a merge: the slug of the post to keep


@dataclass
class Report:
    """The overlapping pairs."""

    posts: int
    kpi_month: str
    pairs: list[Pair]
    already_linked: int = 0  # close pairs that link each other already: nothing to do


# ------------------------------------------------------------------------------------------ pairs


def _links_to(profile: Profile, source: Post, target: Post, posts: list[Post]) -> bool:
    return any(link_target(link.url, profile, posts).post is target for link in post_links(source) if not link.image)


def _word_count(post: Post) -> int:
    return len(words(" ".join(b.text for b in blocks(post))))


def _queries_by_page(kpi: dict | None) -> dict[str, dict[str, dict]]:
    """Search Console rows of the month, page by page, query by query."""
    found: dict[str, dict[str, dict]] = {}
    for row in (kpi or {}).get("search_console", {}).get("page_queries", []):
        found.setdefault(page_key(row["page"]), {})[row["query"]] = row
    return found


def _page_totals(kpi: dict | None) -> dict[str, dict]:
    return {page_key(r["page"]): r for r in (kpi or {}).get("search_console", {}).get("pages", [])}


def _decide(pair: Pair) -> None:
    """The action for a pair: merge, set apart or link, and why."""
    missing = [s.slug for s in (pair.a, pair.b) if not s.links_to_other]
    link_note = (
        f" {' and '.join(missing)} {'does' if len(missing) == 1 else 'do'} not link to the other." if missing else ""
    )
    competing = [q for q in pair.queries if min(q.a_impressions, q.b_impressions) >= MIN_IMPRESSIONS]
    same_search = pair.similarity >= SET_APART and pair.title_overlap >= SAME_TITLE
    if pair.same_series and (competing or same_search or pair.similarity >= MERGE):
        # Parts of a series are planned apart: never merge them, but each needs its own search.
        pair.action = "set apart"
        if competing:
            evidence = f'both appear in search for "{competing[0].query}"'
        elif same_search:
            evidence = "their titles aim at the same words"
        else:
            evidence = "they cover close ground"
        pair.why = (
            f"Parts of the same series, but {evidence}: give each its own angle and keyword in the title "
            f"and the excerpt (the terms only one of them uses are listed).{link_note}"
        )
        return
    if pair.same_series:
        pair.action = "link"
        pair.why = "Parts of the same series." + link_note
        return
    if pair.similarity >= MERGE or (competing and pair.similarity >= SET_APART):
        pair.action = "merge"
        pair.keep = _stronger(pair)
        evidence = (
            f"both appear in search for {len(competing)} {'query' if len(competing) == 1 else 'queries'} "
            f'(e.g. "{competing[0].query}")'
            if competing
            else "their titles, headings and text cover the same ground"
        )
        pair.why = (
            f"They compete: {evidence}. Keep `{pair.keep}`, fold what only the other says into it, "
            f"and redirect the other's URL to it.{link_note}"
        )
    elif pair.similarity >= SET_APART or competing:
        pair.action = "set apart"
        evidence = f'both appear in search for "{competing[0].query}"' if competing else "they share a topic"
        pair.why = (
            f"They can serve different searches, but {evidence}: give each its own angle and keyword "
            f"(the terms only one of them uses are listed), and say in each what the other covers.{link_note}"
        )
    else:
        pair.action = "link"
        pair.why = "They complement each other." + (link_note or " They already link to each other.")


def _title_words(index: TopicIndex, post: Post) -> set[str]:
    return {t for t in index.terms_of(post.title) if " " not in t and t not in GENERIC}


def _title_overlap(a: set[str], b: set[str], rare: set[str]) -> float:
    """
    The share of the shorter title's rare words that the other title uses too.

    Only words found in few of the blog's titles count: "docker" in a Docker blog says nothing.
    """
    a, b = a & rare, b & rare
    if not a or not b:
        return 0.0
    return round(len(a & b) / min(len(a), len(b)), 2)


def _stronger(pair: Pair) -> str:
    """The post to keep in a merge: more clicks when known, else more words, else the newer."""
    a, b = pair.a, pair.b
    if a.clicks is not None and b.clicks is not None and a.clicks != b.clicks:
        return a.slug if a.clicks > b.clicks else b.slug
    if abs(a.words - b.words) > 0.2 * max(a.words, b.words):
        return a.slug if a.words > b.words else b.slug
    return a.slug if a.updated >= b.updated else b.slug


def find_pairs(profile: Profile, minimum: float = MIN_SIMILARITY) -> Report:
    """
    The pairs of published posts on the same topic.

    Args:
        profile: The blog's profile
        minimum: The lowest topic similarity a pair needs

    Returns:
        The pairs, closest first
    """
    posts = published_posts(profile)
    language = str(profile.get("blog.language", "en")).split("-")[0].lower()
    index = TopicIndex(posts, stopwords(language))
    kpi = load_kpi(profile)
    queries = _queries_by_page(kpi)
    totals = _page_totals(kpi)
    series_key = str(profile.get("platform.series_key") or "")
    root = profile.root

    closest: dict[str, set[str]] = {}
    scores: dict[tuple[str, str], float] = {}
    for a in posts:
        ranked = sorted(((index.similarity(a, b), b.slug) for b in posts if b is not a), reverse=True)
        closest[a.slug] = {slug for _, slug in ranked[:NEIGHBOURS]}
        for score, slug in ranked:
            scores[tuple(sorted((a.slug, slug)))] = score
    by_slug = {p.slug: p for p in posts}
    title_words = {p.slug: _title_words(index, p) for p in posts}
    in_titles = Counter(w for ws in title_words.values() for w in ws)
    rare = {w for w, n in in_titles.items() if n <= max(3, 0.03 * len(posts))}

    def side(post: Post, other: Post) -> Side:
        key = post_key(profile, post)
        updated = last_updated(profile, post) or post.date or date.min
        own = [t for t in index.key_terms(post, 20) if t not in set(index.key_terms(other, 40))][:6]
        return Side(
            slug=post.slug,
            title=post.title,
            file=str(post.path.relative_to(root)) if root in post.path.parents else str(post.path),
            published=(post.date or date.min).isoformat(),
            updated=updated.isoformat(),
            words=_word_count(post),
            links_to_other=_links_to(profile, post, other, posts),
            clicks=totals[key]["clicks"] if key in totals else None,
            impressions=totals[key]["impressions"] if key in totals else None,
            own_terms=own,
        )

    pairs, linked = [], 0
    for (slug_a, slug_b), score in scores.items():
        a, b = by_slug[slug_a], by_slug[slug_b]
        shared = sorted(
            set(queries.get(post_key(profile, a), {})) & set(queries.get(post_key(profile, b), {})),
        )
        neighbours = slug_b in closest[slug_a] or slug_a in closest[slug_b]
        if not ((score >= minimum and neighbours) or (shared and score >= minimum / 2)):
            continue
        qa, qb = queries.get(post_key(profile, a), {}), queries.get(post_key(profile, b), {})
        shared_queries = sorted(
            (
                SharedQuery(
                    q,
                    int(qa[q]["clicks"]),
                    int(qa[q]["impressions"]),
                    round(float(qa[q]["position"]), 1),
                    int(qb[q]["clicks"]),
                    int(qb[q]["impressions"]),
                    round(float(qb[q]["position"]), 1),
                )
                for q in shared
            ),
            key=lambda q: -(q.a_impressions + q.b_impressions),
        )
        terms_a, terms_b = index.key_terms(a, 30), set(index.key_terms(b, 30))
        series = a.front_matter.get(series_key) if series_key else None
        pair = Pair(
            similarity=round(score, 3),
            a=side(a, b),
            b=side(b, a),
            same_series=bool(series) and b.front_matter.get(series_key) == series,
            shared_terms=[t for t in terms_a if t in terms_b][:10],
            title_overlap=_title_overlap(title_words[a.slug], title_words[b.slug], rare),
            queries=shared_queries[:10],
            action="",
            why="",
        )
        _decide(pair)
        if pair.action == "link" and pair.a.links_to_other and pair.b.links_to_other:
            linked += 1  # nothing to do
            continue
        pairs.append(pair)
    order = {"merge": 0, "set apart": 1, "link": 2}
    pairs.sort(key=lambda p: (order[p.action], -p.similarity))
    return Report(len(posts), str((kpi or {}).get("month", "")), pairs, linked)


# ----------------------------------------------------------------------------------------- output


def render(report: Report, limit: int) -> str:
    out = [f"# Overlapping posts — {report.posts} posts", ""]
    if not report.kpi_month:
        out += [
            "> No Search Console data stored: the pairs come from the text alone. Run /montaigne:kpi to see "
            "which pairs really appear for the same searches.",
            "",
        ]
    else:
        out += [f"> Search queries from {report.kpi_month}.", ""]
    if report.already_linked:
        out += [f"{report.already_linked} more pairs of close posts link each other already: nothing to do.", ""]
    if not report.pairs:
        return "\n".join(out + ["No two posts overlap."])
    for action, heading in (("merge", "Merge"), ("set apart", "Set apart"), ("link", "Link")):
        group = [p for p in report.pairs if p.action == action]
        if not group:
            continue
        out += [f"## {heading} ({len(group)})", ""]
        for p in group[:limit]:
            out.append(f"### {p.a.title} ↔ {p.b.title}")
            out.append("")
            out.append(
                f"Similarity {p.similarity}, titles {int(p.title_overlap * 100)}% alike"
                + (" · same series" if p.same_series else "")
                + f". {p.why}"
            )
            out.append("")
            for s in (p.a, p.b):
                traffic = f", {s.clicks} clicks / {s.impressions} impressions" if s.clicks is not None else ""
                link = "links to the other" if s.links_to_other else "no link to the other"
                own = f"; only here: {', '.join(s.own_terms)}" if s.own_terms and p.action == "set apart" else ""
                out.append(
                    f"- `{s.slug}` ({s.file}) — published {s.published}, updated {s.updated}, {s.words} words"
                    f"{traffic}; {link}{own}"
                )
            out.append(f"- Shared terms: {', '.join(p.shared_terms) or '—'}")
            if p.queries:
                out.append("- Queries both appear for (clicks / impressions / position):")
                for q in p.queries[:5]:
                    out.append(
                        f'  - "{q.query}": {q.a_clicks}/{q.a_impressions}/{q.a_position} vs '
                        f"{q.b_clicks}/{q.b_impressions}/{q.b_position}"
                    )
            out.append("")
        if len(group) > limit:
            out += [f"… and {len(group) - limit} more (--limit to see them).", ""]
    return "\n".join(out).rstrip() + "\n"


def main() -> None:
    args = sys.argv[1:]
    minimum, limit = MIN_SIMILARITY, 15
    for flag in ("--min", "--limit"):
        if flag in args:
            i = args.index(flag)
            value = args[i + 1]
            del args[i : i + 2]
            if flag == "--min":
                minimum = float(value)
            else:
                limit = int(value)
    if [a for a in args if a != "--json"]:
        print("Usage: uv run overlap.py [--min 0.12] [--limit 15] [--json]", file=sys.stderr)
        sys.exit(1)
    report = find_pairs(load_profile_or_exit(), minimum)
    print(json.dumps(asdict(report), indent=2, ensure_ascii=False) if "--json" in args else render(report, limit))


if __name__ == "__main__":
    main()
