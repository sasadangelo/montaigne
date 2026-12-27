# Developing Montaigne

How the plugin is built, how to work on it, and how to extend it.

- [1. What a Claude Code plugin is](#1-what-a-claude-code-plugin-is)
- [2. The repository](#2-the-repository)
- [3. Design principles](#3-design-principles)
- [4. Working on the plugin (edit mode)](#4-working-on-the-plugin-edit-mode)
- [5. Writing a skill](#5-writing-a-skill)
- [6. Scripts](#6-scripts)
- [7. Adding a platform](#7-adding-a-platform)
- [8. Adding a channel](#8-adding-a-channel)
- [9. Testing](#9-testing)
- [10. Releasing](#10-releasing)
- [11. IBM Bob](#11-ibm-bob)

## 1. What a Claude Code plugin is

A plugin is a folder that bundles extensions for Claude Code, so they install, update and
uninstall together:

| Component | Folder | What it is |
| --- | --- | --- |
| Manifest | `.claude-plugin/plugin.json` | Name, version, description, author, icon |
| Skills | `skills/<name>/SKILL.md` | Instructions Claude loads when a request matches the skill's `description`, or when the user types `/<plugin>:<name>` |
| Agents | `agents/<name>.md` | Subagents with their own context, started by a skill for a self-contained job |
| Hooks, MCP servers, commands… | | Not used by Montaigne |

Every component is **namespaced** by the plugin's name: the `writer` skill is
`/montaigne:writer`, so it never clashes with another plugin's `writer`.

A **marketplace** is a catalogue of plugins: a `.claude-plugin/marketplace.json` listing them
and where they are. Montaigne's repository is both the plugin and a one-plugin marketplace
(`"source": "./"`), so users can add it with `claude plugin marketplace add sasadangelo/montaigne`.

**Skills are progressive:** at the start of a session Claude sees only each skill's `name` and
`description`; the body of `SKILL.md` is loaded when the skill is used, and the files it points
to (references, scripts) only when the body says to read or run them. That is why descriptions
must say precisely *when* to use the skill, and why long material lives in separate files.

**`${CLAUDE_PLUGIN_ROOT}`** is replaced, in a skill's text, by the absolute path of the
installed plugin. Skills use it to run their scripts and read shared files wherever the plugin
is installed.

## 2. The repository

```
montaigne/
├── .claude-plugin/
│   ├── plugin.json          # plugin manifest
│   ├── marketplace.json     # one-plugin marketplace
│   └── icon.png
├── skills/                  # one folder per skill (Agent Skills format)
│   ├── <skill>/SKILL.md
│   ├── <skill>/scripts/     # the skill's own scripts
│   └── <skill>/references/  # the skill's own long reference material
├── agents/researcher.md     # subagent used by the research skill
├── scripts/
│   ├── montaigne_profile.py # shared: finds and reads the blog's profile
│   └── montaigne_posts.py   # shared: posts, front matter, prose, links, URLs, fetching
├── tests/                   # pytest: the scripts on a fixture blog, Google faked, no network
├── references/              # shared material every skill reads
│   ├── profile.md           # how a skill loads the profile
│   └── roadmap.md           # the roadmap's data model
├── templates/               # what the onboarding copies into a blog
│   ├── profile.yml
│   └── style.md
├── platforms/
│   └── jekyll/
│       ├── PLATFORM.md      # Jekyll conventions the skills follow
│       └── _plugins/        # optional Jekyll plugins installed in a blog
└── docs/                    # the site on GitHub Pages (sasadangelo.github.io/montaigne)
    ├── index.html           # home page
    ├── guide.md, pipeline.md, development.md   # the guides, rendered as site pages
    ├── _layouts/page.html   # layout of the guide pages
    ├── _config.yml
    └── style.css, icon.png
```

The guides are plain Markdown, readable on GitHub too: GitHub Pages renders them with
`_layouts/page.html` and turns links between `.md` files into links between pages. Link files
outside `docs/` with their full GitHub URL, since they are not part of the site.

## 3. Design principles

1. **Engine and profile are separate.** The plugin holds no value of any particular blog: no
   name, URL, category, palette or closing text. Everything blog-specific is in the blog's
   `.montaigne/` folder and is read at run time. A skill that needs a new setting gets a new
   field in `templates/profile.yml` (with a comment and a default), not a hard-coded value.
2. **Platforms are modules.** Everything that depends on the site generator (paths, front
   matter, link and image markup, publishing) is in `platforms/<name>/PLATFORM.md`. Skills say
   "use the platform's link format", not the `site.baseurl` variable.
3. **The user publishes.** No skill posts through an API, an unofficial library, or by driving
   the browser. Skills prepare the content and open the right page; the user clicks.
4. **Small, targeted edits to user files.** Skills never rewrite the roadmap or the profile
   wholesale: comments and formatting are the user's.
5. **Agent-neutral wording.** Skills say "read the file", "ask the user", not the name of one
   agent's tool, so the same `SKILL.md` works in Claude Code and IBM Bob.

## 4. Working on the plugin (edit mode)

Install the plugin from your local clone, so edits take effect without reinstalling:

```shell
# once: add the clone as a local marketplace
claude plugin marketplace add /path/to/montaigne

# in the blog's repository: install it for that project
cd /path/to/your-blog
claude plugin install montaigne@montaigne --scope project
```

A plugin listed by a relative path (`"source": "./"`) in a marketplace added from a local path
**loads in place**: Claude Code reads the files in your clone, not a copy in its cache. After an
edit, run `/reload-plugins` in the session (or start a new one). Commit and push from the clone
as usual.

`--scope project` writes `enabledPlugins` in the blog's `.claude/settings.json`, so the plugin is
on for that repository only. Use `--scope user` to have it in every project.

For a quick test without installing: `claude --plugin-dir /path/to/montaigne` loads it for one
session.

## 5. Writing a skill

A skill is a folder `skills/<name>/` with a `SKILL.md`:

```markdown
---
name: <name>                 # = folder name, kebab-case
description: Use when …      # when Claude should use it: the trigger, in concrete terms
---

# Title

## Step 0 — Load the blog profile

Follow `${CLAUDE_PLUGIN_ROOT}/references/profile.md`.

## Step 1 — …
```

Checklist:

- The description starts with "Use when" and names the situations, so Claude picks the skill
  at the right moment and not at the wrong one.
- Step 0 loads the profile; nothing blog-specific is written in the skill.
- Paths to plugin files start with `${CLAUDE_PLUGIN_ROOT}/`; paths to blog files come from the
  profile (`<drafts_dir>`, `<images_dir>`…).
- Long reference material goes in `references/` and is read only when needed.
- Scripts go in the skill's `scripts/` folder and are run with `uv run`.
- Add the skill to the tables in `skills/blog/SKILL.md`, `README.md` and `docs/guide.md`.

## 6. Scripts

Scripts are Python files with their dependencies declared inline ([PEP 723](https://peps.python.org/pep-0723/)):

```python
#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
```

`uv run script.py` creates a cached environment with those dependencies on the first run: users
never `pip install` anything. Scripts that need the blog's settings import the shared module:

```python
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from montaigne_profile import load_profile_or_exit

profile = load_profile_or_exit()   # finds .montaigne/profile.yml from the current directory up
profile.roadmap_path
profile.active_channels
profile.get("channels.substack.url")
```

Scripts that read posts use the second shared module, `montaigne_posts.py`:

```python
from montaigne_posts import find_post, published_posts, blocks, post_links, link_target, fetch_all

post = find_post(profile, "my-slug")      # a draft or a published post, by slug or path
blocks(post)                              # paragraphs, list items, headings… as plain text, with file lines
post_links(post)                          # links and images, outside code, with file lines
link_target(url, profile, posts)          # internal (with its path and post), external, anchor…
fetch_all(urls)                           # parallel GETs; .verdict: ok, redirected, broken, blocked, unverified, error
TopicIndex(posts, stopwords(language))    # TF-IDF closeness of posts: internal links, overlaps
dated_mentions(post, language)            # versions, years and "currently": passages that may have aged
last_updated(profile, post)               # the platform.modified_key date, else the post's date
load_kpi(profile)                         # the latest month the kpi skill stored; post_key() matches its pages
tagged_url(url, "twitter", post.slug)     # a link with utm_source, utm_medium and utm_campaign for a channel
```

It knows code blocks (fenced, and Liquid `highlight` blocks), the Jekyll link forms (the
`site.baseurl` variable, `post_url` tags, the `relative_url` filter), the permalink of a post, and
`published: false`.

The scripts that check posts and the blog:

| Script | Reads | Reports |
| --- | --- | --- |
| `skills/review/scripts/score.py` | the post's Markdown | the rubric's automated checks, findings with lines, score caps |
| `skills/review/scripts/seo_check.py` | the built page (`_site/`) or the live URL | on-page SEO, broken links, social tags, JSON-LD |
| `skills/review/scripts/fact_check.py` | the post and the sources it cites | claims, evidence passages, suggested verdicts |
| `skills/writer/scripts/internal_links.py` | the post and the published posts | links to add, both ways |
| `skills/advisor/scripts/audit.py` | every published post and the built site | the checks above for every post, broken links, duplicates, orphan, stale and decaying posts, page weight |
| `skills/advisor/scripts/weight.py` | the built site's files (called by the audit) | each page's weight at first load, heavy images, lazy-loading, missing sizes, embeds |
| `skills/advisor/scripts/overlap.py` | the published posts, the stored KPIs | pairs that overlap: merge, set apart or link |
| `skills/refresh/scripts/refresh.py` | a published post, the stored KPIs | aged passages, broken links, new internal links, queries, excerpt |
| `skills/kpi/scripts/kpi.py` | the GA4 Data API, the Search Console API | `<kpi.dir>/YYYY-MM.json` and a monthly report; the dashboard (`kpi_dashboard.py`); the funnels (`funnel.py`) |
| `skills/kpi/scripts/pagespeed.py` | PageSpeed Insights on the live pages | `<kpi.dir>/pagespeed.json`: scores, lab and field metrics, each page's history |
| `skills/social/scripts/utm.py` | the post and the enabled channels | the post's link tagged for each channel |

They print Markdown for the skill to read, or JSON with `--json`.

The video skill's scripts make media rather than reports:

| Script | Reads | Makes |
| --- | --- | --- |
| `skills/video/scripts/storyboard.py` | `<video.dir>/<video>/script.md` | the versions, scenes and spoken lines; a word count and a length estimate |
| `skills/video/scripts/voice.py` | the approved script, `video.voice` in the profile | one audio clip per line (Kokoro or Amazon Polly, reused while the line is unchanged), `audio/manifest-<version>.json` with their lengths |
| `skills/video/scripts/video_kit.py` | (imported by the scenes) | the drawing kit on skia: the theme from the profile, the `Frame` API, easings, captions |
| `skills/video/scripts/render.py` | the script, the manifest, the video's `scenes.py` | the timeline, the audio track, the MP4 through ffmpeg, the `.srt`, YouTube's chapters and thumbnail; contact sheets, stills and previews |
| `skills/video/scripts/publish.py` | a platform and the text on stdin | the text copied, the file shown, the upload page opened |

Each video's scenes are a `scenes.py` written for it with `video_kit` (the skill starts from
`skills/video/templates/scenes.py`, and `skills/video/references/scenes.md` documents the API).

Scripts take text on stdin (skills pass it with a quoted heredoc, `<<'EOF'`, which needs no
escaping), print what they did, and exit non-zero with a clear message on error.

[Ruff](https://docs.astral.sh/ruff/) formats and lints the scripts, with the settings in
`pyproject.toml` (lines of 120 characters, the pycodestyle and Pyflakes rules, sorted imports):

```shell
uvx ruff format .
uvx ruff check --fix .
```

## 7. Adding a platform

1. Create `platforms/<name>/PLATFORM.md` with the same sections as Jekyll's: detection, files,
   front matter, markup, publishing a draft, optional plugins, checks.
2. Teach the onboarding to detect it (Step 2) and read its configuration (Step 3).
3. Add it to the comment on `platform.name` in `templates/profile.yml`.
4. Check the skills that are platform-specific today: `medium-importer` (writes Jekyll drafts)
   and `medium-mirror` (relies on a Jekyll plugin).

## 8. Adding a channel

1. Add it under `channels` in `templates/profile.yml`, `enabled: false`, with its settings.
2. Add it to `KNOWN_CHANNELS` in `scripts/montaigne_profile.py` (display order).
3. Add its format to Step 2 of `skills/social/SKILL.md`, and its publishing helper to Step 4:
   a share page in `skills/social/scripts/share.py`, or a new script.
4. Document it in `docs/guide.md` (sections 3 and 7) and in the onboarding's channel table.

## 9. Testing

- `claude plugin validate .` checks the manifests and paths.
- `uvx ruff format --check .` and `uvx ruff check .` must pass.
- The scripts have tests in `tests/`, run with pytest:

  ```shell
  uvx --with-requirements tests/requirements.txt pytest
  ```

  `tests/requirements.txt` lists what the scripts import: keep it in step with their inline
  dependencies. The tests never touch the network or a real blog: `conftest.py` writes a small
  Jekyll blog with a profile in a temporary folder (the `blog` fixture) and refuses every network
  connection; `sites.py` writes its built site (`write_site`), with real PNG images; `fakes.py`
  answers for Google's APIs (`FakeGoogle`), so `kpi.py` runs on canned rows. A check that fetches
  pages runs with its offline option, or with a fake. `test_signup.py` runs the sign-up include's
  script in Node with a minimal DOM, and is skipped where Node is missing (GitHub's runners have
  it); keep Liquid out of the include's script, in the script tag's `data-` attributes.
  `test_video.py` speaks with a fake engine (a tone as long as the line), so Kokoro's model is
  never downloaded; it draws real frames with skia, and its full render is skipped where ffmpeg
  is missing.
- GitHub Actions runs ruff and the tests on every push and pull request
  (`.github/workflows/tests.yml`), on Python 3.10 and the latest.
- Scripts on a real blog: run them on a test blog with a profile (for example a copy of a real
  blog in a temporary folder), with `--check` or `--html` options where they exist, which do not
  open a browser or touch the clipboard.
- Skills: run the pipeline on a test post in a real blog, and on a blog without a profile to
  check that every skill sends the user to the onboarding.

## 10. Releasing

1. Update `CHANGELOG.md`.
2. If `plugin.json` sets `version`, bump it: users on a GitHub install stay on the cached version
   until it changes. Without `version`, every commit is a new version.
3. Commit, tag (`vX.Y.Z`) and push.

## 11. IBM Bob

IBM Bob reads the same skill format (folders with `SKILL.md`) from `.bob/skills/` or
`~/.bob/skills/`, but it has no plugin manifests, no marketplace, no namespacing and no
`${CLAUDE_PLUGIN_ROOT}`. Bob support is planned as an install script that links the skills into
`.bob/skills/` and replaces `${CLAUDE_PLUGIN_ROOT}` with the clone's path.
