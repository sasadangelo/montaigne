---
name: advisor
description: Use when the user wants strategic advice about the blog — brainstorming on direction, identifying content gaps, prioritising topics, evaluating growth on channels, doing a periodic editorial review, auditing the whole blog (scores, SEO, broken links, duplicate titles and descriptions, orphan and stale posts), or finding published posts that overlap and compete in search.
---

# Advisor — strategy for the blog

This skill is a strategic thinking partner, not a task executor. It helps the author step back from individual posts and reason about the blog as a whole: what to focus on, where the gaps are, what the audience needs, and how to grow intentionally.

Activate this skill when the user asks questions like:
- "What should I focus on in the next few months?"
- "What is missing from my blog?"
- "How do I differentiate from other tech blogs?"
- "Is it worth investing more in this category?"
- "Give me a strategic review of my blog"
- "What are my content gaps?"
- "Audit the whole blog / Which posts need work? / Are there broken links?"
- "Do some of my posts compete with each other?"

---

## Step 1 — Load the full picture

Follow `${CLAUDE_PLUGIN_ROOT}/references/profile.md`, then read before any analysis:

1. The profile: the blog's identity (`blog.*`), the author (`author.bio`, `author.expertise`),
   the categories, and the channels, enabled and disabled.
2. The roadmap: the whole corpus and pipeline.
3. The strategy document named by `editorial_plan`, if any.
4. The status overview:

   ```shell
   uv run ${CLAUDE_PLUGIN_ROOT}/skills/calendar/scripts/roadmap.py show
   uv run ${CLAUDE_PLUGIN_ROOT}/skills/calendar/scripts/roadmap.py gaps
   ```

5. The monthly KPIs, if the kpi skill has stored any (`kpi.dir`, default `.montaigne/kpi`): the
   latest `YYYY-MM.md` report. Visits, search clicks, decaying posts and opportunities are facts
   to ground the advice in; without them, say that the advice rests on the corpus alone.

From this, extract:
- Total published posts by category
- Series: complete vs incomplete
- Time distribution: publishing cadence over the years
- Most recent activity: what topics have been covered in the last 12 months
- Pipeline: what is planned or in draft

---

## Step 2 — Identify the mode

Determine what kind of strategic question the user is asking. Match to one of these modes:

### Mode A: Editorial review
*"Do a review of my blog / Tell me the state of the blog"*
→ Run the full corpus analysis (Step 3) and produce the complete strategic report (Step 4).

### Mode B: Gap analysis
*"What am I missing? / Where am I weak?"*
→ Focus on Step 3c (gap analysis) and produce targeted recommendations.

### Mode C: Direction brainstorm
*"I don't know what to focus on / Give me ideas for upcoming posts"*
→ Combine corpus data with the author's background and current tech trends to suggest 5–10 concrete directions.

### Mode D: Channel strategy
*"Is it worth investing in Instagram? / How do I grow on LinkedIn?"*
→ Analyse the distribution gaps of the enabled channels, discuss each channel's strategy, and
whether a disabled channel is worth turning on (or an enabled one worth pausing). Changing a
channel is done in the profile (`/montaigne:onboarding`).

### Mode E: Series planning
*"I need to finish a series / I want to start a new series"*
→ Review incomplete series, assess effort vs value, suggest next steps.

### Mode F: Blog audit
*"Audit the blog / Which posts need work? / Are there broken links?"*
→ Run the audit (Step 6).

### Mode G: Overlapping posts
*"Do my posts compete with each other? / Should I merge some posts?"*
→ Run the overlap check (Step 7).

---

## Step 3 — Analysis framework

### a) Corpus health
- Posts per category (absolute and % of total)
- Series: list complete vs incomplete (incomplete = series with published posts but no clear final article)
- Publishing cadence: posts per year (from `scheduled` dates)
- Recency: categories not touched in 2+ years

### b) Author identity alignment
Compare the corpus with the author's background (`author.bio`, `author.expertise`) and the blog's
stated purpose (`blog.description`). Flag mismatches: categories with shallow or outdated
coverage against the author's actual depth, and expertise with no coverage at all.

### c) Gap analysis
Identify:
1. **Topic gaps** — areas the author clearly knows well (from bio and existing posts) but has no or thin coverage on the blog
2. **Depth gaps** — categories with only 1–2 posts that deserve a full series
3. **Recency gaps** — solid older series that are now outdated and could benefit from a refresh
4. **Audience gaps** — is there content for beginners AND intermediate readers in each category, or only one level?

### d) Differentiation
What makes this blog distinct from generic blogs on the same subjects? Look for it in the corpus
and the style guide: the author's first-hand experience, the format (series, depth), the
practical angle, the perspective. What could strengthen it further?

### e) Effort vs impact
For the pipeline (ideas/planned/draft items):
- Which items are quick wins (standalone posts, already known topics)?
- Which are high-impact but high-effort (new series, deep dives)?
- Which are low-value (trendy but off-brand, or already covered well)?

---

## Step 4 — Strategic report

Produce a structured report:

