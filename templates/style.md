# Style Guide — {{BLOG_TITLE}}

The writer, review, planner and social skills follow this guide for every post.
The onboarding skill writes it: from the existing posts when the blog has some,
from the author's answers otherwise. Edit it freely; it is the blog's, not the
plugin's.

## 1. Pillars

The few principles every post respects. Keep 3 to 6.

| Pillar | What it means | How to apply it |
| --- | --- | --- |
| **Problem first** | Every post starts from a problem or question the reader already has. | The first paragraph states the problem; no history or definitions first. |
| **Show, don't claim** | Concepts are demonstrated with examples, data or code. | Every major section has a concrete example. |
| **Clear structure** | Headings form a skeleton a reader can scan. | H2 for sections, H3 for sub-sections; end with a conclusion. |

## 2. Voice

- Person: first person singular ("I") / first person plural ("we") / impersonal.
- Relationship with the reader: e.g. practitioner to practitioner, teacher to beginner.
- Confidence: state facts plainly; no hedging filler.

## 3. Tone

- e.g. technical and precise; warm but focused; analogies before abstractions.
- Words and phrases to avoid: e.g. "basically", "simply", "just", "obviously", corporate jargon.

## 4. Structure

The skeleton of a post, from the first heading to the end:

```
## Introduction
  - The problem, why it matters, who should read on.

## [Body sections]
  - Lead each section with one or two sentences of context.

## Conclusion
  - What the post covered, and what comes next.
```

## 5. Post template

The exact file the writer produces, front matter included. Use the blog's real
markup: placeholders in <angle brackets>.

```markdown
---
layout: post
title: "<Title>"
slug: <slug>
image: /<images_dir>/<slug>-hero.svg
excerpt: "<1–2 sentences, 150–200 characters>"
categories:
  - "<Category>"
---

![<Title>](/<images_dir>/<slug>-hero.svg)

## Introduction

## Conclusion
```

## 6. Front matter

| Field | Required | Rule |
| --- | --- | --- |
| `title` | yes | Title Case, quoted |
| `slug` | yes | kebab-case |
| `image` | yes | hero image path |
| `excerpt` | yes | 1–2 sentences, no markdown |
| `categories` | yes | only values listed in the profile |

## 7. Formatting

- Headings: never skip a level; no H1 in the body when the layout prints the title.
- Lists: `-` bullets; numbered lists only for steps.
- Code: a language tag on every block.
- Links: descriptive text, never a bare URL; internal links in the platform's format.
- Images: descriptive alt text; diagrams as SVG.

## 8. Series

- How a series is declared (front matter key), how parts link to each other,
  and whether part 1 lists the whole series.

## 9. Length

- Typical length in words, and when longer is fine.

## 10. What to avoid

- The habits to remove when reviewing a post.

## 11. Publishing

- Extra steps when a post is published, besides moving it to the posts folder: for example
  adding it to a page that lists the posts or the books. Leave "None" when there are none.
