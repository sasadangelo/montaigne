---
name: medium-importer
description: Use when the user wants to import an article they published on Medium into the blog — converts the Medium HTML (from the RSS feed or pasted) into a draft in the blog's format, downloads the images, turns links to articles already on the blog into internal links, and adds the draft to the roadmap.
---

# Medium importer — bring a Medium article into the blog

This skill converts one of the author's Medium articles into a draft for the blog. The user
provides the article's content; a script converts it.

## Step 0 — Load the blog profile

Follow `${CLAUDE_PLUGIN_ROOT}/references/profile.md`. The script reads the profile itself:
drafts and images folders, image attributes, categories, series key, roadmap and closing block.
The author's Medium username is `channels.medium.username`.

This version converts to Jekyll drafts: on another platform, stop and tell the user.

## Step 1 — Article details

Ask for what the user has not given:

1. **Title**, exactly as on Medium.
2. **Publication date** (`YYYY-MM-DD`).
3. **Category**: one of the profile's categories.
4. **Series** id, if the article belongs to a series.
5. **Excerpt** (optional: suggest one from the introduction).
6. **Slug** (optional: derived from the title).
7. **Author** front matter value, if the style guide's front matter has an `author` field.

## Step 2 — The article's content

Three ways, best first:

- **A. RSS feed (best):** open `https://medium.com/feed/@<username>`, find the article's
  `<content:encoded>` block and paste its HTML. The feed holds about the 10 most recent articles.
- **B. Page source (older articles):** on the article's page, view the source and copy the HTML
  of the `<article>` element.
- **C. Pasted text:** if the user pastes plain text, rebuild minimal HTML first: blank-line
  separated paragraphs → `<p>`; `#` → `<h3>`, `##` → `<h4>` (Medium's levels); fenced code →
  `<pre><code>` with `<br/>` line breaks; `**bold**` → `<strong>`; `*italic*` → `<em>`; links →
  `<a href>`.

## Step 3 — Run the conversion

Save the HTML to a temporary file (it is often too long for a command-line argument), then:

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/medium-importer/scripts/import_medium.py \
  --html-file <temporary file> \
  --title "<title>" \
  --date "YYYY-MM-DD" \
  --category "<category>" \
  [--slug "<slug>"] [--series "<series id>"] [--excerpt "<excerpt>"] [--author "<author>"]
```

It prints a JSON summary: the draft's path, slug, and the images downloaded.

What the script does:

- downloads every image from Medium's CDN into the images folder (hero `<slug>-hero.*`, inline
  `<slug>-fig-N.*`);
- removes Medium's "originally published in…" footer and tracking pixel;
- turns links to Medium articles whose slug is already in the roadmap into internal links;
- writes the front matter (layout, title, series, date, author, slug, image, excerpt, category);
- appends the blog's closing block, removing the copy at the end of the Medium article if there
  is one.

What it does not do: rewrite the content in the blog's style, or guess the language of code
blocks (Medium drops it). The review skill does both.

## Step 4 — First pass on the draft

Read the draft and fix the obvious problems:

1. Code blocks without a language tag: infer it from the code.
2. Heading levels: top-level sections must be H2.
3. Links to Medium articles that stayed as they were: list them; the user decides whether to
   import those articles too.
4. A missing excerpt: suggest one.

## Step 5 — Add it to the roadmap

Append an entry with `status: draft`, the date as `scheduled`, the slug, and every channel's
`distributed` flag `false` except `medium: true`: the article is already on Medium (see
`${CLAUDE_PLUGIN_ROOT}/references/roadmap.md`).

## Step 6 — Hand over

Tell the user: the draft's path, the images downloaded, the unresolved Medium links, and the
next step: `/montaigne:review <slug>` before publishing.

## Requirements

`uv` runs the script with its dependencies (BeautifulSoup, PyYAML). Paywalled (member-only)
articles cannot be converted unless their HTML is available.
