#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""
evaluate.py — duplicate and similarity check for a blog post idea.

Compares the idea with every entry of the blog's roadmap (its path comes from
.montaigne/profile.yml) and prints the entries sorted by keyword overlap. For a
published entry it also reads the post's tags and categories, so a post about
the same author or book is found even when its title does not name them.

Usage:
  uv run evaluate.py "your idea title or description"
"""

import re
import sys
from pathlib import Path
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from montaigne_profile import load_profile_or_exit  # noqa: E402

# Words to ignore in matching: English always, plus the blog's language (blog.language).
STOPWORDS_EN = {
    "a",
    "an",
    "the",
    "and",
    "or",
    "in",
    "on",
    "to",
    "of",
    "for",
    "with",
    "how",
    "what",
    "why",
    "when",
    "is",
    "are",
    "was",
    "your",
    "my",
    "its",
    "it",
    "be",
    "do",
    "does",
    "by",
    "from",
    "at",
    "up",
    "as",
    "into",
    "getting",
    "started",
    "introduction",
    "guide",
    "tutorial",
    "beginners",
    "step",
    "using",
    "part",
    "vs",
    "build",
    "create",
    "make",
    "use",
}

STOPWORDS_BY_LANGUAGE = {
    "it": {
        "di",
        "del",
        "dello",
        "della",
        "dei",
        "degli",
        "delle",
        "da",
        "dal",
        "dallo",
        "dalla",
        "dai",
        "dagli",
        "dalle",
        "nel",
        "nello",
        "nella",
        "nei",
        "negli",
        "nelle",
        "con",
        "sul",
        "sullo",
        "sulla",
        "sull",
        "sui",
        "sugli",
        "sulle",
        "per",
        "tra",
        "fra",
        "gli",
        "una",
        "uno",
        "che",
        "non",
        "come",
        "perché",
        "cosa",
        "quando",
        "dove",
        "mio",
        "mia",
        "miei",
        "mie",
        "suo",
        "sua",
        "suoi",
        "sue",
        "sono",
        "anche",
        "più",
        "meno",
        "questo",
        "questa",
        "quello",
        "quella",
        "post",
        "articolo",
    },
}

STOPWORDS = set(STOPWORDS_EN)


def tokenize(text: str) -> set[str]:
    words = re.findall(r"[^\W_]+", text.lower())  # letters of any language, and digits
    return {w for w in words if w not in STOPWORDS and len(w) > 2}


def front_matter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}
    try:
        return yaml.safe_load(text.split("---", 2)[1]) or {}
    except yaml.YAMLError:
        return {}


def post_keywords(posts_dir: Path, slug: str) -> str:
    """Tags and categories of the published post with this slug, as text."""
    for path in posts_dir.glob(f"*-{slug}.md"):
        fm = front_matter(path)
        words = []
        for key in ("tags", "categories"):
            value = fm.get(key) or []
            words += [value] if isinstance(value, str) else [str(v) for v in value]
        return " ".join(words)
    return ""


def entry_tokens(entry: dict, posts_dir: Path, idea_words: list[str]) -> set[str]:
    text = " ".join(str(entry.get(key, "") or "") for key in ("title", "id", "category", "series", "notes"))
    if entry.get("status") == "published" and entry.get("slug"):
        text += " " + post_keywords(posts_dir, entry["slug"])
    tokens = tokenize(text)
    # A tag written as one word ("agathachristie") matches two words of the idea in a row.
    for a, b in zip(idea_words, idea_words[1:]):
        if a + b in tokens:
            tokens = (tokens - {a + b}) | {a, b}
    return tokens


def similarity(tokens_a: set, tokens_b: set) -> float:
    if not tokens_a or not tokens_b:
        return 0.0
    intersection = tokens_a & tokens_b
    union = tokens_a | tokens_b
    return len(intersection) / len(union)  # Jaccard


def main():
    if len(sys.argv) < 2:
        print("Usage: uv run evaluate.py '<idea description>'", file=sys.stderr)
        sys.exit(1)

    profile = load_profile_or_exit()
    STOPWORDS.update(STOPWORDS_BY_LANGUAGE.get(str(profile.get("blog.language", "en")), set()))

    idea = " ".join(sys.argv[1:])
    idea_tokens = tokenize(idea)
    idea_words = re.findall(r"[^\W_]+", idea.lower())

    path = profile.roadmap_path
    entries = []
    if path.exists():  # a new blog has nothing to compare with yet
        with open(path, encoding="utf-8") as f:
            entries = yaml.safe_load(f) or []
    posts_dir = profile.path_of("platform.posts_dir", "_posts")

    scores = []
    for e in entries:
        tokens = entry_tokens(e, posts_dir, idea_words)
        score = similarity(idea_tokens, tokens)
        shared = idea_tokens & tokens
        scores.append((score, e, shared))

    scores.sort(key=lambda x: x[0], reverse=True)
    top = [s for s in scores if s[0] > 0.0][:10]

    print(f'\n🔍 Similarity check for: "{idea}"')
    print(f"   Idea keywords: {', '.join(sorted(idea_tokens))}\n")

    if not top or top[0][0] == 0.0:
        print("✅ No similar posts found in the roadmap.")
        return

    print(f"  {'SCORE':>6}  {'STATUS':<10} {'TITLE':<55} {'SHARED KEYWORDS'}")
    print(f"  {'------':>6}  {'-' * 10} {'-' * 55} {'-' * 30}")
    for score, e, shared in top:
        bar = "█" * int(score * 10) + "░" * (10 - int(score * 10))
        shared_str = ", ".join(sorted(shared)[:5])
        title = e.get("title", "")
        title = title if len(title) <= 55 else title[:54] + "…"
        print(f"  {score:>5.0%}  [{bar}]  {e.get('status', ''):<10} {title:<55}  {shared_str}")

    # Highlight high-risk overlaps
    high = [(s, e, sh) for s, e, sh in top if s >= 0.35]
    if high:
        print("\n⚠️  HIGH OVERLAP (≥35%) — review before approving:")
        for score, e, shared in high:
            print(f"   - [{score:.0%}] {e.get('title', '')}  (status: {e.get('status', '')})")
    else:
        print("\n✅ No high-overlap posts detected (all scores < 35%).")


if __name__ == "__main__":
    main()
