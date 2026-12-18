#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""
internal_links.py — internal links for a new post, both ways.

1. Links from the new post: the published posts closest to it in topic, each with the paragraph of
   the draft where a link fits, an anchor text taken from that paragraph, and the link written in
   the form the blog's posts already use.
2. Links to the new post: the older posts that talk about its topic and do not link to it yet,
   with the paragraph (file and line) where a link would fit.

Closeness is TF-IDF over titles, tags, categories, excerpts, headings and text; posts of the same
series come first. The writer proposes the links; the author chooses. The older posts are changed
only when the new post is published, so their links never point to a page that does not exist.

Usage:
  uv run internal_links.py <slug or path>
  uv run internal_links.py <slug or path> --limit 8 --json
"""

import json
import math
import sys
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from montaigne_posts import (  # noqa: E402
    Block,
    Post,
    blocks,
    find_post,
    link_target,
    post_links,
    post_path,
    published_posts,
    stopwords,
    tokenize,
    words,
)
from montaigne_profile import Profile, load_profile_or_exit  # noqa: E402

MIN_SIMILARITY = 0.06


@dataclass
class Suggestion:
    """A link to add."""

    post: str  # title of the post the link points to (part 1) or is added to (part 2)
    similarity: float
    same_series: bool
    file: str = ""  # the file to change
    line: int = 0  # the paragraph's line in that file
    paragraph: str = ""  # the paragraph, shortened
    anchor: str = ""  # suggested anchor text, found in the paragraph
    markup: str = ""  # the link as the blog writes it
    already_linked: bool = False
    shared_terms: list[str] = field(default_factory=list)


@dataclass
class Report:
    """Both directions of links for a post."""

    file: str
    title: str
    link_form: str
    outgoing: list[Suggestion]
    incoming: list[Suggestion]


# ---------------------------------------------------------------------------------------- vectors


class Index:
    """TF-IDF vectors of the posts, from their title, tags, categories, excerpt, headings and text."""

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


# ----------------------------------------------------------------------------------------- places


def anchor_in(paragraph: Block, target_terms: dict[str, float], skip: set[str]) -> str:
    """
    The words of a paragraph that best name the target post: two to six words in a row, starting and ending
    on a meaningful word, with as many of the target's terms as possible.

    Returns:
        The anchor text, as written in the paragraph, or "" when nothing fits
    """
    text_words = words(paragraph.text)
    lowered = [w.lower() for w in text_words]
    best, best_score = "", 0.0
    for size in range(2, 7):
        for i in range(len(text_words) - size + 1):
            span = lowered[i : i + size]
            if span[0] in skip or span[-1] in skip or len(span[0]) < 3 or len(span[-1]) < 3:
                continue
            singles = [w for w in span if w in target_terms]
            pairs = [f"{a} {b}" for a, b in zip(span, span[1:]) if f"{a} {b}" in target_terms]
            if not pairs and len(set(singles)) < 2:
                continue
            score = sum(target_terms[w] for w in set(singles) | set(pairs)) - 0.5 * size
            if score > best_score:
                best, best_score = " ".join(text_words[i : i + size]), score
    return best


def best_paragraph(post: Post, target_terms: dict[str, float], skip: set[str]) -> tuple[Block | None, list[str]]:
    """
    The paragraph of a post that talks most about the target's distinctive terms, and the terms it shares.

    A paragraph qualifies with a shared two-word phrase, or two shared terms; otherwise there is no good place.
    """
    best, best_shared, best_score = None, [], 0.0
    for block in blocks(post):
        if block.kind not in ("paragraph", "item"):
            continue
        tokens = tokenize(block.text, skip)
        terms = set(tokens) | {f"{a} {b}" for a, b in zip(tokens, tokens[1:])}
        shared = sorted(terms & set(target_terms), key=lambda t: target_terms[t], reverse=True)
        if not any(" " in t for t in shared) and len(shared) < 2:
            continue
        score = sum(target_terms[t] for t in shared)
        if score > best_score:
            best, best_shared, best_score = block, shared, score
    return best, best_shared


def places_in(post: Post, terms: dict[str, float], skip: set[str]) -> list[tuple[float, Block, str, list[str]]]:
    """Every paragraph of a post where a link to the terms' post fits, with an anchor: best first."""
    found = []
    for block in blocks(post):
        if block.kind not in ("paragraph", "item"):
            continue
        tokens = tokenize(block.text, skip)
        shared = sorted(
            (set(tokens) | {f"{a} {b}" for a, b in zip(tokens, tokens[1:])}) & set(terms),
            key=lambda t: terms[t],
            reverse=True,
        )
        if not any(" " in t for t in shared) and len(shared) < 2:
            continue
        anchor = anchor_in(block, terms, skip)
        if anchor:
            found.append((sum(terms[t] for t in shared), block, anchor, shared))
    return sorted(found, key=lambda f: f[0], reverse=True)


