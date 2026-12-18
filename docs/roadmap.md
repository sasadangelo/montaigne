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

- **S1. A measured quality score.** A script for `review` that runs the "Quick automated
  checks" of the scoring rubric: readability, heading levels, excerpt length, internal and
  external links, alt text, front matter. The review scores with its numbers instead of
  estimating them. The other SEO items build on it.
- **S2. SEO check on the built site.** After `jekyll build`, check what the post's page really
  carries: title, meta description, canonical link, Open Graph and Twitter tags, valid JSON-LD.
- **S3. Fact check.** In `review`: fetch every source the post cites and check that the claim
  is there; each claim is verified, paraphrased, not found or unsourced.
- **S4. Internal link suggestions.** The writer proposes links to the posts the blog already
  has, and lists the older posts that should link to the new one.

### Phase 3: SEO for the whole blog

- **A1. Blog audit.** In `advisor`: the S1 score of every post, orphan posts (no internal link
  points to them), stale posts.
- **A2. Overlapping posts.** Find pairs of published posts on the same topic that compete in
  search, and propose what to do: merge them, set them apart, or link them. Extends the duplicate
  check `idea` already runs on new ideas.
- **A3. Refresh an old post.** A skill that updates a published post: outdated facts and
  versions, broken links, new internal links, a better excerpt; it keeps the author's voice and
  updates `last_modified_at` only for real changes.
- **K1. Monthly KPIs from Google Analytics and Search Console.** A `kpi` skill that connects to
  the GA4 Data API and the Search Console API and writes a monthly report: visits and reading
  per post, traffic sources (including the channels the post was promoted on), clicks,
  impressions, CTR and position per post and per query, decay (posts losing clicks against the
  previous month and the same month last year) and opportunities (queries with many
  impressions and few clicks, pages ranking 8 to 20). Each month's figures are kept, so months
  can be compared; decaying posts feed A3 and the advisor. Google credentials stay outside the
  repository. Replaces A4 (decay from Search Console exports).

### Phase 4: robustness

- **Q1. Tests and CI** for the scripts.

## Waiting for a decision

- **M1. Multilingual posts with `hreflang`.** Translate a post and link the language versions.
