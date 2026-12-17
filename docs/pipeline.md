# The post pipeline

The lifecycle of a blog post with Montaigne, from the idea to the channels that promote it: what
each step does, what it reads and what it writes. For the setup and the files Montaigne keeps in
your repository, see the [user guide](guide.md).

Paths in `<>` come from your profile (`.montaigne/profile.yml`): for a Jekyll blog with the
defaults, `<drafts_dir>` is `_drafts`, `<posts_dir>` is `_posts`, `<images_dir>` is
`assets/img`, `<roadmap>` is `_data/roadmap.yml`, `<research.dir>` is `.montaigne/research`.

## Overview

```
idea → planner → research → writer → illustrator → review → publish → medium-mirror → social
```

| Step | Command | Output | Roadmap status |
| --- | --- | --- | --- |
| 1 | `/montaigne:idea <topic>` | Approve / transform / reject, with a score | `idea` |
| 2 | `/montaigne:planner <topic>` | Outline, front matter, series placement, hero brief | `planned` |
| 3 | `/montaigne:research <topic> [links, notes]` | Your links fetched, 5 reference articles, `notes.md` in `<research.dir>/<slug>/` | — |
| 4 | `/montaigne:writer <topic>` | `<drafts_dir>/<slug>.md` | `draft` |
| 5 | `/montaigne:illustrator <slug>` | `<slug>-hero.svg` and `<slug>-<concept>.svg` in `<images_dir>` | — |
| 6 | `/montaigne:review <slug>` | Prioritised fix list and quality score; fixes applied on request | — |
| 7 | `/montaigne:review publish <slug>` | The post in `<posts_dir>`, series index updated | `published` |
| 8 | `/montaigne:medium-mirror <slug>` | Import URL and cleanup checklist (Medium mirroring on only) | `distributed.medium` |
| 9 | `/montaigne:social <slug>` | One post per enabled channel, opened ready to publish | `distributed.<channel>` |

Between steps 7 and 8 the site is built and deployed: commit and push.

## Step details

### 1. Idea (`idea`)

Decides whether a topic is worth writing. It checks the roadmap for duplicates (a keyword
overlap script plus its own reading), then scores the idea from 1 to 3 on five dimensions: fit
with the blog's identity, uniqueness, reader value, the author's authority (against
`author.bio` and `author.expertise` in the profile), and series potential.

- **12–15, approve:** add it to the roadmap as `idea`, go on to the planner.
- **8–11, transform:** the core is valid but needs a sharper angle; evaluate again.
- **≤7, reject:** off-topic, already covered, or low value, with what would have to change.

Nothing is added to the roadmap without your confirmation.

### 2. Planner (`planner`)

Turns the approved idea into a blueprint, without prose. It reads the roadmap, the strategy
document (`editorial_plan`) if any, and the style guide, then produces:

- the outline, with real section titles, following the style guide's structure;
- the front matter, with exactly the style guide's fields;
- the series placement (previous, this, next) and the series index entry to create or update;
- your angle and the sources you already have in mind, when you give them: the research starts
  from them;
- the opening hook, key terms, examples needed, external links;
- the hero image brief for the illustrator.

### 3. Research (`research`)

Grounds the post in sources before writing, starting from what you already know. Your input
goes in `<research.dir>/<slug>/seed.md`: your angle, your first-hand experience, your links and
notes. The skill fills it from the plan, from the command's arguments, and from what you say in
the conversation; you can also write it by hand before the research. When there is nothing, it
asks you once.

```text
/montaigne:research my-post https://example.com/paper the point is that X beats Y on small teams
```

The `researcher` subagent reads the seed, fetches your links, and lets your angle steer the
search: sources that support it, sources that challenge it, data on your claims. It keeps the 5
most authoritative articles and writes `notes.md`: the reference articles, your articles and
resources, data with sources, notes from prior knowledge, your notes with what the sources say
about them, and the gaps competitors leave open.

You can add more links and notes to `seed.md` or `notes.md` before step 4: the writer reads
yours first, and running the research again keeps them.

Research never handles images: the illustrator draws them from the finished draft.

### 4. Writer (`writer`)

