---
name: research
description: Use after the planner and before the writer, when the user wants to search, fetch and compile references, data and competitor gaps for a planned blog post.
---

# Research — references and data for a planned post

This skill grounds a planned post in authoritative sources, current data, and the gaps other
articles leave open. It delegates the searching to the `researcher` subagent.

> **Images are out of scope.** The hero image and diagrams are drawn by the illustrator skill
> after the draft exists, so they fit the actual article.

## Step 0 — Load the blog profile

Follow `${CLAUDE_PLUGIN_ROOT}/references/profile.md`. The research bundle goes in
`<research.dir>/<slug>/` (default `.montaigne/research/<slug>/`).

## Step 1 — Check the plan

From the plan (planner skill) take the working title, the `slug`, the audience level, and the
key search terms. If there is no plan, ask the user for these.

## Step 2 — Run the researcher

Start the `researcher` subagent with: the topic, the slug, the audience, the key terms, the
blog's language (`blog.language`), and the bundle folder `<research.dir>/<slug>/`. It searches
the web, keeps the 5 most authoritative articles, saves them, and writes `notes.md`.

When no subagent can be started, do the same work yourself, following
`${CLAUDE_PLUGIN_ROOT}/agents/researcher.md`.

## Step 3 — Check the bundle

In `<research.dir>/<slug>/`:

- `articles/` holds the fetched articles (`article_1.txt` … `article_5.txt`);
- `notes.md` has: the table of the 5 articles (title, URL, takeaway); an empty section for the
  user's own articles; data and statistics with their sources; notes from prior knowledge; an
  empty section for the user's notes; and the gaps competitors leave open. Every note is 4–5
  lines at most.

## Step 4 — Report

Give the user:

- the path of `notes.md`, and an invitation to add their own articles and notes there;
- the 5 articles (titles and URLs);
- the key data found, each with its source;
- the next step: `/montaigne:writer`, which reads the plan and this bundle.

## Rules

- Every number in the notes has a source URL. Never invent statistics.
- Prefer primary sources (papers, official documentation, original announcements) over
  articles that quote them.