def link_form(profile: Profile, posts: list[Post]) -> str:
    """How the blog's posts write internal links: post_url, baseurl, relative_url, absolute or path."""
    forms: Counter = Counter()
    for post in posts[-30:]:
        for link in post_links(post):
            if link.image:
                continue
            url = link.url.strip()
            if "post_url" in url:
                forms["post_url"] += 1
            elif "relative_url" in url:
                forms["relative_url"] += 1
            elif "site.baseurl" in url:
                forms["baseurl"] += 1
            elif link_target(url, profile).kind == "internal":
                forms["absolute" if url.startswith("http") else "path"] += 1
    return forms.most_common(1)[0][0] if forms else "post_url"


def markup(profile: Profile, form: str, post: Post, anchor: str) -> str:
    """A Markdown link to a post, in the blog's form."""
    path = post_path(profile, post)
    target = {
        "post_url": f"{{{{ site.baseurl }}}}{{% post_url {post.file_stem} %}}" if post.published else "",
        "relative_url": f'{{{{ "{path}" | relative_url }}}}',
        "baseurl": f"{{{{ site.baseurl }}}}{path}",
        "absolute": str(profile.get("blog.url", "")).rstrip("/") + path,
        "path": path,
    }.get(form) or f"{{{{ site.baseurl }}}}{path}"
    return f"[{anchor or post.title}]({target})"


def links_to(profile: Profile, source: Post, target: Post, posts: list[Post]) -> bool:
    """Whether a post already links to another."""
    path = post_path(profile, target)
    for link in post_links(source):
        if link.image:
            continue
        found = link_target(link.url, profile, posts)
        if found.post is target or found.post is not None and found.post.slug == target.slug:
            return True
        if found.kind == "internal" and found.path.rstrip("/") == path.rstrip("/"):
            return True
    return False


# ------------------------------------------------------------------------------------------- run


def suggest(profile: Profile, post: Post, limit: int) -> Report:
    """
    Suggest the links from a post to the blog's posts, and from the blog's posts to it.

    Args:
        profile: The blog's profile
        post: The new post (a draft, usually)
        limit: Suggestions in each direction at most

    Returns:
        Both lists, closest posts first
    """
    language = str(profile.get("blog.language", "en")).split("-")[0].lower()
    skip = stopwords(language)
    others = [p for p in published_posts(profile) if p.slug != post.slug]
    index = Index(others + [post], skip)
    series_key = str(profile.get("platform.series_key") or "")
    series = post.front_matter.get(series_key) if series_key else None
    form = link_form(profile, others)
    ranked = []
    for other in others:
        same = bool(series) and other.front_matter.get(series_key) == series
        ranked.append((index.similarity(post, other), same, other))
    ranked.sort(key=lambda r: r[0], reverse=True)
    root = profile.root

    def shown(path: Path) -> str:
        return str(path.relative_to(root)) if root in path.parents else str(path)

    # Each anchor text goes to one post: the one it names best. Title words weigh double.
    candidates = []
    for score, same, other in ranked[: limit * 2]:
        if score < MIN_SIMILARITY:
            break
        terms = index.distinctive(other)
        for term in index.terms_of(other.title):
            if term in terms:
                terms[term] *= 2
        linked = links_to(profile, post, other, others)
        candidates.append((score, same, other, linked, places_in(post, terms, skip)))
    # An anchor that best names a post the draft already links to stays with it.
    used = {c[4][0][2].lower() for c in candidates if c[3] and c[4]}
    outgoing = []
    for score, same, other, linked, places in sorted(candidates, key=lambda c: -(c[4][0][0] if c[4] else 0)):
        place = None if linked else next((pl for pl in places if pl[2].lower() not in used), None)
        if place:
            used.add(place[2].lower())
        _, paragraph, anchor, shared = place or (0, None, "", [])
        outgoing.append(
            Suggestion(
                post=other.title,
                similarity=round(score, 3),
                same_series=same,
                file=shown(post.path),
                line=paragraph.line if paragraph else 0,
                paragraph=_short(paragraph.text) if paragraph else "",
                anchor=anchor,
                markup=markup(profile, form, other, anchor),
                already_linked=linked,
                shared_terms=shared[:6],
            )
        )
    outgoing = sorted(outgoing, key=lambda o: -o.similarity)[:limit]

    incoming = []
    new_terms = index.distinctive(post)
    for score, same, other in ranked:
        if len(incoming) >= limit or score < MIN_SIMILARITY:
            continue
        if links_to(profile, other, post, others):
            continue
        paragraph, shared = best_paragraph(other, new_terms, skip)
        if paragraph is None or not shared:
            continue
        anchor = anchor_in(paragraph, new_terms, skip)
        incoming.append(
            Suggestion(
                post=other.title,
                similarity=round(score, 3),
                same_series=same,
                file=shown(other.path),
                line=paragraph.line,
                paragraph=_short(paragraph.text),
                anchor=anchor,
                markup=markup(profile, "baseurl" if form == "post_url" and not post.published else form, post, anchor),
                shared_terms=shared[:6],
            )
        )
    return Report(shown(post.path), post.title, form, outgoing, incoming)


