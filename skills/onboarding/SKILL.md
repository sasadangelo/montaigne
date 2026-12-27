---
name: onboarding
description: Use when the user wants to set up Montaigne for a blog — the first time in a blog's repository, or to change the blog's settings (title, author, categories, channels, style guide) — or when another Montaigne skill reports that .montaigne/profile.yml is missing.
---

# Onboarding — set up Montaigne for a blog

Montaigne's skills are generic: everything that belongs to one blog (its name, author,
folders, categories, channels and style) lives in the blog's repository, in `.montaigne/`.
This skill writes that folder, by reading the repository first and asking the user only for
what it cannot find.

| File | What it holds |
| --- | --- |
| `.montaigne/profile.yml` | Settings: blog, author, platform paths, categories, channels |
| `.montaigne/style.md` | The blog's style guide: voice, tone, structure, post template |
| `.montaigne/style-reference.md` | Optional: annotated excerpts from the blog's own posts |

The roadmap (editorial calendar) lives at the path the profile names, by default
`_data/roadmap.yml`.

## Step 1 — New setup or update?

Look for `.montaigne/profile.yml` at the root of the current project.

- **It exists:** this is an update. Show a short summary of the current settings (blog,
  platform, categories, enabled channels) and ask what the user wants to change. Change only
  that, with targeted edits, then go to Step 8.
- **It does not exist:** go on with Step 2.

## Step 2 — Detect the platform

Montaigne supports **Jekyll**. Read `${CLAUDE_PLUGIN_ROOT}/platforms/jekyll/PLATFORM.md` and
check its detection rule (`_config.yml` plus a `Gemfile` that mentions Jekyll).

- **Jekyll:** go on.
- **Anything else** (Hugo, Astro, WordPress, Ghost, an empty folder…): tell the user that this
  version of Montaigne supports Jekyll only, and stop. Do not write a profile for an
  unsupported platform.

## Step 3 — Read what the repository already says

Collect defaults before asking anything. Note where each value came from.

