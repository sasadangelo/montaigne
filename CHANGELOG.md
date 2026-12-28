# Changelog

## 0.1.6 — 2026-12-28

- **Only the uploads in `videos/<video>/`.** The finished folder holds what goes online: the two
  MP4s, the long video's `.srt` and the two thumbnails. The short gets no `.srt` (its captions are
  burned in); the chapters go beside `publish.md`; sheets, lines, stills and previews go to
  `.montaigne/video/<video>/cache/`.
- **Every Short sends to its long video.** The short's script ends on the full episode, the long
  video is uploaded first, and `publish.py shorts` refuses a text without the long video's
  YouTube address (or with a `[link …]` placeholder left).
- **Longer shorts.** A short may run up to 140 seconds (X's limit for a video), 3–8 scenes, to
  explain the idea step by step.
- **The same colours on every system.** Video frames are drawn in RGBA order everywhere: on
  Linux and Windows skia's native order is BGRA, and a video rendered there had its red and blue
  swapped.

## 0.1.5 — 2026-12-27

- **Videos from posts.** `/montaigne:video <slug> [slug…]` turns one or more published posts into
  a long explainer for YouTube (16:9, with chapters and a subtitle file) and a vertical short
  (9:16, captions burned in) for YouTube Shorts, Reels, TikTok, Facebook, LinkedIn and X. The
  skill writes the script (`.montaigne/video/<video>/script.md`, the short written on its own)
  and stops for the author's approval; then the voice, the scenes and a preview, and stops again
  for the style; then the render and, platform by platform, the upload prepared for a click.
  - `storyboard.py` reads the script: versions, scenes, spoken lines, pronunciations, a length
    estimate.
  - `voice.py` speaks each line once and reuses it while it is unchanged: Kokoro by default
    (free, on the computer, the model downloaded the first time), or Amazon Polly's generative
    voices with `video.voice.engine: polly` (the cost is said first; the AWS profile, never keys).
    `--samples` to hear a few voices.
  - `video_kit.py` is the drawing kit, on skia: the theme from the profile, easings, text,
    cards, arrows, the post's SVG figures, captions in the safe area of a vertical video.
  - `render.py` times the scenes on the voice, mixes the audio, levels it to the loudness of
    spoken videos (-16 LUFS: a voice engine's clips are often far quieter, and the platforms turn
    loud videos down but never quiet ones up), and encodes the MP4s through ffmpeg, with the
    `.srt`, YouTube's chapters and the thumbnails, 1280×720 for the video and 1080×1920 for the
    Short (`THUMBNAIL` in scenes.py, a few huge words drawn for each version, or else the title;
    `--thumbnail` makes them alone). `--sheet` (every scene complete), `--lines` (a scene line by
    line, as it builds), `--still` and `--preview` check the scenes before the full render.
    The finished files go to `videos/<video>/` at the blog's root, a folder Finder shows
    (`video.out`; git-ignored, and left out of the site with Jekyll's `exclude`), while the
    script, the scenes and the clips stay in `.montaigne/video/<video>/`.
  - `publish.py` copies each platform's text, shows the file and opens the upload page.
- **The video channels.** The profile lists `youtube` and `shorts`, so the roadmap keeps their
  flags and the calendar counts the videos still to make; tagged links use `utm_medium=video`.

## 0.1.4 — 2026-12-21

- **Tests and CI.** The scripts have pytest tests in `tests/`: a small Jekyll blog with a profile
  written in a temporary folder, its built site with real images, Google's APIs faked, and every
  network connection refused. GitHub Actions runs ruff and the tests on every push and pull
  request, on Python 3.10 and the latest: `uvx --with-requirements tests/requirements.txt pytest`.
- **Page weight in the audit.** `advisor/scripts/weight.py` weighs every indexable page of the
  build, as files: what it loads at first (HTML, styles, scripts, the images not lazy-loaded),
  images too heavy or in PNG and JPEG where WebP or AVIF would do (once, with the pages that show
  them), a lazy-loaded hero, images below it loaded at once, images without width and height,
  images more than 2.5 times wider than shown, embeds. Image sizes are read from the files'
  headers: no image library. The hero is the post's own image, not an avatar before it. An image
  the stylesheet sizes by its class, or one already shown higher on the page, is not reported, and
  the pages of a paginated list (`/blog/page/2/`…) are one row.
- **PageSpeed Insights.** `kpi/scripts/pagespeed.py` tests the live pages, mobile and desktop, in
  parallel: every page of the sitemap, one per template (`--quick`), or one post after its
  deploy. It keeps the Lighthouse scores and lab metrics, the Core Web Vitals of real users (the
  page's and the whole site's), what slows the pages, and each page's history, so the next run
  reports what got slower. It signs in with the same Google credentials as GA4 and Search Console
  (enable the PageSpeed Insights API, then `kpi.py auth` once more: Montaigne now asks for the
  `openid` permission too); an API key, kept outside the repository, works as well. The time a fix
  would save is read from Lighthouse 13's insights too, and a fix that saves bytes says how many.
- **Core Web Vitals every month.** `kpi.py fetch` keeps the whole site's LCP, INP and CLS with the
  last complete month (`--no-speed` skips it); the report and the dashboard show them.
- **The traffic funnel.** The report and the dashboard show the month at a glance against the
  month before (users new and returning, engaged sessions, engagement time, views per session,
  scrolls to the end), the readers by kind of source, the referrers, and the pages of other sites
  that sent them, with the post each landed on.
- **The search funnel.** Each step against the month before: pages indexed, queries and pages
  with impressions, impressions, a visibility index (impressions times the CTR expected at their
  position), CTR against the expected one, clicks; queries, pages and impressions by position
  band; the visibility of each category; the pages whose CTR is far under their positions'; and
  how the readers search brings read. The expected CTR comes from the blog's own data where it has
  enough.
- **Tagged promotion links.** `social/scripts/utm.py` gives the post's link for each channel with
  `utm_source`, `utm_medium` and `utm_campaign` (the post's slug); the social skill uses them, and
  the Medium edition tags its links back to the blog (copy `medium_edition.rb` again). The report
  counts the readers of each campaign by channel, and a promoted post's channel by them.
- **Newsletter sign-ups.** The include `platforms/jekyll/_includes/montaigne-signup.html` sends a
  GA4 event when a reader signs up from a form or a subscribe link; the report counts the
  sign-ups by channel and post, with the conversion at every step from search impressions to
  sign-ups. `subscribe="…"` sets the newsletter's subscribe path (`/subscribe` for Substack;
  `subscribe=""` for Buttondown or a Mailchimp link). `kpi.py subscribers <export.csv>` keeps the
  newsletter's subscribers by month from the export of Substack, Buttondown or Mailchimp, counts
  only. New profile settings: `kpi.pagespeed_key`,
  `kpi.signup_event`.
- In the report's posts table, a promoted channel is shown once, with the readers its tagged
  links brought when they are more than those who landed on the post.
- **Index tracking.** `kpi.py index [--pending]` inspects every page of the live sitemap with
  Search Console's URL Inspection API (read-only): indexed or not, the reason, the last crawl and
  the canonical Google chose. Each check is kept in `<kpi.dir>/index.json` with every page's
  history, so the next check reports the pages newly indexed and the ones that dropped out, until
  the whole sitemap is on Google. `fetch` keeps the count of indexed pages with the last complete
  month, and the report shows it against the previous month.
- **KPI dashboard.** `kpi.py dashboard [--open]` writes `<kpi.dir>/dashboard.html`, a
  self-contained page of the stored months and the index: totals against the month before,
  indexed pages against the sitemap and over time, the pages left out by reason, one chart per
  measure, traffic sources, posts with their index status, and the actions they call for. It
  follows the system's light or dark setting.
- The hero image check accepts an image's own width and height: it reports a hero without a
  width, a height or the blog's class, not one whose size differs from `platform.image_attributes`.

## 0.1.3 — 2026-12-19

- **Blog audit.** `advisor/scripts/audit.py` checks the whole blog: the measured score and the
  on-page SEO check of every post, worst first; broken links across the built site (posts, pages,
  menus, footer), with the links a site refuses to automated clients listed apart to check by
  hand; duplicate titles and meta descriptions; orphan posts; stale posts with their aged
  passages; decaying posts from the KPIs. A finding on most posts is reported once, as a fix in
  the theme or the configuration.
- **Overlapping posts.** `advisor/scripts/overlap.py` finds pairs of published posts that cover
  the same topic and proposes to merge them, set them apart or link them, with the Search Console
  queries both appear for when the KPIs are stored. Parts of a series are never merged.
- **Refresh.** New skill `/montaigne:refresh <slug>`: finds what aged in a published post
  (versions, years, "currently", broken and redirected links, new related posts, queries the
  title and excerpt miss), researches the current facts, proposes each change with its source,
  and applies the approved ones in the author's voice. The modified date moves only for real
  changes; its front matter field is the new `platform.modified_key`.
- **Monthly KPIs.** New skill `/montaigne:kpi`: reads Google Analytics 4 and Search Console with
  read-only access (an OAuth desktop client or a service account, kept outside the repository)
  and writes `<kpi.dir>/YYYY-MM.json` and a report: totals against the previous month and last
  year, traffic sources by channel, per post views, reading time, scrolls to the end, search
  clicks, impressions, CTR, position and the sessions of the channels it was promoted on, decaying
  posts, and opportunities (low-CTR queries, pages ranking 8 to 20).
- The shared module reads the stored KPIs and the modified date, and finds aged passages; years
  from before a post was written are history, not aged.
- **Ruff** formats and lints the scripts, configured in `pyproject.toml`, in place of black, isort and flake8.
- The on-page SEO check finds the page in the sitemap of a development build, and `refresh`,
  `kpi` and the audit have their place in `/montaigne:blog`, the onboarding and the guides.

## 0.1.2 — 2026-12-18

- **Measured quality score.** `review/scripts/score.py` runs the scoring rubric's automated
  checks on a post's Markdown and gives each rubric item a measured cap: readability with the
  formula of the blog's language (Flesch, Flesch–Vacca, …), sentence, paragraph and section
  length, passive voice, heading levels, title and excerpt length, slug, internal links (broken
  ones included) and external links, bare URLs, generic anchor text, images, code blocks without a
  language, figures without a source, robots.txt. The review scores within the caps.
- **On-page SEO check.** A step of the review: `review/scripts/seo_check.py` checks the post's
  page in the built site (or the live page with `--url`): title and meta description present and
  within 30–60 and 70–160 characters, canonical, robots meta, robots.txt, sitemap, one H1 and the
  heading levels, broken links and anchors, images, Open Graph and Twitter tags, JSON-LD, `lang`,
  viewport, and the main keyword's placement. It recognises a site built by `jekyll serve`.
- **Fact check.** `review/scripts/fact_check.py` finds the claims with figures, dates, quotations
  or cited links, fetches their sources (PDFs included) into `<research.dir>/<slug>/sources/`, and
  shows the closest passages; the review gives each claim its verdict: verified, paraphrased, not
  found or unsourced. A claim its source does not support blocks publication.
- **Internal links, both ways.** `writer/scripts/internal_links.py` ranks the published posts by
  topic and proposes, for each, a paragraph and an anchor text in the draft, in the link form the
  blog already uses; it also lists the older posts that should link to the new one, which the
  review updates at publication.
- **Shared module** `scripts/montaigne_posts.py` for the scripts that read posts: front matter,
  prose blocks with file lines, code blocks (fenced and Liquid `highlight`), links in every Jekyll
  form, post URLs from the permalink, `published: false`, and fetching links.
- Title and description limits, broken links, canonical and H1 problems added to the rubric's
  priorities; the Jekyll platform guide explains how to build the site for the checks.
- **README and site:** four animated scenes (the pipeline, the install, the onboarding, the
  calendar), demo GIFs recorded on a real blog, commands in collapsible groups, an example review,
  and a FAQ, on GitHub and on the site's home page.

## 0.1.1 — 2026-12-17

- **Research starts from the author's input.** The planner asks for the author's angle and the
  sources they have in mind. The research skill collects them, with links and notes from the
  command's arguments and the conversation, in `<research.dir>/<slug>/seed.md` (which the
  author can also write by hand). The researcher fetches the author's links (`user_*.txt`),
  steers the search with the angle, and fills the "Your articles" and "Your notes" sections
  instead of leaving them empty. Running the research again keeps the author's entries; the
  writer fetches links added to `notes.md` afterwards.

## 0.1.0 — 2026-12-17

First version, extracted from the blog skills of [Code4Projects](https://code4projects.org)
and made generic.

- **Onboarding:** sets up a Jekyll blog by reading its configuration and posts; writes the
  profile (`.montaigne/profile.yml`) and the style guide (`.montaigne/style.md`).
- **Skills:** advisor, idea, planner, research (with the `researcher` subagent), writer,
  illustrator, review, calendar, style, social, medium-mirror, medium-importer, and `blog` as
  the entry point.
- **Channels:** X, Substack, LinkedIn, Instagram, Facebook and Medium, each enabled or disabled
  in the profile. Posts are prepared for a click: X composer pre-filled, Substack editor with
  the intro on the clipboard, LinkedIn and Facebook share pages.
- **Jekyll plugins:** `medium_edition.rb` (pages for Medium's importer) and `social_image.rb`
  (PNG link previews for SVG hero images).
- **Scripts** run with `uv`, their dependencies declared inline.
- **Documentation:** user guide, post pipeline and development guide, also published as a
  site on GitHub Pages.
- **Tested on a second blog** (Italian, book reviews), which added:
  - Jekyll detection for theme repositories whose `Gemfile` only says `gemspec`;
  - `platform.permalink`: post URLs follow the blog's permalink (e.g. `/:categories/:title/`)
    instead of always `/<slug>/`;
  - `illustrations.hero`: `svg` (drawn by the illustrator), `photo` (provided by the author) or
    `none`;
  - `<placeholders>` in the closing block, filled in for each post;
  - a "Publishing" section in the style guide for extra steps at publication, which the review
    skill follows;
  - the idea check ignores the stopwords of the blog's language (English and Italian) and matches
    the tags of published posts.
