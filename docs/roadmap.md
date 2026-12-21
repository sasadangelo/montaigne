# Roadmap

What comes next for Montaigne, approved item by item. Each item becomes one or more releases
and moves to the [changelog](https://github.com/sasadangelo/montaigne/blob/main/CHANGELOG.md) when it ships.

## Approved

### Phase 1: the README

- ✅ **R1. Animated scenes.** Four looping SVG scenes in Montaigne's own style, with the navy
  and gold of the badges: the hero (from an idea to a post ready on every channel), the
  install, the onboarding and the calendar. CSS-only animation, so GitHub shows them as plain
  images; `assets/readme/build.py` builds them from a timeline.
- ✅ **R2. Demo GIFs.** Recorded from real sessions on a real blog: `/montaigne:blog`, an idea
  evaluated with `/montaigne:idea`, and `/montaigne:calendar`.
- ✅ **R3. A new README layout.** What you get, the demos, commands in collapsible groups, "How
  a post is made" with an example review scorecard, the calendar, a FAQ.
- ✅ **R4. The same changes on the site.** The home page of the
  [Montaigne site](https://sasadangelo.github.io/montaigne/) has the scenes, the demo GIFs and
  the README's sections, with the commands and the FAQ in collapsible groups. GitHub Pages
  serves only the `docs/` folder, so the scenes and the GIFs live in `docs/assets/`, where the
  README shows them from too.

### Phase 2: SEO for one post

- ✅ **S1. A measured quality score.** `review/scripts/score.py` runs the "Quick automated
  checks" of the scoring rubric on the Markdown: readability (with the formula of the blog's
  language), sentence and paragraph length, passive voice, heading levels, title and excerpt
  length, slug, internal and external links, images and alt text, code blocks, figures without a
  source, robots.txt. Each rubric item gets a measured cap, and the review scores within it
  instead of estimating.
- ✅ **S2. On-page SEO check on the built site.** A step of the review: after
  `JEKYLL_ENV=production jekyll build --drafts`, `review/scripts/seo_check.py` checks the post's
  page: title (30–60 characters) and meta description (70–160) present, canonical, robots meta,
  robots.txt and sitemap, exactly one H1 with H2 under H1 and H3 under H2, broken internal and
  external links and anchors, images (alt, size, lazy loading), Open Graph and Twitter tags with
  an og:image social sites can show, valid JSON-LD with one BlogPosting, `lang`, viewport, and
  where the main keyword appears.
- ✅ **S3. Fact check.** In `review`: `review/scripts/fact_check.py` fetches every source the post
  cites, saves its text in the research bundle, and finds the passages closest to each claim;
  the review gives each claim its verdict: verified, paraphrased, not found or unsourced.
- ✅ **S4. Internal link suggestions.** `writer/scripts/internal_links.py`: the writer links the
  draft to the closest published posts, with a paragraph and an anchor text for each link, and
  the review adds links to the new post from the older posts at publication.

### Phase 3: SEO for the whole blog

- ✅ **A1. Blog audit.** In `advisor`: `advisor/scripts/audit.py` runs the S1 score and the S2
  check of every post, and crawls the built site once: broken links across the whole blog
  (internal and external, menus and footer included; sites that refuse automated clients are
  listed to check by hand), duplicate titles and meta descriptions (paginated lists excluded),
  orphan posts (no internal link points to them), stale posts with their aged passages, and the
  decaying posts of K1. Findings on most posts are reported once, as site-wide fixes.
- ✅ **A2. Overlapping posts.** `advisor/scripts/overlap.py` finds pairs of published posts on the
  same topic (each among the other's closest posts) and proposes what to do: merge them, set them
  apart, or link them. With K1's data, the queries both pages appear for are the evidence that
  they compete. Extends the duplicate check `idea` already runs on new ideas.
- ✅ **A3. Refresh an old post.** The `refresh` skill updates a published post: outdated facts
  and versions, broken and redirected links, new internal links, a better excerpt for the
  queries it appears for. `refresh/scripts/refresh.py` gathers what aged; the skill keeps the
  author's voice and updates the modified date (`platform.modified_key`, default
  `last_modified_at`) only for real changes.
- ✅ **K1. Monthly KPIs from Google Analytics and Search Console.** The `kpi` skill connects to
  the GA4 Data API and the Search Console API, read-only, and writes a monthly report: visits and
  reading per post, traffic sources (including the channels the post was promoted on), clicks,
  impressions, CTR and position per post and per query, decay (posts losing clicks against the
  previous month and the same month last year) and opportunities (queries with many
  impressions and few clicks, pages ranking 8 to 20). Each month's figures are kept, so months
  can be compared; decaying posts feed A3 and the advisor. Google credentials stay outside the
  repository. Replaces A4 (decay from Search Console exports).

### Phase 4: robustness

- ✅ **Q1. Tests and CI** for the scripts: pytest on a fixture blog with Google faked and no network, and
  GitHub Actions running ruff and the tests on every push.

### Phase 5: performance and the reader's funnel

- ✅ **P1. PageSpeed and Core Web Vitals.** Every page, because what slows a page down is often its
  own: the layout is shared, the images and embeds are not.
  - *Every page, locally:* the audit reads every page of the built site and checks what makes it
    heavy: each image's weight and format (PNG or JPEG where WebP or AVIF would do), its real size
    against the size it is shown at, `width` and `height` missing (layout shifts), the hero image
    lazy-loaded (a slower LCP) or the images below the fold not lazy-loaded, and the weight of the
    whole page. Fast, free, no page left out.
  - *Every page, with PageSpeed Insights:* the API on the live pages, mobile and desktop, in
    parallel: the Lighthouse scores and lab metrics, and the Core Web Vitals of real Chrome users
    (LCP, INP, CLS at the 75th percentile) where the page has enough traffic. A monthly sweep of
    the whole blog, with each page's history; a quick run on one page per template as an option.
    The API needs a public URL, so the review checks a post after the deploy, not the draft.
  - *The whole site:* the field data of the origin in the monthly KPI report and the dashboard, to
    see a regression even on pages with too little traffic for their own data.
  - An API key (for the quota of a full sweep) stays outside the repository, like the Google
    credentials.
- ✅ **K2. The traffic funnel.** The month at a glance in the KPI report and the dashboard: sessions,
  views, users (new and returning), engaged sessions, engagement time, views per session, scrolls
  to the end. Then where the readers come from: direct (its volume), referral (volume by source,
  then the page that sent each click, from GA4's page referrer, and the post it landed on: every
  Medium article that brings readers, for example), and search from Google.
- ✅ **K3. The search funnel.** Each step against the month before: pages indexed against the
  sitemap; ranking as a distribution of queries, pages and impressions by position band (top 3,
  4–10, 11–20, 21–50, beyond), with a visibility index (impressions weighted by the CTR expected at
  each position) for the whole blog and for each category, to show which area grows and where to
  work; impressions; CTR against the CTR expected at the page's position, built from the blog's own
  data, so the pages whose title or description lose clicks go to `refresh`; clicks; and the
  interest of the readers search brings (engagement time, scrolls, views per session).
- ✅ **K4. Tagged promotion links.** The `social` skill, the Medium mirror and the newsletter add UTM
  parameters (`utm_source`, `utm_medium`, `utm_campaign` = the post's slug) to the links they
  prepare, so the readers they bring are counted on their channel instead of in direct traffic,
  and the funnel can tell which promotion works.
- ✅ **K5. Newsletter sign-ups, the end of the funnel.** A sign-up event on the blog (a Jekyll
  include on the subscribe form or link, marked as a key event in GA4), reported by source and by
  post: which channels and which posts bring subscribers, and the conversion rate at every step
  of the funnel. Optionally, the subscriber count from the newsletter platform's export.

## Waiting for a decision

- **M1. Multilingual posts with `hreflang`.** Translate a post and link the language versions.
