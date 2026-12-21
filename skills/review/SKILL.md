---
name: review
description: Use when the user wants to review or proofread a blog post draft, fact-check it, check its on-page SEO, or publish it — measures its quality with scripts, checks its claims against the cited sources and its built page against SEO rules, produces a prioritised fix list with line references, applies the fixes the user approves, and publishes the draft.
---

# Review — check a draft and publish it

This skill audits a draft and produces a fix list. It does not rewrite: it diagnoses, offers to
apply the fixes, and publishes the draft when it is ready. Scripts measure what can be measured
(readability, links, lengths, the built page); you judge the rest by reading.

Every script runs from the blog's repository with `uv run`, and takes the slug or the file:

| Script | What it checks |
| --- | --- |
| `${CLAUDE_PLUGIN_ROOT}/skills/review/scripts/score.py` | The Markdown: the rubric's automated checks, with line numbers and score caps |
| `${CLAUDE_PLUGIN_ROOT}/skills/review/scripts/fact_check.py` | The claims against the sources they cite |
| `${CLAUDE_PLUGIN_ROOT}/skills/review/scripts/seo_check.py` | The built page: on-page SEO, broken links, social tags, structured data |

## Step 0 — Load the blog profile

Follow `${CLAUDE_PLUGIN_ROOT}/references/profile.md`: the style guide (and style reference) and
the platform guide are the rules of this review. Also read the scoring rubric in
`${CLAUDE_PLUGIN_ROOT}/skills/review/references/quality-scoring.md`.

## Step 1 — Load the draft

Read `<drafts_dir>/<slug>.md` (or the post in `<posts_dir>`). Text the user pastes gets Step 2a
only: the scripts need the file.

Every post gets Steps 2, 2a, 2c and 2d. Find out where it came from:

- **Imported from Medium** (medium-importer skill): it contains Medium CDN image URLs, or links to
  `medium.com` and Medium publications. Run Step 2b as well.
- **Written for the blog:** no Step 2b.

When the user asks for one part only ("fact-check this post", "check the SEO of …"), run that
step and report it alone.

Do not rely on `distributed.medium` in the roadmap: posts written for the blog get it too once
they are mirrored on Medium.

## Step 2 — Measured checks

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/review/scripts/score.py <slug>
```

It reports readability (with the formula of `blog.language`), sentence and paragraph length,
passive voice, sections without sub-headings, heading levels, the title and excerpt lengths, the
slug, internal links (broken ones included) and external links, bare URLs, generic anchor text,
images (alt text, missing files, formats, weight, lazy loading, the hero's attributes), the
og:image, code blocks without a language, figures without a source, and robots.txt.

Its findings go into the fix list as they are, with their line numbers and severities. Its
"Measured caps" are the most points each rubric item can get: score within them (Step 3). Where
the style guide sets its own limit (for example an excerpt of 150–200 characters), the style
guide wins: say so in the report.

## Step 2a — Checklist (every post)

For each violation note the severity, the line number and the exact fix.

**Front matter**
- [ ] Every field the style guide requires is there, in the style guide's format.
- [ ] `categories` uses only the profile's categories.
- [ ] The series key (`platform.series_key`) is set if the post is part of a series, and the
      series index (`platform.series_index`, when the profile names one) has the series.
- [ ] The hero image path is in `<images_dir>` and the file exists.

**Structure**
- [ ] The post follows the style guide's "Structure" and "Post template" sections: the sections
      it requires are there, at the right heading level, in order.
- [ ] The closing block (`style.closing_block`) appears exactly once, at the end, word for word,
      with its `<placeholders>` filled in for this post.
- [ ] Series posts: the links to the previous and next post that the style guide requires.

**Headings**
- [ ] No heading level skipped; no H1 in the body unless the post template has one.

**Voice and tone**
- [ ] The style guide's voice and tone rules; flag the clearest violations (up to 3 per rule).
- [ ] None of the words and habits the style guide lists to avoid.

**Formatting**
- [ ] Every code block has a language tag, using the tags the style guide prescribes.
- [ ] No bare URLs in the text: links have descriptive text.
- [ ] Internal links use the platform's format (platform guide), not the hard-coded domain.

**Images**
- [ ] Every image has a descriptive alt text.
- [ ] Every image file the post references exists in `<images_dir>`.

**Facts**
- [ ] Numbers, dates and quotes have a source the reader can check: Step 2c.

## Step 2b — Checklist for posts imported from Medium

- [ ] Every code block has a language tag (Medium drops them): infer it from the content.
- [ ] Top-level sections are H2, not H3 (Medium's headings shift by one).
- [ ] Section titles numbered like chapters ("3. The CLI"): consider dropping the number.
- [ ] Links to Medium articles that also exist on the blog point to the blog post instead. List
      the ones that cannot be resolved.
- [ ] Adjacent link fragments merged (`[a](url)[b](url)` → one link).
- [ ] The closing block appears once.
- [ ] No Medium CDN image URL left; the hero is a real image, not a tracking pixel.

## Step 2c — Fact check

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/review/scripts/fact_check.py <slug>
```