def _short(text: str, size: int = 220) -> str:
    return text if len(text) <= size else text[: size - 1].rsplit(" ", 1)[0] + "…"


def render(report: Report) -> str:
    """The suggestions as Markdown."""
    out = [
        f'# Internal links: "{report.title}"',
        "",
        f"File: `{report.file}` · the blog's posts link with " f"`{report.link_form}`",
        "",
    ]
    out += [
        "## 1. Links from this post",
        "",
        "The closest published posts. Add the links where they help the reader, "
        "3 to 10 in all; a post already linked is marked.",
        "",
    ]
    for n, s in enumerate(report.outgoing, start=1):
        flags = (" · same series" if s.same_series else "") + (" · already linked" if s.already_linked else "")
        out.append(f"{n}. **{s.post}** ({s.similarity:.2f}{flags})")
        if s.already_linked:
            continue
        if s.line:
            out.append(f'   - where: line ~{s.line}: "{s.paragraph}"')
        else:
            out.append("   - where: no paragraph names its topic yet: link it from a new sentence, or skip it")
        out.append(f"   - link: `{s.markup}`")
        if s.shared_terms:
            out.append(f"   - shared: {', '.join(s.shared_terms)}")
    if not report.outgoing:
        out.append("No published post is close enough.")
    out += [
        "",
        "## 2. Links to this post from older posts",
        "",
        "Older posts on the same topic that do not link here "
        "yet. Add these links when the post is published, so they never point to a missing page.",
        "",
    ]
    for n, s in enumerate(report.incoming, start=1):
        flags = " · same series" if s.same_series else ""
        out.append(f"{n}. **{s.post}** ({s.similarity:.2f}{flags})")
        out.append(f'   - where: `{s.file}` line ~{s.line}: "{s.paragraph}"')
        out.append(f"   - link: `{s.markup}`")
        if s.shared_terms:
            out.append(f"   - shared: {', '.join(s.shared_terms)}")
    if not report.incoming:
        out.append("No older post talks about this topic without linking here already.")
    return "\n".join(out)


def main() -> None:
    args = sys.argv[1:]
    limit = 8
    if "--limit" in args:
        i = args.index("--limit")
        limit = int(args[i + 1])
        del args[i : i + 2]
    positional = [a for a in args if not a.startswith("--")]
    if len(positional) != 1:
        print("Usage: uv run internal_links.py <slug or path> [--limit N] [--json]", file=sys.stderr)
        sys.exit(1)
    profile = load_profile_or_exit()
    try:
        post = find_post(profile, positional[0])
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    report = suggest(profile, post, limit)
    print(json.dumps(asdict(report), indent=2, ensure_ascii=False) if "--json" in args else render(report))


if __name__ == "__main__":
    main()
