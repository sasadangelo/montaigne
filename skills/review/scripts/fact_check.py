#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6", "pypdf>=4"]
# ///
"""
fact_check.py — check a post's claims against the sources it cites.

Finds the claims a reader could check: sentences with figures, dates or quotations, and sentences
that cite a link. For each claim it takes the sources the sentence (or its paragraph) links to,
fetches them, and looks in their text for the claim's figures and for the passages closest to the
claim. A claim with no link is "unsourced"; when the post's research bundle has the same figure
with its source, the report proposes that source.

The script suggests a verdict; the review reads the passages and gives the final one:

- verified: the source states the claim (the figures, the quote) as the post does;
- paraphrased: the source says it in other words, and the post keeps its meaning;
- not found: the source does not support the claim, or says something else;
- unsourced: no source is cited for the claim.

Fetched sources are saved as text in <research.dir>/<slug>/sources/, so they can be read in full.
Unreachable sources (broken links, sites that refuse automated clients, pages built by JavaScript)
are listed: check them by hand or with a browser fetch.

Usage:
  uv run fact_check.py <slug or path>
  uv run fact_check.py <slug or path> --json
  uv run fact_check.py <slug or path> --no-save     # do not write the sources to the research bundle
"""

import io
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from montaigne_posts import (  # noqa: E402
    INLINE_LINK,
    Fetched,
    Post,
    blocks,
    fetch_all,
    find_post,
    html_to_text,
    link_target,
    sentences,
    stopwords,
    tokenize,
)
from montaigne_profile import Profile, load_profile_or_exit  # noqa: E402

FIGURE = re.compile(
    r"(?<![\w.])[$€£]?\d+(?:[.,]\d+)*(?:\s?(?:%|percent|per cent|per cento|million|billion|thousand|milioni|"
    r"miliardi|mila|k|m|bn|x))?(?![\w])",
    re.I,
)
QUOTE = re.compile(r"[\"“«]((?:[^\"”»\s]+\s+){7,}[^\"”»]+)[\"”»]")  # eight words or more
MARKDOWN_LINK_IN_TEXT = re.compile(r"\]\((?:\{\{.*?\}\}|\{%.*?%\}|[^)\s])+\)")


@dataclass
class Evidence:
    """What a source says about a claim."""

    url: str
    status: str  # ok, broken, blocked, error, unreadable
    figures_found: list[str] = field(default_factory=list)
    figures_missing: list[str] = field(default_factory=list)
    quote_found: bool | None = None
    overlap: float = 0.0  # share of the claim's words in the best passage
    passages: list[str] = field(default_factory=list)


@dataclass
class Claim:
    """A sentence of the post a reader could check."""

    line: int
    text: str
    figures: list[str]
    quote: str
    sources: list[str]  # URLs cited in the sentence, or else in its paragraph
    sourced_by: str  # sentence, paragraph, none
    suggested: str = ""  # verified, paraphrased, not found, unsourced, unreachable
    evidence: list[Evidence] = field(default_factory=list)
    research_hint: list[str] = field(default_factory=list)  # research notes with the same figures


# ----------------------------------------------------------------------------------------- claims


def external_urls(markdown: str, profile: Profile) -> list[str]:
    """The external URLs linked in a piece of Markdown."""
    urls = []
    for match in INLINE_LINK.finditer(markdown):
        if match.group(1):
            continue
        target = link_target(match.group(3), profile)
        if target.kind == "external":
            urls.append(target.path)
    urls += re.findall(r"href=[\"'](https?://[^\"']+)", markdown)
    return list(dict.fromkeys(urls))


def figures_of(text: str) -> list[str]:
    """The figures of a sentence worth checking: numbers with two digits or more, percentages, amounts."""
    found = []
    for match in FIGURE.finditer(text):
        value = match.group(0).strip()
        digits = re.sub(r"\D", "", value)
        if len(digits) >= 2 or re.search(r"%|percent|million|billion|milioni|miliardi|[$€£]", value, re.I):
            found.append(value)
    return list(dict.fromkeys(found))


