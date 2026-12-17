---
name: research
description: Use after the planner and before the writer, when the user wants to search, fetch and compile references, data and competitor gaps for a planned blog post, starting from the user's own links, notes and angle.
---

# Research — references and data for a planned post

This skill grounds a planned post in authoritative sources, current data, and the gaps other
articles leave open. It starts from what the author already knows (their angle, their links,
their notes) and delegates the searching to the `researcher` subagent.

> **Images are out of scope.** The hero image and diagrams are drawn by the illustrator skill
> after the draft exists, so they fit the actual article.

## Step 0 — Load the blog profile

Follow `${CLAUDE_PLUGIN_ROOT}/references/profile.md`. The research bundle goes in
`<research.dir>/<slug>/` (default `.montaigne/research/<slug>/`).

## Step 1 — Check the plan

From the plan (planner skill) take the working title, the `slug`, the audience level, the key
search terms, and the "Author's angle" and "Author's sources" sections. If there is no plan, ask
the user for the title, slug, audience and key terms.

## Step 2 — Collect the author's input

The author's input lives in `<research.dir>/<slug>/seed.md`, a file the author can also write
by hand before running the research. Gather it from:

1. `seed.md`, if it exists;
2. the "Author's angle" and "Author's sources" of the plan;
3. the arguments of the command (for example `/montaigne:research <slug> <links and notes>`) and
   anything the user said about this post in the conversation;
4. if `notes.md` exists from an earlier run, its "Your articles and resources" and "Your notes"
   sections: entries the user added by hand.

If all of these are empty, ask once: *"Do you have links, notes, or first-hand experience to
include? The researcher will start from them. Answer 'no' to let it search on its own."*

Write what you gathered to `seed.md`, keeping what was already there and adding the new entries
without duplicates. Keep the user's words: do not summarise or rephrase them.

```markdown
# Seed: <slug>

## Angle
<what the author wants to say, the thesis, what other articles get wrong>

## Experience
- <first-hand facts, anecdotes, results the author can vouch for>

## Links
- <url> — <why it matters, if the author said>

## Notes
- <constraints, points to make, things to avoid>
```

Leave a section empty when there is nothing for it. When the user answered "no", write the file
with empty sections, so the next run does not ask again.

## Step 3 — Run the researcher

Start the `researcher` subagent with: the topic, the slug, the audience, the key terms, the
blog's language (`blog.language`), and the bundle folder `<research.dir>/<slug>/`. It reads
`seed.md` first, fetches the author's links, searches the web guided by the author's angle,
keeps the 5 most authoritative articles, and writes `notes.md`.

When no subagent can be started, do the same work yourself, following
`${CLAUDE_PLUGIN_ROOT}/agents/researcher.md`.

## Step 4 — Check the bundle

In `<research.dir>/<slug>/`:

- `seed.md` holds the author's input;
- `articles/` holds the author's fetched links (`user_1.txt` …) and the fetched reference
  articles (`article_1.txt` … `article_5.txt`);
- `notes.md` has: the table of the 5 articles (title, URL, takeaway); the author's articles and
  resources; data and statistics with their sources; notes from prior knowledge; the author's
  angle and notes; and the gaps competitors leave open. Every note is 4–5 lines at most.

Check that every link and note of `seed.md` appears in `notes.md`.

## Step 5 — Report

Give the user:

- the path of `notes.md`;
- how the author's input was used: links fetched (and any that could not be), where the
  sources support or contradict the author's claims;
- the 5 articles (titles and URLs);
- the key data found, each with its source;
- an invitation to add more links or notes to `seed.md` (or to `notes.md`) before writing:
  running the research again keeps them;
- the next step: `/montaigne:writer`, which reads the plan and this bundle.

## Rules

- Every number in the notes has a source URL. Never invent statistics.
- Prefer primary sources (papers, official documentation, original announcements) over
  articles that quote them.
- Never drop, rewrite or overwrite the author's input: `seed.md` and the author's sections of
  `notes.md` survive every run.
