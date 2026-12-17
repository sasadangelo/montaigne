---
name: illustrator
description: Use when the user wants the hero image or inline diagrams for a blog post — draws native SVG illustrations (architecture, sequence and data-flow diagrams, component schemes, comparisons, timelines) sized for the blog's column and embeds them in the post.
---

# Illustrator — SVG hero images and diagrams

This skill draws clean, standalone SVG files for a post: the hero image and the inline diagrams.

Why SVG drawn by hand rather than generated images:

- **Exact labels:** every name, number and arrow matches the article; no garbled text.
- **No services:** no API keys, rate limits or costs.
- **Light and sharp:** a few KB, crisp on every screen.
- **Consistent:** one visual language across the blog.

## Step 0 — Load the blog profile

Follow `${CLAUDE_PLUGIN_ROOT}/references/profile.md`. From the profile take
`illustrations.width` (the column width, default 760), `illustrations.hero_height` (default
400), `illustrations.palette`, `illustrations.hero`, and `platform.images_dir`. Draw the hero
only when `illustrations.hero` is `svg`: with `photo` the author provides it, with `none` there
is none, and this skill draws the inline diagrams only. If the blog already has SVG
illustrations, open two or three recent ones and keep their look: they are the reference.

## Design system

### Size

- Width: `W` = `illustrations.width`. Every SVG has `viewBox="0 0 W H"`, `width="W"`, `height="H"`.
- Hero image: `H` = `illustrations.hero_height`.
- Diagrams: `H` from about half of `W` to about two thirds, as the content needs.

### Fonts

- Text: `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif`
- Code and paths: `ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace`
- Sizes: title 15–16px bold, section 13–14px bold, labels 11–12px, badges 10–11px.

### Colours

When `illustrations.palette` is a list of colours, the first is the primary accent and the
others follow in order. With `default`, use:

| Token | Hex | Use |
| --- | --- | --- |
| Background | `#ffffff` | canvas |
| Surface | `#f7f8fa` | panels and cards |
| Border | `#e5e7eb` / `#d1d5db` | box borders, dividers |
| Primary | `#2563eb` | main layers, active nodes |
| Secondary | `#6d28d9` | services, transformations |
| Tertiary | `#0d9488` | gateways, incoming requests |
| Success | `#059669` | OK states |
| Warning | `#d97706` | cautions |
| Error | `#dc2626` | failures, rejected requests |
| Text | `#1f2328` | titles, labels |
| Muted text | `#57606a` | notes, subtitles |

### Diagram types

1. Layered architectures and component stacks.
2. Request/response and sequence flows.
3. Domain models and entity relationships.
4. Data pipelines and concurrency schemes.
5. Infrastructure and network topologies.
6. Comparisons and timelines.

## Workflow

### Step 1 — Analyse the post

1. Read the post (in the drafts or posts folder).
2. Find what needs a picture: the core idea for the hero, and each concept the writer marked
   with an image line or that the reader would otherwise have to imagine.
3. Name the files: hero `<slug>-hero.svg`; diagrams `<slug>-<concept>.svg`.

### Step 2 — Draw the SVG

Write each file to `<images_dir>/<name>.svg`. Checklist:

- [ ] Root element with `xmlns="http://www.w3.org/2000/svg"`, `viewBox`, `width`, `height`.
- [ ] A background `<rect>` covering the whole canvas (no transparent background: link previews
      and dark themes show it badly).
- [ ] Rounded boxes (`rx="6"` to `rx="8"`), arrows from `<marker>`s defined in `<defs>`.
- [ ] Text aligned with `text-anchor`; nothing overlaps or leaves the canvas.
- [ ] Every label is real content from the post.

### Step 3 — Check the rendering

If `rsvg-convert` is available, render each SVG to a PNG in a temporary folder and look at it:
fix overlaps, cut text and wrong arrows before embedding.

### Step 4 — Embed in the post

Use the platform guide's image markup and the attributes the blog's posts use
(`platform.image_attributes` in the profile):

- **Hero:** set the front matter `image:` to `/<images_dir>/<slug>-hero.svg` and put the image
  line where the style guide's post template has it.
- **Diagrams:** an image line with a descriptive alt text where the concept is explained; a
  one-line italic caption under it if the blog's posts use captions.

## Rules

- Alt text describes what the image shows, not "diagram" or "image".
- One idea per diagram: split a crowded diagram in two.
- Do not draw decoration without information.