def split_markdown_sentences(markdown: str, text: str) -> list[tuple[str, str]]:
    """
    Pair each plain-text sentence of a block with the Markdown it came from, to find its links.

    The Markdown is cut at the same sentence ends as the plain text; when the two do not line up,
    every sentence gets the whole block's Markdown.
    """
    plain = sentences(text)
    marked = sentences(MARKDOWN_LINK_IN_TEXT.sub(lambda m: m.group(0).replace(". ", ". "), markdown))
    if len(marked) != len(plain):
        return [(s, markdown) for s in plain]
    return list(zip(plain, marked))


def find_claims(profile: Profile, post: Post) -> list[Claim]:
    """Every checkable sentence of the post, with the sources it cites."""
    claims = []
    for block in blocks(post):
        if block.kind not in ("paragraph", "item", "quote", "table"):
            continue
        block_sources = external_urls(block.markdown, profile)
        for sentence, markdown in split_markdown_sentences(block.markdown, block.text):
            figures = figures_of(sentence)
            quote = QUOTE.search(sentence)
            sentence_sources = external_urls(markdown, profile) if markdown != block.markdown else []
            if not (figures or quote or sentence_sources):
                continue
            if not (figures or quote) and (len(sentence.split()) < 8 or sentence.rstrip().endswith(":")):
                continue  # a link to read more, not a claim
            sources = sentence_sources or block_sources
            claims.append(
                Claim(
                    line=block.line,
                    text=sentence,
                    figures=figures,
                    quote=quote.group(1) if quote else "",
                    sources=sources,
                    sourced_by="sentence" if sentence_sources else "paragraph" if block_sources else "none",
                )
            )
    return claims


# ---------------------------------------------------------------------------------------- sources


def source_text(result: Fetched) -> tuple[str, str]:
    """
    The readable text of a fetched source.

    Returns:
        The text, and its status: ok, or why there is none (broken, blocked, error, unreadable)
    """
    if result.verdict in ("broken", "blocked", "unverified", "error"):
        return "", result.verdict
    if "pdf" in result.content_type.lower() or result.url.lower().endswith(".pdf"):
        if not result.data:
            return "", "unreadable"
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(result.data))
            text = "\n".join((page.extract_text() or "") for page in reader.pages[:60])
        except Exception:  # pypdf raises many kinds of errors on damaged files
            return "", "unreadable"
        return text, "ok" if len(text.split()) > 50 else "unreadable"
    if "html" in result.content_type.lower() or "<html" in result.body[:2000].lower():
        _, text = html_to_text(result.body)
    else:
        text = result.body
    return text, "ok" if len(text.split()) > 80 else "unreadable"


def figure_variants(figure: str) -> list[str]:
    """Ways a source may write a figure: 7,000 / 7.000 / 7000 / 7 000; 40% / 40 percent."""
    number = re.search(r"\d+(?:[.,]\d+)*", figure)
    if not number:
        return [figure]
    core = number.group(0)
    bare = re.sub(r"[.,](?=\d{3}\b)", "", core)
    variants = {core, bare}
    if len(bare) > 3 and bare.isdigit():
        grouped = f"{int(bare):,}"
        variants |= {grouped, grouped.replace(",", "."), grouped.replace(",", " ")}
        variants |= {grouped.replace(",", "\u00a0"), grouped.replace(",", "\u202f")}  # no-break and thin spaces
    if "," in core and not re.search(r",\d{3}\b", core):
        variants.add(core.replace(",", "."))  # 3,5 → 3.5
    if "." in core and not re.search(r"\.\d{3}\b", core):
        variants.add(core.replace(".", ","))
    return sorted(variants, key=len, reverse=True)


def has_figure(figure: str, text: str) -> bool:
    for variant in figure_variants(figure):
        if re.search(r"(?<![\d.,])" + re.escape(variant) + r"(?![\d])", text):
            return True
    return False


