---
name: planner
description: Use when a blog post idea has been approved and the user wants to plan it — produces a complete outline, series placement, front matter, estimated length, and image brief before writing begins.
---

# Planner — turn an approved idea into a plan

This skill turns an approved idea into a detailed plan. No prose is written here, only
structure: the plan is the blueprint for the writer skill.

## Step 0 — Load the blog profile

Follow `${CLAUDE_PLUGIN_ROOT}/references/profile.md`, including the style guide: the plan's
outline and front matter follow its "Structure", "Post template" and "Front matter" sections.

## Step 1 — Gather inputs

1. Find the idea in the roadmap by `id` or `title`.
2. If the profile names an `editorial_plan`, read it for the series context and priorities
   before asking anything.
3. Ask for what is still missing:
   - target audience level: beginner / intermediate / advanced;
   - standalone or part of a series (existing or new);
   - a companion code repository, data set or example, if the post needs one;
   - the scheduled publication date;
   - the author's angle: what they want to say that other articles do not, and the first-hand
     experience behind it (projects, results, mistakes);
   - sources the author already has in mind: links, documentation, books, their own earlier
     posts.

   The angle and sources are optional: if the author has none, write "—" and go on. The
   research skill starts from them.

## Step 2 — Series context

If the post belongs to a series:

1. List the series' other entries in the roadmap.
2. Place this post in the sequence.
3. Note what the previous post covered and what the next will cover, for the introduction and
   conclusion bridges.
4. If the profile names a `platform.series_index`, check it for the series: note whether the new
   post must be added to an existing entry or a new entry created at publication.

## Step 3 — The plan

```
## Post Plan: "<Working Title>"

### Metadata
| Field            | Value                               |
|------------------|-------------------------------------|
| id               | kebab-case-id                       |
| slug             | same as id                          |
| category         | one of the profile's categories     |
| series           | series id, or — standalone          |
| audience         | beginner / intermediate / advanced  |
| scheduled        | YYYY-MM-DD                          |
| estimated length | ~N words / ~N min read              |

### Hero image brief
[What the hero image shows, and the concept it visualises]

### Excerpt (SEO)
[Following the style guide's rule for the excerpt]

### Series placement
Previous: [title + slug, or —]
This post: [title]
Next: [title + slug, or — (TBD)]

### Author's angle
[The author's thesis and first-hand experience, in their words, or —]

### Author's sources
- [links, documentation or books the author named, or —]

### Opening hook
[The problem or scenario that opens the post, in 1–2 sentences]

### Outline
[The style guide's structure with real section titles: no placeholders such as
"Section about X". Under each section: key points, and the example, table, code or
diagram it needs.]

### Key terms to define
- term: one-line definition

### Examples needed
- [ ] what each example demonstrates

### External links to include
- [resource](url): why it is referenced
```

## Step 4 — Front matter

Write the front matter block ready to paste, with exactly the fields of the style guide's
"Front matter" section and the post template (including the series key named in
`platform.series_key`, when the post is in a series).

## Step 5 — Update the roadmap

Set the entry's `status: planned`, its `scheduled:` and its `slug:`, with targeted edits (see
`${CLAUDE_PLUGIN_ROOT}/references/roadmap.md`). Confirm the change.

## Step 6 — Hand off

End the plan with the next steps:

> **Pipeline:** research → writer → illustrator → review
>
> **Next step:** `/montaigne:research` to collect references and data for the post, then
> `/montaigne:writer` to draft it.

If the post starts or joins a series with a series index, add a reminder that the index must be
updated when the post is published.

## Rules

- The outline must be concrete: real section titles and points.
- Length estimate: about 200 words per major section, plus about 300 for each significant
  walkthrough or code example; follow the style guide's length rule when it has one.
- The excerpt must read on its own, without context.
- Never invent front matter fields beyond the style guide's.
