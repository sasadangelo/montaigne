# Montaigne user guide

This guide is for bloggers who use Montaigne with Claude Code. It covers the setup, the files
Montaigne keeps in your repository, the pipeline of a post, and the distribution channels.

- [1. How Montaigne is organised](#1-how-montaigne-is-organised)
- [2. Setup](#2-setup)
- [3. The profile](#3-the-profile)
- [4. The style guide](#4-the-style-guide)
- [5. The roadmap](#5-the-roadmap)
- [6. Writing a post, step by step](#6-writing-a-post-step-by-step)
- [7. Promoting a post](#7-promoting-a-post)
- [8. Medium](#8-medium)
- [9. Looking after published posts](#9-looking-after-published-posts)
- [10. Good practices](#10-good-practices)
- [11. Troubleshooting](#11-troubleshooting)

## 1. How Montaigne is organised

Montaigne has two halves:

- **The plugin**, installed in Claude Code: generic skills (onboarding, idea, writer, social…)
  and helper scripts. It knows how to run a blog, not *your* blog.
- **Your blog's files**, in your repository: everything that makes your blog yours.

```
your-blog/
├── .montaigne/
│   ├── profile.yml           # settings: blog, author, folders, categories, channels
│   ├── style.md              # your style guide
│   ├── style-reference.md    # optional: annotated excerpts from your posts
│   ├── research/             # research bundles (not committed)
│   └── kpi/                  # monthly KPIs from Google (not committed)
├── _data/roadmap.yml         # the editorial calendar
├── _posts/  _drafts/  assets/img/
└── _plugins/                 # optional Jekyll plugins installed by the onboarding
```

Commit `.montaigne/` (except `research/` and `kpi/`) and the roadmap: they are part of the blog, and every
collaborator, or every machine you write on, gets the same settings.

## 2. Setup

1. Install the plugin (see the [README](https://github.com/sasadangelo/montaigne/blob/main/README.md#install)).
2. Open Claude Code in your blog's repository.
3. Run `/montaigne:onboarding`.

The onboarding:

1. checks that the blog is Jekyll;
2. reads `_config.yml`, your folders, your posts (front matter of all, full text of the 10 most
   recent), an existing roadmap, a series index, an editorial plan;
3. shows what it found and asks you to confirm or correct it, in a few groups: the blog, the
   author, the categories, the channels, the style;
4. writes `.montaigne/profile.yml`, `.montaigne/style.md` and, with 5 posts or more,
   `.montaigne/style-reference.md`;
5. creates the roadmap if there is none (with an entry per existing post, if you agree);
6. offers the optional Jekyll plugins for Medium mirroring and link-preview images;
7. checks the result and tells you what to do next.

Nothing is committed: review the files, then commit them.

To change a setting later, edit the file or run `/montaigne:onboarding` again: on a blog that
already has a profile it asks what you want to change.

## 3. The profile

`.montaigne/profile.yml` holds every setting the skills need. The full annotated template is in
the plugin, [`templates/profile.yml`](https://github.com/sasadangelo/montaigne/blob/main/templates/profile.yml). The sections:

| Section | What it is for |
| --- | --- |
| `blog` | Title, URL, description, language of the posts, audience |
| `author` | Name, bio, expertise: the idea and advisor skills judge topics against them |
| `platform` | Folders, roadmap path, series front matter key, image attributes |
| `categories` | The only categories posts may use |
| `style` | Paths of the style guide and reference; the closing block of every post |
| `editorial_plan` | Optional strategy document the planner and advisor read |
| `illustrations` | Column width, hero height, colour palette |
| `research` | Where research bundles go |
| `channels` | Each distribution channel, `enabled: true/false`, and its settings |

### Channels

Every channel is listed, enabled or not:

```yaml
channels:
  medium:    { enabled: true,  username: jane, mirror: true }
  substack:  { enabled: true,  url: https://jane.substack.com }
  twitter:   { enabled: true,  handle: jane }
  linkedin:  { enabled: false }
  instagram: { enabled: false }
  facebook:  { enabled: false }
  youtube:   { enabled: false }
  shorts:    { enabled: false }
```

- **Enabled** channels get content from the social skill (`youtube` and `shorts` from the video
  skill) and count as missing in the calendar's distribution report.
- **Disabled** channels are ignored, but keep their flags in the roadmap, so you can enable one
  later without editing old entries.

## 4. The style guide

`.montaigne/style.md` is your blog's voice, written down: pillars, voice, tone, structure, the
**post template** (the exact skeleton of a post, front matter included), front matter rules,
formatting, series, length, and what to avoid. The writer follows it, the review checks it,
the planner shapes outlines with it.

- With 5 or more posts, the onboarding derives it from them, following your recent posts where
  your style changed over time.
- With fewer, it writes it from your answers.

It is yours: edit it whenever your style changes, or ask `/montaigne:style` to refresh it from
your latest posts. The closing block (a call to action, a disclaimer) lives in the profile,
`style.closing_block`, because scripts append it too. Words that change from post to post,
such as the title of the book a post is about, are written as `<placeholders>` and filled in
by the writer.

## 5. The roadmap

The roadmap (`_data/roadmap.yml` by default) is the editorial calendar: one entry per idea,
draft and published post, with its status, category, series, date, slug, and a `distributed`
flag per channel. The skills keep it up to date as a post moves through the pipeline; the
calendar skill shows it:

```text
/montaigne:calendar show the pipeline
/montaigne:calendar what is published but not distributed?
```

The data model is in [`references/roadmap.md`](https://github.com/sasadangelo/montaigne/blob/main/references/roadmap.md).

## 6. Writing a post, step by step

| Step | Command | What happens | Roadmap |
| --- | --- | --- | --- |
| 1 | `/montaigne:idea <topic>` | Duplicate check, score on 5 dimensions, verdict | new entry, `idea` |
| 2 | `/montaigne:planner <topic>` | Outline, front matter, series placement, hero brief | `planned` |
| 3 | `/montaigne:research <topic> [links, notes]` | Your links fetched, 5 reference articles, `notes.md` in `.montaigne/research/<slug>/` | — |
| 4 | `/montaigne:writer <topic>` | Complete draft in `_drafts/<slug>.md`, with links to your related posts | `draft` |
| 5 | `/montaigne:illustrator <slug>` | Hero image and diagrams as SVG, embedded in the draft | — |
| 6 | `/montaigne:review <slug>` | Measured checks, fact check, on-page SEO check, fix list, quality score; fixes applied on request | — |
| 7 | `/montaigne:review publish <slug>` | Draft moved to `_posts/`, series index updated, links added from older posts | `published` |
| 8 | commit and push | The site is built and deployed | — |
| 9 | `/montaigne:medium-mirror <slug>` | Only with Medium mirroring on | `medium: true` |
| 10 | `/montaigne:social <slug>` | One post per enabled channel, ready to publish | flags per channel |

Tips:

- Every step in detail, and what each skill reads and writes: [the post pipeline](pipeline.md).
- The research uses Claude Code's web search. For better results, connect
  [Tavily](https://tavily.com) (it has a free plan) once for all your projects; the researcher
  uses it when it is there:

  ```shell
  claude mcp add tavily --scope user -e TAVILY_API_KEY=<your key> -- npx -y tavily-mcp
  ```
- Give the research your own input: your angle, your experience, links you already know. Tell
  the planner, add them to the command (`/montaigne:research <slug> <links and notes>`), or
  write them in `.montaigne/research/<slug>/seed.md`. The researcher starts from them, and the
  writer reads them first. Running the research again keeps them.
- The review's on-page SEO check reads the post's page as Jekyll builds it: build the site
  first with `JEKYLL_ENV=production bundle exec jekyll build --drafts` (the review asks). Give it
  the post's main keyword, or let it take the first key search term of the plan.
- You can skip steps: write the draft yourself and start from the review, or skip the research
  for a personal post.
- The skills also start without the command when your request matches ("write the post we
  planned").

## 7. Promoting a post

`/montaigne:social <slug>` writes one piece of content per **enabled** channel, then prepares
each for you to publish, one at a time:

| Channel | What Montaigne prepares | What you do |
| --- | --- | --- |
| X | Opens the composer with the post written in it (length checked as X counts it) | Click Post |
| Substack | Copies the intro as formatted text, opens a new post | Type title and subtitle, paste, publish |
| LinkedIn | Copies the post, opens the composer | Paste, post, add the link as first comment |
| Facebook | Copies the text, opens the share dialog with the link preview | Paste, share |
| Instagram | Copies the caption and hashtags | Post from the app with the suggested image |

Why not post automatically? X's API is paid, and Substack, LinkedIn, Instagram and Facebook have
no publishing API for individuals. Unofficial tools that log in as you break often and risk your
account. One click per channel is the honest trade-off.

When you confirm a channel is done, the skill sets its flag in the roadmap.

**Link previews:** X, LinkedIn, Facebook and Substack show no image for an SVG. On Jekyll, the
`social_image.rb` plugin (offered by the onboarding) serves a PNG copy of SVG hero images in the
preview tags.

### Videos

`/montaigne:video <slug> [slug…]` turns one or more published posts into two videos: a long
explainer for YouTube (16:9, six to eight minutes, with chapters and a subtitle file) and a
vertical short (9:16, under a minute, captions burned in) for YouTube Shorts, Instagram Reels,
TikTok, Facebook, LinkedIn and X. It goes in five steps, and stops for you twice:

1. **The script.** Montaigne writes `.montaigne/video/<video>/script.md`: one scene per
   paragraph, what you see, and every line the voice says. The short has a script of its own,
   written for a feed, not cut from the long one. You read it, ask for changes, and approve it.
2. **The voice.** [Kokoro](https://github.com/thewh1teagle/kokoro-onnx) by default: free, runs on
   your computer, and downloads its model (about 350 MB) the first time. With
   `video.voice.engine: polly` it uses Amazon Polly's generative voices, which sound more natural
   and cost about $30 per million characters (a six-minute video is about 7,000): Montaigne says
   the cost first, and uses your AWS profile (`aws configure`), never keys you paste. `voice.py
   --samples` lets you hear a few voices before you choose. Words the voice gets wrong go in the
   script's *Pronunciation* list.
3. **The scenes.** Montaigne draws each scene in Python, in your blog's colours, with the
   diagrams of your post where they fit, and shows you a contact sheet and a low-resolution
   preview. You ask for changes to the style or to a scene.
4. **The render.** Both MP4s, the subtitles (`.srt`), the chapters for YouTube's description and
   the thumbnails for the video and the Short (drawn for them: a few huge words, not a frame), in
   `videos/<video>/` at your blog's root, where Finder shows them (`video.out` in the profile).
5. **The upload.** For each platform, the title, the description with the post's tagged link,
   and the tags, copied for you; the file shown in Finder and the upload page opened. You upload
   and publish; when you say it is done, the roadmap records it.

It needs [ffmpeg](https://ffmpeg.org) and `rsvg-convert` (librsvg: `brew install ffmpeg librsvg`
on macOS). Add `.montaigne/video/*/audio/`, `.montaigne/video/*/cache/` and `videos/` to
`.gitignore`, and `videos` to the `exclude:` list of Jekyll's `_config.yml` so the site does not
publish it: the script and the scenes are worth keeping, the media are not. The `video:` section of the profile
sets the voice, its speed and the colours.

## 8. Medium

Two directions:

- **Blog → Medium** (`medium-mirror`): with `channels.medium.mirror: true` and the
  `medium_edition.rb` plugin, each published post gets a page made for Medium's *Import a story*
  tool. The skill checks the page, gives you the import URL and a short cleanup checklist, and
  reminds you to set the canonical link to your blog.
- **Medium → blog** (`medium-importer`): converts an article you published on Medium into a
  draft, with its images downloaded and links to your other posts made internal.

Both Jekyll plugins need the blog to be built by its own workflow (GitHub Actions, Netlify, a
local build): the classic GitHub Pages build does not run custom plugins. The platform guide,
[`platforms/jekyll/PLATFORM.md`](https://github.com/sasadangelo/montaigne/blob/main/platforms/jekyll/PLATFORM.md), has the workflow steps.

## 9. Looking after published posts

A post keeps working after it is published only if someone looks after it. Four tools, best used
once a month:

1. **`/montaigne:kpi`** reads Google Analytics 4 and Search Console for the last complete month
   and writes a report in `.montaigne/kpi/`: the traffic funnel (sessions, users new and
   returning, engagement, scrolls to the end, and where the readers come from, down to the page
   of another site that sent them), the search funnel (pages indexed, queries and pages by
   position band, a visibility index for the blog and each category, CTR against the CTR the
   blog gets at those positions, clicks), visits, reading time and scrolls to the end per post,
   the channels each post was promoted on and the readers its tagged links brought, newsletter
   sign-ups by channel and post, the posts losing clicks against the previous month and the same
   month last year, and the opportunities: queries with many impressions and few clicks, pages
   ranking 8 to 20, pages whose title loses clicks. Each month is kept, so the next report
   compares with it, and `kpi.py dashboard` draws them all as one page.

   It also measures speed: the whole site's Core Web Vitals every month, and `pagespeed.py` runs
   PageSpeed Insights on every page of the sitemap, mobile and desktop, keeping each page's
   history (it needs a free API key, kept outside the repository). For the sign-ups, add the
   include `montaigne-signup.html` to the layout (the kpi skill shows how).

   The first time, the skill walks you through Google Cloud: enable the two APIs, create an OAuth
   client for a desktop app (or a service account), save its JSON in
   `~/.config/montaigne/google/`, outside your repository, and sign in once with
   `kpi.py auth` in your terminal. Access is read-only. Then set `kpi.ga4_property` and
   `kpi.search_console` in the profile (`kpi.py check` lists the ones you can read).

2. **`/montaigne:advisor`, "audit the blog"**: after a production build
   (`JEKYLL_ENV=production bundle exec jekyll build --drafts`), the review's measured checks and
   on-page SEO check run on every post, and the whole built site is crawled: broken links (menus
   and footer included), duplicate titles and descriptions, orphan posts nothing links to, stale
   posts with the passages most likely to have aged, the decaying posts of the KPIs, and the
   weight of every page: heavy images, PNG and JPEG where WebP would do, a lazy-loaded hero,
   images without width and height. Problems on most posts are reported once, as a fix in the
   theme or `_config.yml`.

3. **`/montaigne:advisor`, "which posts overlap?"**: pairs of posts on the same topic that may
   compete in search, each with a proposal: merge them (with a redirect), set them apart (each
   its own keyword), or link them. With KPIs stored, the queries both pages appear for are the
   evidence.

4. **`/montaigne:refresh <slug>`** updates one post: versions and facts that aged (with a source
   for each new one), broken and redirected links, links to posts written since, an excerpt that
   answers the queries the page appears for. Nothing changes without your approval, the post
   keeps your voice, and the modified date (`platform.modified_key`, default
   `last_modified_at`) moves only when what the reader learns changed, not for a fixed link.

## 10. Good practices

- **Commit `.montaigne/` and the roadmap**; ignore `.montaigne/research/` and `.montaigne/kpi/`.
- **Read the KPIs once a month** and refresh the posts that lose clicks first: an updated post
  usually wins back more than a new one earns in its first months.
- **Keep the style guide alive**: when the review flags something you actually like, change the
  guide, not the post.
- **One post at a time through the pipeline**: the skills use the roadmap entry to know where a
  post is.
- **Check the facts**: the review checks every cited claim against its source and flags the
  figures without one, but you sign the post.
- **Review before publishing**, even your own drafts: it catches broken links, missing alt text,
  titles and descriptions too long for search results, and front matter mistakes.

## 11. Troubleshooting

| Problem | Fix |
| --- | --- |
| A skill says the profile is missing | Run `/montaigne:onboarding` in the blog's repository root |
| `uv: command not found` | Install uv: https://docs.astral.sh/uv/getting-started/installation/ |
| The onboarding stops: platform not supported | Montaigne supports Jekyll only, for now |
| A category is refused | Add it to `categories` in the profile |
| The calendar reports a channel you do not use | Set `enabled: false` for it in the profile |
| No image in an X or LinkedIn preview | The hero is an SVG: install `social_image.rb` (section 7) |
| The SEO check says the URLs point to localhost | The site was built by `jekyll serve`: build it with `JEKYLL_ENV=production bundle exec jekyll build --drafts` |
| The SEO check finds two BlogPosting blocks on every post | The theme and `jekyll-seo-tag` both write JSON-LD: remove one from the layout |
| The fact check cannot read a source | The site refuses automated clients or builds the page with JavaScript: the review fetches it another way, or check it yourself |
| `kpi.py` refuses the credentials file | It is inside the blog's repository: move it to `~/.config/montaigne/google/` and set `kpi.credentials` |
| `kpi.py` answers 403 | Enable the API it names in the Google Cloud project, or give the account read access to the GA4 property and the Search Console site |
| The audit takes minutes | It checks every external link: `--offline` skips them |
| `pagespeed.py` stops: the daily quota is used up | Without an API key the quota is shared with everyone: create a key (kpi skill, Step 6) |
| The Medium edition page is 404 | `medium: true` missing in the post, or the plugin not deployed |