def best_passages(claim_words: set[str], figures: list[str], text: str, skip: set[str]) -> tuple[float, list[str]]:
    """
    The passages of a source closest to a claim: windows of two sentences, by shared words and figures.

    Returns:
        The best window's share of the claim's words, and the two best windows (at most 500 characters each)
    """
    lines = [line.strip() for line in text.split("\n") if len(line.split()) >= 4]
    parts = [s for line in lines for s in sentences(line)]
    if not parts or not claim_words:
        return 0.0, []
    scored = []
    for i in range(len(parts)):
        window = " ".join(parts[i : i + 2])
        shared = claim_words & set(tokenize(window, skip))
        score = len(shared) / len(claim_words) + 0.5 * sum(has_figure(f, window) for f in figures)
        scored.append((score, len(shared) / len(claim_words), window))
    scored.sort(key=lambda s: s[0], reverse=True)
    passages = []
    for _, _, window in scored:
        if all(window[:80] not in p for p in passages):
            passages.append(window[:500] + ("…" if len(window) > 500 else ""))
        if len(passages) == 2:
            break
    return round(scored[0][1], 2), passages


def suggest(claim: Claim) -> str:
    """A first verdict from the evidence; the review confirms or corrects it by reading the passages."""
    if not claim.sources:
        return "unsourced"
    readable = [e for e in claim.evidence if e.status == "ok"]
    if not readable:
        return "unreachable"
    for e in readable:
        figures_ok = not claim.figures or not e.figures_missing
        quote_ok = e.quote_found is not False
        if claim.figures or claim.quote:
            if figures_ok and quote_ok and e.overlap >= 0.25:
                return "verified"
        elif e.overlap >= 0.5:
            return "verified"
    for e in readable:
        # The figures are there but in other words, or the words are there without the figures.
        if (claim.figures and not e.figures_missing) or e.overlap >= 0.35:
            return "paraphrased"
    return "not found"


def research_hints(profile: Profile, post: Post, claim: Claim) -> list[str]:
    """Lines of the research notes that carry the same figures and a URL: a source the post could cite."""
    notes = profile.path_of("research.dir", ".montaigne/research") / post.slug / "notes.md"
    if not claim.figures or not notes.is_file():
        return []
    hints = []
    for line in notes.read_text(encoding="utf-8", errors="replace").splitlines():
        if "http" in line and all(has_figure(f, line) for f in claim.figures):
            hints.append(line.strip()[:300])
    return hints[:3]


def save_sources(folder: Path, results: dict[str, tuple[str, str]]) -> dict[str, str]:
    """Write each readable source to sources/source_N.txt; return the file of each URL."""
    files = {}
    for n, (url, (text, status)) in enumerate(results.items(), start=1):
        if status != "ok":
            continue
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"source_{n}.txt"
        path.write_text(f"URL: {url}\n\n{text}\n", encoding="utf-8")
        files[url] = str(path)
    return files


# ------------------------------------------------------------------------------------------- run


@dataclass
class Report:
    """The fact check of a post."""

    file: str
    claims: list[Claim]
    sources: dict[str, dict[str, str]]  # URL → status, file