1. **`_config.yml`:** `title`, `url` + `baseurl` (the blog's URL), `description`, `author`
   (name), `permalink`, and `plugins:`. Check the URL against where the site is really
   published (for GitHub Pages, `gh api repos/<owner>/<repo>/pages`): a wrong `url` in
   `_config.yml` is worth telling the user, since it breaks the sitemap, the feed and link
   previews.
2. **Folders:** confirm `_posts/`, `_drafts/` and the images folder (`assets/img/`,
   `assets/images/` or `images/`: whichever holds the posts' images).
3. **Posts:** count the files in `_posts/`. Read the front matter of all of them (a quick scan
   is enough) and the full text of the 10 most recent:
   - **categories** used, with how many posts each;
   - the **series key**, if posts share a key like `post_series_id` or `series`;
   - the **front matter fields** the recent posts always have (and the `author` value);
   - how the **hero image** is written (path, Kramdown attributes such as
     `{:width="760" height="400" .responsive_img}`), and what it is: SVG drawings
     (`illustrations.hero: svg`), photos or covers the author provides (`photo`), or none;
   - a **closing block**: text that ends every recent post the same way (a call to action,
     a disclaimer). Copy it exactly. When it changes from post to post only in a few words
     (a book title, an author), write those as `<placeholders>`;
   - how **tags** are used, when they carry meaning (authors, books, themes);
   - **pages updated at every post** (an index of books, series or topics that links the
     posts): they go in the style guide's "Publishing" section;
   - whether posts have an H1 or a date line in the body, or the layout prints them;
   - the **language** of the posts.
4. **Roadmap:** does `_data/roadmap.yml` (or another editorial calendar) exist? How many
   entries, and which `distributed` channel keys do they use?
5. **Series index:** a data file listing the series, such as `_data/post_sidebar.yml`.
6. **Strategy document:** an editorial plan in `docs/` or the root (`editorial-plan.md`,
   `EDITORIAL_PLAN.md`, `content-strategy.md`).
7. **Channels:** hints in `_config.yml` (a Twitter/X username), in the posts (links to a
   Substack or a Medium profile), and in the roadmap's `distributed` keys.

## Step 4 — Interview the user

Show what Step 3 found and ask the user to confirm or correct it. Ask in a few groups, not one
question at a time, and offer the found value as the default. When a multiple-choice question
tool is available, use it for the choices (language, channels, style source).

**A. The blog**
- Title, public URL, one-sentence description.
- Language of the posts.
- Audience: who the blog is written for, in one sentence.

**B. The author**
- Name, and the value of the `author` front matter field if posts use one.
- A 2–3 sentence bio, and 3–8 areas of first-hand expertise. The idea and advisor skills use
  them to judge whether a topic is in the author's authority.

**C. Categories**
- Propose the categories found in Step 3 (most used first) and ask which to keep, rename, or
  add. Posts may only use these values from now on.

**D. Channels.** For each channel, enabled or not, and what it needs:

| Channel | Needs | Notes |
| --- | --- | --- |
| `medium` | Medium username; `mirror: true/false` | Mirroring needs the `medium_edition.rb` Jekyll plugin (Step 6) |
| `substack` | Publication URL, e.g. `https://name.substack.com` | |
| `twitter` | X handle | |
| `linkedin` | — | |
| `instagram` | — | |
| `facebook` | — | |
| `youtube` | — | The long video from `/montaigne:video`; needs ffmpeg |
| `shorts` | — | The vertical short from `/montaigne:video` |

Every channel is listed in the profile, disabled ones with `enabled: false`, so it can be
turned on later.

**E. Style**
- **The blog has 5 or more posts:** say that the style guide will be derived from the posts,
  and ask only for preferences the posts cannot show (for example, a word or habit to avoid
  from now on).
- **Fewer than 5 posts:** ask about voice (first person or not; relationship with the reader),
  tone, typical length, structure (introduction, conclusion, sections), and the closing block.
- **Optional, any blog:** a strategy or editorial plan document to link from the profile.

## Step 5 — Write the files

Create the `.montaigne/` folder.

1. **`.montaigne/profile.yml`:** start from `${CLAUDE_PLUGIN_ROOT}/templates/profile.yml`,
   keep its comments, and fill in every value from Steps 3–4. Set `platform.image_attributes`
   to the Kramdown attributes the posts put after the hero image (empty if none),
   `platform.permalink` to the `permalink:` of `_config.yml`, and `illustrations.hero`.
   Set `platform.modified_key` to the front matter field the posts use for the date of their
   last update (`last_modified_at`, or a nested one such as `sitemap.lastmod`; look at the
   posts and at the layouts' `dateModified`); keep the default when none is used. Leave the
   `kpi` section empty: `/montaigne:kpi` connects Google Analytics and Search Console later.
   Store the closing block in `style.closing_block` as a YAML literal block (`|`), exactly as
   the posts have it.
2. **`.montaigne/style.md`:** start from `${CLAUDE_PLUGIN_ROOT}/templates/style.md` and replace
   every section with the blog's own rules:
   - with posts: derive them from the recent posts read in Step 3. Describe what the posts
     actually do; where older and recent posts differ, follow the recent ones. The "Post
     template" section is a real skeleton of the most recent posts, front matter included,
     with the blog's own markup;
   - without posts: write them from the answers in Step 4E.
   Keep it short and concrete: rules a writer can apply, not generic advice.
3. **`.montaigne/style-reference.md`** (only with 5 or more posts): 6–10 short excerpts from
   the posts, each with a line on why it works (or, for an older post, why it does not),
   grouped by the style guide's sections.
4. **Roadmap:**
   - it exists: leave the entries alone. If they lack `distributed` keys for channels now in
     the profile, tell the user; add them only if the user agrees (with a script edit that
     keeps the formatting);
   - it does not exist and the blog has posts: offer to create it with one `published` entry
     per post (id and slug from the file name, title, category, series, `scheduled` from the
     date, every channel `false`). Show how many entries it will have and ask first;
   - it does not exist and the blog has no posts: create it as an empty list with a comment
     that points to `${CLAUDE_PLUGIN_ROOT}/references/roadmap.md`.
5. **`.gitignore`:** add the research folder (`research.dir`, by default `.montaigne/research/`)
   and the monthly KPIs (`kpi.dir`, by default `.montaigne/kpi/`).

## Step 6 — Jekyll plugins (optional)

Read the section "Optional Jekyll plugins shipped with Montaigne" of the platform guide, then:

- **Medium mirroring enabled** (`channels.medium.mirror: true`): offer to copy
  `${CLAUDE_PLUGIN_ROOT}/platforms/jekyll/_plugins/medium_edition.rb` to the blog's `_plugins/`.
- **SVG hero images and at least one social channel enabled:** offer `social_image.rb` too (it
  needs `medium_edition.rb`).
- **A newsletter** (Substack enabled, or a subscribe form on the blog) **and a GA4 property:**
  offer the sign-up include, `${CLAUDE_PLUGIN_ROOT}/platforms/jekyll/_includes/montaigne-signup.html`,
  as the kpi skill's Step 7 describes: it counts the sign-ups, the end of the reader's funnel.
  It is an include, not a plugin: it works in the classic GitHub Pages build too.
- For either plugin, check how the site is built. Custom plugins do not run in the classic GitHub
  Pages build: the blog needs its own workflow. Show the workflow steps from the platform guide
  and offer to add them. Never overwrite a file in `_plugins/` that already exists: compare it
  and tell the user.

## Step 7 — Check the setup

Run the calendar script, which reads the profile and the roadmap:

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/calendar/scripts/roadmap.py show
```

It must run without errors. If `uv` is not installed, tell the user that Montaigne's scripts
need it (https://docs.astral.sh/uv/) and that the skills work without the scripts in the
meantime.

## Step 8 — Summary

Tell the user:

- the files written or changed, and that nothing was committed (commit when they ask);
- the enabled channels, and how to change them (edit `.montaigne/profile.yml` or run this skill
  again);
- the pipeline for a new post:
  `idea → planner → research → writer → illustrator → review → publish → medium-mirror → social`
  (`/montaigne:blog` lists the commands);
- to look after the published posts: `/montaigne:advisor` audits the blog, `/montaigne:refresh`
  updates an old post, `/montaigne:kpi` reads Google Analytics and Search Console every month.

## Rules

- Never invent a value: every setting comes from the repository or from the user.
- Never overwrite an existing profile, style guide, roadmap or Jekyll plugin without asking.
- Keep all channel keys in the profile, enabled or not.
- Do not commit or push unless the user asks.