Writes the complete draft from the plan and the research bundle, following the style guide: its
post template, voice, tone, formatting, and the closing block from the profile. It references
the hero image and marks where diagrams go, lists them for the illustrator, and lists what needs
your input (real output, screenshots, links to check).

### 5. Illustrator (`illustrator`)

Draws the post's images as hand-made SVG, sized to the blog's column (`illustrations.width`):

| File | Purpose |
| --- | --- |
| `<slug>-hero.svg` | The hero: the post's core idea at a glance; the front matter `image:` and the top of the post |
| `<slug>-<concept>.svg` | Inline diagrams: one per concept the reader would otherwise have to imagine |

It follows the blog's palette (`illustrations.palette`, or the default one), keeps the look of
the blog's existing illustrations, checks the rendering when `rsvg-convert` is available, and
embeds the images with the blog's markup and attributes.

### 6. Review (`review`)

Audits the draft against the style guide and the platform's rules and produces a fix list with
line numbers, in three severities (critical, important, minor), plus a quality score out of 100
(content, SEO, E-E-A-T, technical elements, AI citation readiness). It checks among other things:
front matter, structure and headings, voice and words to avoid, code blocks, links, images and
alt text, sources for numbers, series links, and the closing block. It applies the fixes you
approve.

### 7. Publish (`review`)

When no critical or important issue is left, the review moves the draft to the posts folder
with the platform's file name, adds `medium: true` when Medium mirroring is on, updates the
series index, and sets the roadmap entry to `published`. The post goes live with the next build
and deploy.

### 8. Medium mirror (`medium-mirror`)

Only with `channels.medium.mirror: true` and the `medium_edition.rb` Jekyll plugin. It checks the
post's Medium edition page (`<blog.url>/medium/<slug>/`), gives you the URL for Medium's
*Import a story* and a short cleanup checklist (including the canonical link back to your blog),
and marks the post as distributed on Medium once you confirm.

### 9. Social (`social`)

Writes one piece of content per enabled channel and prepares each for a click: the X composer
pre-filled, the Substack editor with the intro on the clipboard, the LinkedIn and Facebook share
pages with the text on the clipboard, the Instagram caption on the clipboard. Nothing is posted
through an API. Each channel you confirm is marked as distributed in the roadmap.

## Variant: an article imported from Medium

For an article you already published on Medium, the importer replaces research and writing:

```
medium-importer → illustrator (optional) → review → publish → social
```

The importer converts the Medium HTML into a draft in the blog's format, downloads the images,
turns links to articles already on the blog into internal links, appends the closing block, and
adds the draft to the roadmap with `distributed.medium: true`. The illustrator can then replace
downloaded raster diagrams with SVG ones.

## What each skill reads and writes

| Skill | Reads | Writes |
| --- | --- | --- |
| `onboarding` | `_config.yml`, posts, existing roadmap | `.montaigne/profile.yml`, `style.md`, `style-reference.md`, roadmap (if missing), `.gitignore` |
| `advisor` | profile, roadmap, editorial plan | — (a report) |
| `idea` | profile, roadmap, editorial plan | roadmap (new entry) |
| `planner` | roadmap, editorial plan, style guide, series index | roadmap (`planned`) |
| `research` | the plan, `seed.md`, an earlier `notes.md` | `<research.dir>/<slug>/` (`seed.md`, `articles/`, `notes.md`) |
| `writer` | plan, research bundle, style guide, adjacent posts | `<drafts_dir>/<slug>.md`, roadmap (`draft`) |
| `illustrator` | the draft, existing illustrations | `<images_dir>/<slug>-*.svg`, the draft |
| `review` | the draft, style guide, platform guide | the draft; on publish: `<posts_dir>/…`, series index, roadmap (`published`) |
| `calendar` | roadmap, profile | roadmap |
| `medium-mirror` | the post, the live Medium edition page | front matter (`medium: true`), roadmap (`distributed.medium`) |
| `medium-importer` | Medium HTML, profile, roadmap | `<drafts_dir>/<slug>.md`, `<images_dir>/…`, roadmap |
| `social` | the post, roadmap | roadmap (`distributed.<channel>`) |
| `style` | style guide, style reference, recent posts | style guide, style reference (on request) |