It lists the claims a reader could check (figures, dates, quotations, sentences that cite a link),
fetches the sources they cite, saves their text in `<research.dir>/<slug>/sources/`, and shows
the passages of each source closest to the claim, with a suggested verdict. Read the passages
and give the final verdict of every claim:

- **verified:** the source states it as the post does;
- **paraphrased:** the source says it in other words and the post keeps its meaning;
- **not found:** the source does not support it, or says something else;
- **unsourced:** no source is cited.

For a source the script could not read (blocked, unreadable, a PDF it could not parse), fetch it
yourself before giving a verdict. Sources marked "broken" are dead links: report them.

Severity: a claim **not found** in its source is CRITICAL (it is invented data until proven
otherwise); an unsourced figure, date or quote is IMPORTANT, unless it is the author's own
experience (their projects, their numbers): then no source is needed, say so. When the report
shows a "research notes" line for an unsourced claim, propose that source. A paraphrase that
changes a number or a meaning counts as not found.

## Step 2d — On-page SEO

The check reads the post's page as the site builds it, so build the site first, with production
URLs and the drafts (the platform guide's "Building the site for the checks"):

```shell
JEKYLL_ENV=production bundle exec jekyll build --drafts
uv run ${CLAUDE_PLUGIN_ROOT}/skills/review/scripts/seo_check.py <slug> --keyword "<main keyword>"
```

The main keyword is the plan's first key search term; ask the user when there is no plan. If the
site cannot be built here (no Ruby, a build that only runs in CI), say so, skip this step, and
offer to run it on the live page after publication with `--url <post URL>`.

It checks:

- **title:** present; 30–60 characters (over 60 may be cut, over 70 is cut);
- **meta description:** present; 70–160 characters; the same as the excerpt;
- **canonical:** one, absolute, the post's own URL; og:url the same;
- **indexing:** no `noindex`/`nofollow`, robots.txt does not block the page, the sitemap lists it;
- **headings:** exactly one H1 on the page; in the article H2 under H1, H3 under H2, no level
  skipped;
- **links:** internal links reach a page of the site, external links answer, `#anchors` exist,
  nothing points to localhost; redirects and sites that refuse automated clients are listed
  to check by hand;
- **images:** alt text, width and height, `loading="lazy"` everywhere but on the hero, files
  that exist;
- **social tags:** og:title, og:description, og:image (absolute, PNG/JPG/WebP: no SVG), og:url,
  og:type `article`, twitter:card;
- **structured data:** valid JSON-LD, one BlogPosting with headline, image, dates, author and
  publisher; Person, Organization, BreadcrumbList;
- **page:** `lang` matches the blog's language, meta viewport, word count;
- **keyword:** in the title, the H1, the slug, the description, the first 100 words, an H2 and
  an image alt.

A finding that comes from the theme or `_config.yml` (two BlogPosting blocks, no BreadcrumbList,
no viewport) is the same on every post: report it once, as a site fix, not as a fix to the post.

## Step 3 — Report

```
## Review: "<Post Title>"
[Origin: written for the blog / imported from Medium]

### 🔴 CRITICAL (blocks publication)
1. [line ~N] [rule] → [exact fix]

### 🟡 IMPORTANT (degrades quality)
1. [line ~N] [rule] → [exact fix]

### 🔵 MINOR (polish)
1. [line ~N] [rule] → [exact fix]

### ✅ PASSED
- front matter: complete
- ...

### 🔎 Fact check
| # | Line | Claim (short) | Source | Verdict |
|---|---|---|---|---|
| 1 | ~N | ... | domain | ✅ verified / 🟢 paraphrased / ❌ not found / ⚪ unsourced |

### 🌐 On-page SEO
Title N chars · description N chars · canonical ✅ · one H1 ✅ · links: N internal, N external,
N broken · og:image ✅ · JSON-LD ✅ · keyword in title/H1/opening/H2 ✅
(the failed checks are already in the fix list above)

### 📊 Quality score
| Category | Score | Max |
|---|---|---|
| Content Quality | N | 30 |
| SEO Optimization | N | 25 |
| E-E-A-T Signals | N | 15 |
| Technical Elements | N | 15 |
| AI Citation Readiness | N | 15 |
| **Total** | **N** | **100** |

**Rating:** [Exceptional / Strong / Acceptable / Below Standard / Rewrite]

Score every item within its measured cap from `score.py` and `seo_check.py` (when both cap
the same item, the lower cap wins). Items without a cap are judged by reading; "Source fidelity"
follows the fact check.

#### Gaps to fix
Every deducted point as an action, with the rubric's priority; do not repeat issues already
listed above.

### Summary
N/100 — [rating]. X critical, Y important, Z minor.
[ready to publish / needs minor fixes / needs work / major revision needed]
```

Severity:

- 🔴 **CRITICAL:** a required front matter field missing or wrong, no title or no meta
  description, a missing hero image, broken series links, a missing or duplicated closing block,
  Medium CDN URLs left, invented data or a claim its source does not support, a broken internal
  link, a wrong or missing canonical, more than one H1 or a skipped heading level, a page blocked
  from indexing.
- 🟡 **IMPORTANT:** code blocks without a language tag, unresolved Medium links, style-guide
  violations of voice or forbidden words, unsourced figures, broken external links, a title over
  70 or a description over 160 characters, an og:image social sites cannot show.
- 🔵 **MINOR:** alt text, wording, capitalisation, numbered section titles, redirected links,
  lengths just outside the targets.

## Step 4 — Offer to fix

Ask whether to apply the fixes. If yes:

- apply all CRITICAL and IMPORTANT fixes; leave MINOR ones unless the user asks;
- order: language tags → heading levels → links → closing block → front matter → series index;
- a claim not found in its source: correct the claim to what the source says, or ask the user for
  a source; never invent one;
- read the changed parts again, run `score.py` again, and confirm each fix;
- report what was applied and what needs the user (for example a Medium link to a post that is
  not on the blog).

## Step 5 — Publish the draft

When the user wants to publish and no CRITICAL or IMPORTANT issue is left, follow the platform
guide's "Publishing a draft":

1. Move the draft to the posts folder with the platform's file name (for Jekyll
   `<posts_dir>/YYYY-MM-DD-<slug>.md`, the date from the roadmap's `scheduled`, or today).
2. If `channels.medium.enabled` and `channels.medium.mirror` are both true and the post was not
   imported from Medium, add `medium: true` to the front matter: the Medium edition page is built
   for it.
3. Add or update the post's series in the series index, if the profile names one.
4. Links to the new post from older posts: run
   `uv run ${CLAUDE_PLUGIN_ROOT}/skills/writer/scripts/internal_links.py <slug>` and show part 2
   ("Links to this post from older posts"). Add the links the user approves, with small edits in
   the older posts' paragraphs; never rewrite them.
5. Do the extra steps of the style guide's "Publishing" section, if it has any (for example,
   add the post to a page that lists the posts or the books).
6. Set the roadmap entry to `status: published`.
7. Tell the user: where the post is, that it goes live after the site is built and deployed
   (commit and push when they ask), and the next steps: once it is live, a PageSpeed Insights
   test of the page, mobile and desktop
   (`uv run ${CLAUDE_PLUGIN_ROOT}/skills/kpi/scripts/pagespeed.py <slug>`: the API needs the
   public URL, so a draft cannot be tested); `/montaigne:medium-mirror <slug>` when mirroring on
   Medium is on; and `/montaigne:social <slug>`, whose links are tagged for each channel.

## Rules

- Report exact issues: "line ~45: code block without a language tag → add `python`", not "code
  needs tags".
- Use the scripts' numbers: never estimate a readability score, a length or a link count.
- Never fix silently: report first.
- Do not change the substance, only style, structure and compliance.
- For Medium imports, infer code languages from the content; when unsure, flag it as MINOR with
  the likely language.
