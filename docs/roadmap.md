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

- **Q1. Tests and CI** for the scripts.

## Waiting for a decision

- **M1. Multilingual posts with `hreflang`.** Translate a post and link the language versions.
