---
name: style
description: Use when writing, reviewing, editing, translating or adapting a post for the blog and its style must be applied, when the user asks what the blog's style is, or when the user wants to create, update or refine the blog's style guide from its posts.
---

# Style — the blog's style guide

Every blog has its own voice. Montaigne keeps it in the blog's repository, not in the plugin:

- `.montaigne/style.md`: the rules (voice, tone, structure, post template, front matter,
  formatting, series, length, what to avoid);
- `.montaigne/style-reference.md` (optional): annotated excerpts from the blog's own posts,
  the ground truth when a rule is unclear.

The onboarding skill writes both. This skill applies them, and keeps them up to date.

## Step 0 — Load the blog profile

Follow `${CLAUDE_PLUGIN_ROOT}/references/profile.md` and read `style.guide` and `style.reference`.

## Mode A — Apply the style

When a post is written, edited, translated or adapted:

1. Apply every rule of the style guide.
2. When a rule is unclear, follow the examples in the style reference; when the guide is silent,
   follow the blog's most recent posts.
3. When reviewing, list the deviations as a numbered list grouped by the style guide's sections.
4. When writing a new post, produce the complete front matter and body in one pass, from the
   guide's post template.

## Mode B — Explain the style

When the user asks what the blog's style is, summarise the guide in a few lines per section, with
one example from the style reference where it helps.

## Mode C — Update the style guide

When the user wants to change a rule, or to refresh the guide from the posts:

1. **One rule:** change it in `style.md` with a targeted edit and confirm.
2. **Refresh from the posts:** read the 10 most recent posts, compare them with the guide, and
   list what changed (for example, posts no longer have an H1, or a new closing block). Propose
   the edits; apply them when the user agrees. If the closing block changed, update
   `style.closing_block` in the profile too.
3. **New excerpts:** when a recent post shows a rule well, propose adding it to the style
   reference with a line on why it works.

## Rules

- The style guide belongs to the blog: change it only when the user asks or agrees.
- Describe what the blog's posts do, not generic writing advice.