def check(profile: Profile, post: Post, save: bool = True) -> Report:
    """
    Find the post's claims, fetch their sources, and gather the evidence.

    Args:
        profile: The blog's profile
        post: The draft or post
        save: Write the sources' text to the research bundle

    Returns:
        The claims with their suggested verdicts and evidence
    """
    language = str(profile.get("blog.language", "en")).split("-")[0].lower()
    skip = stopwords(language)
    claims = find_claims(profile, post)
    urls = [u for c in claims for u in c.sources]
    fetched = fetch_all(urls, read_body=True)
    texts = {url: source_text(result) for url, result in fetched.items()}
    folder = profile.path_of("research.dir", ".montaigne/research") / post.slug / "sources"
    files = save_sources(folder, texts) if save else {}
    for claim in claims:
        words_of_claim = set(tokenize(re.sub(FIGURE, " ", claim.text), skip))
        for url in claim.sources:
            text, status = texts[url]
            evidence = Evidence(url, status)
            if status == "ok":
                evidence.figures_found = [f for f in claim.figures if has_figure(f, text)]
                evidence.figures_missing = [f for f in claim.figures if f not in evidence.figures_found]
                if claim.quote:
                    needle = re.sub(r"\W+", " ", claim.quote.lower()).strip()
                    evidence.quote_found = needle in re.sub(r"\W+", " ", text.lower())
                evidence.overlap, evidence.passages = best_passages(words_of_claim, claim.figures, text, skip)
            claim.evidence.append(evidence)
        claim.suggested = suggest(claim)
        if claim.suggested == "unsourced":
            claim.research_hint = research_hints(profile, post, claim)
    sources = {
        url: {
            "status": texts[url][1],
            "http": str(fetched[url].status or fetched[url].error),
            "file": files.get(url, ""),
        }
        for url in fetched
    }
    shown = post.path.relative_to(profile.root) if profile.root in post.path.parents else post.path
    return Report(str(shown), claims, sources)


def render(report: Report) -> str:
    """The report as Markdown, for the review."""
    icons = {"verified": "✅", "paraphrased": "🟢", "not found": "❌", "unsourced": "⚪", "unreachable": "❔"}
    counts = {k: sum(1 for c in report.claims if c.suggested == k) for k in icons}
    out = [
        f"# Fact check: `{report.file}`",
        "",
        f"{len(report.claims)} claims · " + " · ".join(f"{icons[k]} {k} {v}" for k, v in counts.items() if v),
        "",
    ]
    out += [
        "Suggested verdicts from figures and shared words: read the passages and confirm or correct each one.",
        "Unsourced claims that are the author's own experience need no source; say so.",
        "",
    ]
    for n, c in enumerate(report.claims, start=1):
        out.append(f"## {n}. {icons[c.suggested]} {c.suggested} · line ~{c.line}")
        out.append(f"> {c.text}")
        details = []
        if c.figures:
            details.append(f"figures: {', '.join(c.figures)}")
        if c.quote:
            details.append("quotation")
        if c.sources:
            details.append(f"source cited in the {c.sourced_by}")
        if details:
            out.append("")
            out.append("*" + "; ".join(details) + "*")
        for e in c.evidence:
            out.append("")
            line = f"- {e.url} — {e.status}"
            if e.status == "ok":
                if c.figures:
                    line += f"; figures found: {', '.join(e.figures_found) or 'none'}"
                    if e.figures_missing:
                        line += f"; missing: {', '.join(e.figures_missing)}"
                if e.quote_found is not None:
                    line += f"; quotation {'found' if e.quote_found else 'not found word for word'}"
                line += f"; best passage shares {int(e.overlap * 100)}% of the claim's words"
            out.append(line)
            out += [f"  > {p}" for p in e.passages]
        for hint in c.research_hint:
            out.append(f"- research notes: {hint}")
        out.append("")
    problems = {u: s for u, s in report.sources.items() if s["status"] != "ok"}
    if problems:
        out += ["## Sources that could not be read", "", "| Source | Status | HTTP |", "| --- | --- | --- |"]
        out += [f"| {u} | {s['status']} | {s['http']} |" for u, s in problems.items()]
        out += [
            "",
            "broken, error: the link is dead, replace it. blocked: the site refuses automated clients. "
            "unverified: a timeout or a certificate this client cannot verify. unreadable: the page is built by "
            "JavaScript or is not text. Check blocked, unverified and unreadable sources with a browser fetch.",
        ]
    return "\n".join(out)


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        print("Usage: uv run fact_check.py <slug or path> [--no-save] [--json]", file=sys.stderr)
        sys.exit(1)
    profile = load_profile_or_exit()
    try:
        post = find_post(profile, args[0])
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    report = check(profile, post, save="--no-save" not in sys.argv)
    print(json.dumps(asdict(report), indent=2, ensure_ascii=False) if "--json" in sys.argv else render(report))


if __name__ == "__main__":
    main()
