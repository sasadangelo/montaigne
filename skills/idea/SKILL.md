---
name: idea
description: Use when the user has a new blog post idea and wants to evaluate it — checks for duplicates, assesses fit with the blog's identity and the author's authority, estimates reader value, and recommends approve, reject or transform.
---

# Idea — evaluate a post idea

Evaluate a post idea before any writing begins. The goal is to protect the author's time: only
ideas that pass become `planned` in the roadmap.

## Step 0 — Load the blog profile

Follow `${CLAUDE_PLUGIN_ROOT}/references/profile.md`. The blog's identity (`blog.description`,
`blog.audience`), the author's background (`author.bio`, `author.expertise`) and the categories
are the yardstick for this evaluation.

## Step 1 — Read the existing corpus

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/calendar/scripts/roadmap.py show
```

Read the roadmap file too, to have every entry's details. If the profile names an
`editorial_plan`, read it for the current priorities.

## Step 2 — Understand the idea

Ask, if it is not already clear from the user's message:

- What is the post about? (one sentence)
- Who is the target reader? (beginner / intermediate / advanced)
- What will the reader be able to do or understand after reading it?

## Step 3 — Check for duplicates

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/idea/scripts/evaluate.py "<idea title or description>"
```

The script compares the idea with every roadmap entry by keyword overlap and flags entries above
35%. Keyword overlap misses synonyms: also look at the roadmap yourself for posts on the same
subject in other words.

## Step 4 — Score the idea

Score five dimensions from 1 to 3:

### 1. Fit with the blog's identity

- **3**: core topic of the blog (its description and categories).
- **2**: adjacent: related, but not a primary focus.
- **1**: off-topic for this blog's readers.

### 2. Uniqueness against existing content

- **3**: no existing post covers it; a clear gap.
- **2**: existing posts touch it, but a different angle, depth or technology justifies a new one.
- **1**: near-duplicate: an existing post already covers it.

### 3. Reader value

- **3**: solves a concrete problem or teaches a skill the reader can apply.
- **2**: interesting and educational, not immediately actionable.
- **1**: a generic overview available everywhere, with no distinct perspective.

### 4. Author authority

Against `author.bio` and `author.expertise`, and what the author has already published:

- **3**: first-hand experience.
- **2**: adjacent expertise; credible with some research.
- **1**: outside the author's experience; high risk of shallow content.

### 5. Series potential

- **3**: fits into or starts a series of 3+ posts.
- **2**: a standalone post or a 2-part post.
- **1**: a one-off with no follow-up.

**Total: up to 15 points.**

## Step 5 — Deliver the verdict

```
## Idea Evaluation: "<title>"

| Dimension              | Score | Notes |
|------------------------|-------|-------|
| Fit with blog identity |  X/3  | ...   |
| Uniqueness             |  X/3  | ...   |
| Reader value           |  X/3  | ...   |
| Author authority       |  X/3  | ...   |
| Series potential       |  X/3  | ...   |
| **TOTAL**              | XX/15 |       |

### Verdict: APPROVE / REJECT / TRANSFORM

**Reason:** [1–3 sentences]
**Suggested angle / transformation:** [for TRANSFORM, or to sharpen an APPROVE]
**Suggested category:** [one of the profile's categories]
**Suggested series:** [existing series id, or a new series name]
**Suggested title:** [working title]
```

Thresholds:

- **12–15 → APPROVE**: add it to the roadmap.
- **8–11 → TRANSFORM**: suggest a sharper angle, then evaluate again.
- **≤7 → REJECT**: explain why, and what would have to change.

## Step 6 — Add it to the roadmap

On APPROVE (or TRANSFORM with the new angle accepted), ask whether to add it now. If yes, append
an entry with `status: idea` as described in `${CLAUDE_PLUGIN_ROOT}/references/roadmap.md`, with
a `distributed` flag set to `false` for every channel in the profile. Show the entry.

## Rules

- Be honest: a low score is more useful than a false positive.
- If a near-duplicate exists, name it and explain the overlap.
- Never add to the roadmap without the user's explicit confirmation.
- The `id` must be unique in the roadmap.
