---
name: refresh
description: Use when the user wants to update or refresh a published blog post — outdated facts and versions, broken or redirected links, new internal links to posts written since, a better excerpt for the queries it appears for — keeping the author's voice and updating the modified date only for real changes. Also when the audit or the KPIs name a stale or decaying post.
---

# Refresh — bring a published post up to date

A published post ages: versions move on, links break, newer posts on the same subject go
unlinked, and the searches it appears for drift away from its title. This skill finds what
aged, proposes each change, and applies the ones the author approves. It updates, it does not
rewrite: the post keeps its structure, its argument and the author's voice.

Every script runs from the blog's repository with `uv run` and takes the slug or the file.

## Step 0 — Load the blog profile

Follow `${CLAUDE_PLUGIN_ROOT}/references/profile.md`. The style guide is the voice to keep; the
platform guide says how links are written and where the modified date goes.

## Step 1 — Pick the post

The user names it, or asks which post to refresh. Then suggest from the latest audit or KPIs:
decaying posts first (they lose clicks now), then stale posts with the most aged passages:

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/advisor/scripts/audit.py --offline
```

## Step 2 — Gather what aged

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/refresh/scripts/refresh.py <slug>
uv run ${CLAUDE_PLUGIN_ROOT}/skills/review/scripts/score.py <slug>
uv run ${CLAUDE_PLUGIN_ROOT}/skills/review/scripts/fact_check.py <slug>
```

`refresh.py` (add `--offline` to skip the external links) reports:

- the post's age: published, last updated, and the front matter field of the modified date;
- **passages that may have aged**: versions in the text and in code, years from the post's own
  time ("in 2023"), and words such as "currently", "the latest", "oggi";
- **links**: broken, redirected (to update to the final address), and those to open by hand;
- **internal links to add**: related posts it does not link to (those published after its last
  update first), and related posts that could link to it;
- **search**, when the kpi skill has stored months: clicks month by month, the queries the page
  appears for, and those the title and the excerpt do not answer;
- the **excerpt**, with its length.

`score.py` gives the measured checks of the rubric; `fact_check.py` checks the claims against
the sources they cite (a source that moved or changed shows up there).

Read the whole post next. The scripts find candidates; you decide what really aged.

## Step 3 — Research what changed

For each candidate, find the current fact in a primary source: the project's release notes or
documentation for a version, the official statistics for a figure, the vendor's page for a
product. Search the web when needed. Record the source; a change without one is not proposed.

- A version: is it still current or supported? Does the post's code still run with the current
  one (renamed options, removed APIs, a new install command)? Is the step still the way to do it?
- A figure or a "currently" claim: what does the source say today?
- A dead link: find the page's new address, an archived copy (web.archive.org) of a page that
  is gone, or a better source for the same claim.
- A year: is the sentence still true? "The best languages to learn in 2023" may become a
  current list, or stay a dated piece: ask the author which.

Leave alone what is history ("Python was created in 1991"), what the author lived ("in 2006 I
started a blog") and what is still true.

## Step 4 — Propose the changes

Present one table, by kind, every row with its line and its source:

```
## Refresh plan — <title>

| # | Line | Kind | Now | Proposed | Source |
|---|---|---|---|---|---|
| 1 | 42 | version | Python 3.8 | Python 3.13 | python.org/downloads |
| 2 | 88 | broken link | github.com/x/old | github.com/x/new | (redirect found) |
| 3 | 120 | internal link | — | [pytest]({{ site.baseurl }}/…/) | internal_links |
| 4 | 1 | excerpt | … | … | queries: "…" |
```

Then say which changes are real (see Step 6) and therefore move the modified date.

For a new excerpt, keep it 70–160 characters, in the author's voice, and answer the main query
the page appears for. For a title, propose a change only when the KPIs show queries the title
misses, and never change the slug: the URL must stay the same.

## Step 5 — Apply what the author approves

Edit only the approved rows. Rules:

- **Keep the voice.** Write the new sentence the way the author wrote the old one: same person,
  same tone, same length. Change the fact, not the prose around it.
- **Keep the structure.** No new sections unless the author asks; a paragraph that no longer
  holds may become a short note ("Update: since version X, …") if the author prefers to keep the
  original text visible.
- **Code**: update a snippet only when you know the new form works; say what you could not test.
- **Links** in the form the blog's posts use (see the platform guide); external links to the
  primary source.
- **Links from other posts** (the "to this post" suggestions) change other files: list them and
  apply them only on approval, like the rest.

## Step 6 — The modified date

The field is `platform.modified_key` in the profile (default `last_modified_at`; a dotted name
such as `sitemap.lastmod` is a nested field). Set it to today **only for a real change**, one
that changes what the reader learns:

- real: an updated fact, figure or version; code that changed; a section added or rewritten; a
  claim corrected;
- not real: a broken link fixed or redirected, an internal link added, a typo, formatting, a new
  excerpt or title alone.

Search engines and readers read the date as "this content was reviewed": moving it for a link
fix misleads them. Never change `date` (it is in the URL of many blogs).

## Step 7 — Check and close

Run `score.py <slug>` again and, after a production build, `seo_check.py <slug>`; report what
changed. Then suggest the next step: commit and push (the author's call), the posts that should
link to this one, and, if the post had decayed, to compare its clicks in next month's KPIs.

## Rules

- Never apply a change the author has not approved.
- Every changed fact has a source; say when you could not verify one.
- The post stays the author's: update, do not rewrite.
- The slug and the URL never change.
