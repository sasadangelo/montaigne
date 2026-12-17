---
name: review
description: Use when the user wants to review or proofread a blog post draft, or publish it — checks it against the blog's style guide and the platform's rules, scores its quality, produces a prioritised fix list with line references, applies the fixes the user approves, and moves the draft to the published posts.
---

# Review — check a draft and publish it

This skill audits a draft and produces a fix list. It does not rewrite: it diagnoses, offers to
apply the fixes, and publishes the draft when it is ready.

## Step 0 — Load the blog profile

Follow `${CLAUDE_PLUGIN_ROOT}/references/profile.md`: the style guide (and style reference) and
the platform guide are the rules of this review. Also read the scoring rubric in
`${CLAUDE_PLUGIN_ROOT}/skills/review/references/quality-scoring.md`.

## Step 1 — Load the draft

Read `<drafts_dir>/<slug>.md` (or the post in `<posts_dir>`), or use the text the user pastes.

Find out where it came from:

- **Imported from Medium** (medium-importer skill): it contains Medium CDN image URLs, or links to
  `medium.com` and Medium publications. Run Step 2b as well.
- **Written for the blog:** Step 2a only.

Do not rely on `distributed.medium` in the roadmap: posts written for the blog get it too once
they are mirrored on Medium.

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
- [ ] Numbers, dates and quotes have a source the reader can check.

## Step 2b — Checklist for posts imported from Medium

- [ ] Every code block has a language tag (Medium drops them): infer it from the content.
- [ ] Top-level sections are H2, not H3 (Medium's headings shift by one).
- [ ] Section titles numbered like chapters ("3. The CLI"): consider dropping the number.
- [ ] Links to Medium articles that also exist on the blog point to the blog post instead. List
      the ones that cannot be resolved.
- [ ] Adjacent link fragments merged (`[a](url)[b](url)` → one link).
- [ ] The closing block appears once.
- [ ] No Medium CDN image URL left; the hero is a real image, not a tracking pixel.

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

#### Gaps to fix
Every deducted point as an action, with the rubric's priority; do not repeat issues already
listed above.

### Summary
N/100 — [rating]. X critical, Y important, Z minor.
[ready to publish / needs minor fixes / needs work / major revision needed]
```

Severity:

- 🔴 **CRITICAL:** a required front matter field missing or wrong, a missing hero image, broken
  series links, a missing or duplicated closing block, Medium CDN URLs left, invented data.
- 🟡 **IMPORTANT:** code blocks without a language tag, wrong heading levels, unresolved Medium
  links, style-guide violations of voice or forbidden words.
- 🔵 **MINOR:** alt text, wording, capitalisation, numbered section titles.

## Step 4 — Offer to fix

Ask whether to apply the fixes. If yes:

- apply all CRITICAL and IMPORTANT fixes; leave MINOR ones unless the user asks;
- order: language tags → heading levels → links → closing block → front matter → series index;
- read the changed parts again and confirm each fix;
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
4. Do the extra steps of the style guide's "Publishing" section, if it has any (for example,
   add the post to a page that lists the posts or the books).
5. Set the roadmap entry to `status: published`.
6. Tell the user: where the post is, that it goes live after the site is built and deployed
   (commit and push when they ask), and the next steps: `/montaigne:medium-mirror <slug>` when
   mirroring on Medium is on, and `/montaigne:social <slug>`.

## Rules

- Report exact issues: "line ~45: code block without a language tag → add `python`", not "code
  needs tags".
- Never fix silently: report first.
- Do not change the substance, only style, structure and compliance.
- For Medium imports, infer code languages from the content; when unsure, flag it as MINOR with
  the likely language.