```
## Blog Strategic Review — [date]

### Corpus at a glance
| Category | Posts | Last post | Series |
|---|---|---|---|
| ... | N | YYYY-MM | complete / in progress / abandoned |

### Publishing cadence
[Year-by-year count. Trend: accelerating / stable / slowing]

### Strengths
- [What the blog does well, with evidence]

### Gaps and opportunities
#### 🔴 High priority (author authority + clear audience demand)
1. [Gap] — [Why it matters] — [Suggested approach]

#### 🟡 Medium priority (worth exploring)
1. [Gap] — ...

#### 🔵 Low priority or monitor
1. ...

### Incomplete series — recommended actions
| Series | Published | Status | Recommendation |
|---|---|---|---|

### Suggested focus for next 90 days
[3–5 concrete recommendations, ordered by priority]

### One thing to stop doing
[Something consuming energy without proportional value]

### One thing to start doing
[The single highest-leverage new direction]
```

---

## Step 5 — Brainstorm mode (Mode C)

If the user wants concrete topic ideas rather than a full report:

1. List the 5 most underserved topic areas given the author's expertise.
2. For each, suggest 3 specific post ideas with a one-line rationale.
3. Flag which ones could start a new series vs standalone.
4. Rank them by effort (L/M/H) × impact (L/M/H).

Present as a table:

```
| # | Topic idea | Series? | Effort | Impact | Why now |
|---|---|---|---|---|---|
```

---

## Step 6 — Blog audit (Mode F)

The review's measured checks run on every published post, and the built site is crawled once.
Build the site first, for production, so the pages carry the public URLs (see `PLATFORM.md`,
"Building the site for the checks"):

```shell
JEKYLL_ENV=production bundle exec jekyll build --drafts
uv run ${CLAUDE_PLUGIN_ROOT}/skills/advisor/scripts/audit.py
```

Options: `--offline` skips the external links (minutes saved on a large blog), `--site <dir>` for
another build folder, `--stale-months N` (default 24), `--json`, `--out <file>` to keep the
report. Without a build the on-page checks, the crawl and the duplicates are skipped.

The report has:

- **Site-wide issues**: a finding on at least half the posts (and five of them) comes from the
  theme or the configuration: one fix in a layout or in `_config.yml` clears it everywhere.
- **Broken links** across the whole site (posts, pages, menus, footer): internal targets missing
  from the build, external ones that answer 404/410 or whose domain does not exist. Links the
  site refuses to automated clients (403, 429, 999), timeouts and certificate errors are not
  called broken: they are listed in the JSON to open by hand.
- **Duplicate titles and meta descriptions** among indexable pages (paginated lists excluded).
- **Posts**, worst first: critical findings, then the rubric points the measured checks take
  away, with the main issues of each.
- **Orphan posts**: no other post or page links to them in its text.
- **Stale posts**: not updated for N months, with the passages most likely to have aged
  (versions, years, "currently") first.
- **Decaying posts**, from the latest month of KPIs.
- **Page weight**: every indexable page of the build, as files: what it loads at first (HTML,
  styles, scripts, the images not lazy-loaded) and what makes it heavy. Images too heavy, or PNG
  and JPEG where WebP or AVIF would do, are listed once with the number of pages that show them;
  each page lists its lazy-loaded hero (a later LCP), the images below it not lazy-loaded, images
  without width and height (layout shifts), images more than 2.5 times wider than shown, embeds,
  and a weight over 1 MB at first load. What the theme puts on most pages is reported once. The
  platform guide's "Images and page speed" says how to fix each on Jekyll; PageSpeed Insights
  measures the live pages (`/montaigne:kpi`, Step 6).

Turn it into a plan, not a dump. Group the work: first the site-wide fixes (one change, every
post), then the broken links, then the duplicates, then the posts to refresh (decaying first,
then stale with the most aged passages; each with `/montaigne:refresh <slug>`), then the
orphans (links from related posts: `internal_links.py <orphan>`, part 2), then the page weight
(the theme's fixes, then the images shown on most pages). Say how many posts
each step touches. Fix nothing without the author's go-ahead; when they agree, change the files
and show what changed.

## Step 7 — Overlapping posts (Mode G)

The idea skill checks a new idea against the roadmap; this checks the published posts against
each other:

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/advisor/scripts/overlap.py
```

Options: `--min 0.12` (lowest topic similarity), `--limit 15` (pairs per action), `--json`.

A pair is two posts close in topic, each among the other's closest posts. With stored KPIs, the
Search Console queries both pages appear for are the evidence that they compete
(cannibalization); without them the pairs come from the text alone: say so. For each pair the
script proposes:

- **Merge**: they say the same thing. Keep the stronger (more clicks, else longer, else newer),
  fold into it what only the other says, and redirect the other's URL to it
  (`redirect_from` in the kept post with jekyll-redirect-from; see `PLATFORM.md`). Remove the
  merged post from the roadmap's published list only with the author's consent.
- **Set apart**: they share a topic but can serve different searches. Give each its own angle
  and main keyword in the title and the excerpt (the terms only one of them uses are listed),
  and say in each, with a link, what the other covers. Parts of a series are never merged.
- **Link**: they complement each other; add the missing links (`internal_links.py`).

Read both posts of every merge and set-apart pair before you agree with the script: similar
words can hide different intents (a tutorial and a comparison). Present the pairs as a table
(pair, action, evidence, what to change) and apply a change only when the author approves it.

---

## Rules

- Be direct and honest. If the blog has been neglected in a category, say so.
- Ground every observation in actual data from the roadmap — no generic advice.
- Never suggest topics outside the author's stated expertise unless explicitly asked to explore new territory.
- The goal is personal growth + professional reputation + reader value. Keep all three in mind.
- This is a thinking-partner conversation — ask follow-up questions if the direction is unclear.
- Always end with a concrete next action the user can take today.
