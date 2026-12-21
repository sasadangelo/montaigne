---
name: kpi
description: Use when the user wants the blog's monthly numbers — visits, reading time, the traffic funnel and where readers come from (down to the page that sent them), the search funnel (position bands, visibility by category, CTR against the expected one), promotion channels and tagged links, newsletter sign-ups and the conversion at each step, Search Console clicks, impressions, CTR and position per post and query, posts losing traffic, search opportunities — from Google Analytics 4 and Search Console, or wants to connect them; when the user wants to know which pages Google has indexed or to track indexing until every page is on Google; when the user wants PageSpeed Insights or the Core Web Vitals of the blog's pages; or wants the KPI dashboard. Keeps each month so months can be compared.
---

# KPI — the blog's month in numbers

This skill reads Google Analytics 4 and Search Console, with read-only access, and writes a
monthly report. Each month is kept, so months can be compared; the decaying posts it finds
feed the refresh skill and the advisor. It also tracks which pages of the sitemap Google has
indexed, measures the live pages with PageSpeed Insights, and draws the stored months, the index
and the speed as a dashboard to look at every month.

The script: `${CLAUDE_PLUGIN_ROOT}/skills/kpi/scripts/kpi.py`, run from the blog's repository
with `uv run`.

## Step 0 — Load the blog profile

Follow `${CLAUDE_PLUGIN_ROOT}/references/profile.md`. The settings are in the profile's `kpi`
section:

```yaml
kpi:
  ga4_property: "123456789"           # GA4 property ID (numbers only)
  search_console: "sc-domain:example.com"   # or the URL-prefix property, e.g. https://example.com/
  credentials: ~/.config/montaigne/google/credentials.json   # outside the repository
  pagespeed_key: ~/.config/montaigne/google/pagespeed-key.txt # PageSpeed Insights API key (Step 6)
  signup_event: newsletter_signup     # the GA4 event of a newsletter sign-up (Step 7)
  dir: .montaigne/kpi                 # the monthly figures (add it to .gitignore)
```

One of `ga4_property` and `search_console` is enough; with both the report is complete.

## Step 1 — Connect, once

Skip this step when `kpi.py check` already works.

**Credentials never go in the repository.** The script refuses a credentials file inside it,
and keeps the sign-in token next to the credentials file, readable only by the user. Never
read, print or copy the contents of these files; never commit them.

Walk the author through one of the two ways:

**A. OAuth client (simplest for one person)**

1. In Google Cloud Console, create a project (or pick one), and enable the *Google Analytics
   Data API*, the *Google Analytics Admin API* (only to list the properties) and the *Google
   Search Console API*.
2. *APIs & Services → OAuth consent screen*: External, add the author as a test user.
3. *Credentials → Create credentials → OAuth client ID → Desktop app*; download the JSON to
   `~/.config/montaigne/google/credentials.json`.
4. Sign in. The command opens the browser and waits, so the author runs it in their own
   terminal (in Claude Code, prefix it with `!`):

   ```shell
   uv run ${CLAUDE_PLUGIN_ROOT}/skills/kpi/scripts/kpi.py auth
   ```

   The scopes asked are read-only: `analytics.readonly` and `webmasters.readonly`.

**B. Service account (for automation)**

1. Same project and APIs as above. *Credentials → Create credentials → Service account*, then
   *Keys → Add key → JSON*; save it as `~/.config/montaigne/google/credentials.json`.
2. Give the service account's e-mail read access: GA4 *Admin → Property access management →
   Viewer*; Search Console *Settings → Users and permissions → Add user* (Restricted).

Another location works too: set `kpi.credentials`, or the environment variable
`MONTAIGNE_GOOGLE_CREDENTIALS`.

Then:

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/kpi/scripts/kpi.py check
```

It lists the GA4 properties and Search Console sites the credentials can read. Write the right
ones in the profile's `kpi` section (ask the author which, if several). If `check` notes that
`kpi.dir` is not ignored by git, offer to add it to `.gitignore`: the figures are the author's
private data.

## Step 2 — Read a month

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/kpi/scripts/kpi.py fetch                    # the last complete month
uv run ${CLAUDE_PLUGIN_ROOT}/skills/kpi/scripts/kpi.py fetch --month 2026-11
```

It also reads the previous month and the same month last year when they are not stored, to
compare with (`--no-compare` reads only the month). Each month goes to `<kpi.dir>/YYYY-MM.json`
with its analysis; the report to `<kpi.dir>/YYYY-MM.md`. Search Console keeps 16 months of
data: older months cannot be read later, so a monthly habit pays.

For the last complete month, `fetch` also checks the index (Step 4) and keeps the count of
indexed pages with the month (`--no-index` skips it), and reads the Core Web Vitals of the whole
site from PageSpeed Insights (Step 6; `--no-speed` skips it): neither can be read back for a past
month, so each month keeps what they were when it was fetched.

To see a stored month again, without calling Google:

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/kpi/scripts/kpi.py report --month 2026-11 [--json]
```

## Step 3 — Read the report with the author

The report has:

- **Totals**: sessions, users, views, engaged sessions, search clicks, impressions, CTR and
  position, against the previous month and the same month last year; and every stored month.
- **The traffic funnel**: the month at a glance against the month before (sessions, views,
  users new and returning, engaged sessions, engagement time and views per session, scrolls to
  the end); then where the readers come from: direct, search (and how much of it Google),
  referral, social, email; by channel (t.co and x.com are twitter, lnkd.in is linkedin…); the
  referrers by source; and the pages of other sites that sent readers, with the post each one
  landed on (every Medium article that brings readers, for example).
- **The search funnel**, each step against the month before: pages indexed against the
  sitemap, queries and pages with impressions, impressions, the visibility index, CTR against the
  CTR expected at the blog's positions, clicks. Then the queries, pages and impressions by
  position band (top 3, 4–10, 11–20, 21–50, beyond); the visibility index of each category
  (impressions times the CTR expected at their position: it grows with impressions and with
  better positions, and shows which area grows); the pages that lose clicks (a CTR under 60% of
  what their positions get on this blog); and how the readers search brings read. The expected
  CTR is the blog's own at the positions with at least 500 impressions over the stored months, a
  typical web-wide one elsewhere.
- **Core Web Vitals**: the whole site's LCP, INP and CLS for real Chrome users (Step 6).
- **Posts**: views, reading time (engagement per view), the share of views that scrolled to the
  end, clicks, impressions, CTR, position, and the sessions by source that landed on the post.
  ★ marks a channel the post was promoted on (the roadmap's `distributed` flags), even when it
  brought nobody: that is how promotion is measured. When the post's links were tagged, the
  readers the tagged links brought count for their channel.
- **Promotion**: the readers of the tagged links (`utm_campaign` = the post's slug), by post and
  channel, with the engaged ones. The social skill, the Medium edition and the newsletter tag
  their links.
- **Newsletter sign-ups** (Step 7): by channel and by post, with their rate, and the funnel from
  search impressions to sign-ups with the conversion at every step.
- **Decaying posts**: clicks down at least 25% against the previous month or the same month
  last year (from at least 10 clicks); both at once comes first.
- **Opportunities**: queries with many impressions and few clicks (the title or the excerpt
  does not answer them), and pages ranking 8 to 20 (close to the first page).

Do not paste the report back: say what it means. Three to five findings, with numbers: what
grew, what fell and why it may have, which channels bring readers and which promotion did not.
Then the actions, each with its skill:

- a decaying post → `/montaigne:refresh <slug>`;
- a low-CTR query → a title or excerpt that answers it (refresh, Step 4);
- a page ranking 8–20 → links from related posts (`internal_links.py <slug>`, part 2) and a
  refresh;
- two pages appearing for the same queries → the advisor's overlap check;
- a channel that brings nobody → the advisor's channel strategy;
- pages of the sitemap not indexed → Step 4;
- a page that loses clicks (CTR far under its positions') → a title and a description that answer
  its queries (`/montaigne:refresh <slug>`);
- a category whose visibility falls → its posts first, for refresh and internal links;
- a referring page that brings readers → a link back to it from the post, or more of that kind;
- Core Web Vitals not good → Step 6 and the audit's page weight (`/montaigne:advisor`);
- no sign-up recorded → Step 7.

Then write the dashboard (Step 5) and give the author its path.

## Step 4 — Track the index

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/kpi/scripts/kpi.py index              # every page of the sitemap
uv run ${CLAUDE_PLUGIN_ROOT}/skills/kpi/scripts/kpi.py index --pending    # only the ones not indexed yet
```

The pages to index are the URLs of the live sitemap (named in robots.txt, else `/sitemap.xml` or
`/sitemap_index.xml`). Each is inspected with Search Console's URL Inspection API: on Google or
not, the reason (crawled but not indexed, discovered but not indexed, noindex, redirect, 404…),
the last crawl, and the canonical Google chose. Every check is kept in `<kpi.dir>/index.json`,
with each page's history, so the next check says what changed: pages newly indexed, pages that
dropped out. The quota is 2,000 inspections a day per property, and each takes a few seconds:
a full check of a few hundred pages takes minutes, so run it in the background.

When the author has requested indexing of pages, `index --pending` every few days tracks them
until every page is indexed; the report says when the tracking can stop. Read the pages left
out with the author:

- a page that should not be in the sitemap (a tag page, a redirect) → take it out of the sitemap;
- a page that should be indexed and is missing from the sitemap → add it to the sitemap;
- crawled but not indexed → request indexing in Search Console (about 10 a day), links from
  related posts (`internal_links.py`), and the advisor's audit and overlap check for the thin
  or overlapping ones;
- a canonical other than the page itself → Google takes another URL for the same content: find
  out why (a duplicate, a mirror without a canonical to the blog).

## Step 5 — The dashboard

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/kpi/scripts/kpi.py dashboard [--open]
```

It writes `<kpi.dir>/dashboard.html`, one self-contained page (nothing loaded from the web, the
figures stay on the author's machine): the latest month's totals against the month before, the
indexed pages against the sitemap, the index at every check, the pages left out by reason, one
chart per measure for the stored months (search visibility and sign-ups included), the reader's
funnel, where the readers come from and the pages that sent them, the search funnel, the speed
(the site's Core Web Vitals, the slowest pages), the posts with their index status, and what to
do next. Write it after every `fetch`, `index` and `pagespeed.py`.

## Step 6 — PageSpeed Insights

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/kpi/scripts/pagespeed.py               # every page of the sitemap
uv run ${CLAUDE_PLUGIN_ROOT}/skills/kpi/scripts/pagespeed.py --quick       # one page per template
uv run ${CLAUDE_PLUGIN_ROOT}/skills/kpi/scripts/pagespeed.py <slug or URL> # one page
uv run ${CLAUDE_PLUGIN_ROOT}/skills/kpi/scripts/pagespeed.py report        # the last results again
```

Each page is tested on PageSpeed Insights, mobile and desktop, several at a time (`--workers 4`,
`--strategy mobile`): the Lighthouse scores and lab metrics of one load (LCP, CLS, Total Blocking
Time), the Core Web Vitals of real Chrome users over 28 days (LCP, INP, CLS at the 75th
percentile) when the page has enough traffic for its own, the whole site's, and what slows the
page down. Each page's history is kept in `<kpi.dir>/pagespeed.json`, so the next run reports
what got slower. A test takes 10–30 seconds: a sweep of a few hundred pages takes minutes, so
run it in the background. Do the full sweep once a month, after `fetch`; `--quick` (the home page,
the newest post, another page) between sweeps; one page after a deploy (the review does it).

The tests use the same Google credentials as GA4 and Search Console (`kpi.credentials`), on the
project's quota: without them the quota is shared with everyone and often used up. Walk the author
through it once:

1. In the same Google Cloud project, enable the *PageSpeed Insights API* (*APIs & Services →
   Library*).
2. Sign in again, once, with `kpi.py auth` in a terminal: Montaigne now asks for the `openid`
   permission too, which PageSpeed needs. A sign-in from before keeps working for GA4 and Search
   Console, not for PageSpeed.

An API key does the same, for whoever prefers it: *Credentials → Create credentials → API key*,
restricted to the PageSpeed Insights API, saved alone in `~/.config/montaigne/google/pagespeed-key.txt`
(or `MONTAIGNE_PAGESPEED_KEY`); when there is one it is used. Never read, print or commit it.

Read the results with the author: the whole site's Core Web Vitals first (good: LCP up to 2.5 s,
INP up to 200 ms, CLS up to 0.1), then the slowest pages, what slows most pages (a fix in the
theme), and the pages that got slower. The audit's page weight (`/montaigne:advisor`, the blog
audit) finds the heavy images and the lazy-loaded heroes behind them, page by page.

## Step 7 — Newsletter sign-ups

The end of the funnel: a reader who subscribes. The blog sends a GA4 event when a reader signs
up, and the report counts it by channel and by post.

1. Copy `${CLAUDE_PLUGIN_ROOT}/platforms/jekyll/_includes/montaigne-signup.html` to the blog's
   `_includes/` and include it once in the layout, before `</body>`, with the newsletter's
   address (for Substack, the publication's URL):

   ```liquid
   {% include montaigne-signup.html url="https://yourblog.substack.com" %}
   ```

   It sends `newsletter_signup` when a form inside an element with `data-newsletter` is submitted,
   or when a link to the newsletter's subscribe page (or inside `data-newsletter`) is clicked. Add
   `data-newsletter` to the blog's subscribe box. An iframe embed cannot be seen from the page: a
   form or a link can. Show the author the change to the layout before making it.

   The subscribe page is the address followed by `/subscribe` (Substack). For another platform,
   `subscribe="…"` gives the path, and `subscribe=""` makes the address itself the subscribe page:
   Buttondown (`url="https://buttondown.com/name" subscribe=""`), a Mailchimp short link
   (`url="http://eepurl.com/xxxx" subscribe=""`).
2. In GA4: *Admin → Events*, mark `newsletter_signup` as a key event (it appears after the first
   one is sent).
3. Another event name: set `kpi.signup_event` and pass `event="…"` to the include.

A click on a subscribe link counts the readers who went to subscribe, not who confirmed: for the
real count, import the newsletter's export from time to time (Substack: *Settings → Subscribers
→ Export*; Buttondown: *Subscribers → Export*; Mailchimp: *Audience → Export audience*, the
subscribed members' file). The import reads the date a reader subscribed from the export's date
column (`created_at`, Mailchimp's `CONFIRM_TIME` or `OPTIN_TIME`, Buttondown's `creation_date`, and
other common names), and says how many rows had no date:

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/kpi/scripts/kpi.py subscribers ~/Downloads/subscribers.csv
```

Only the counts by month are kept (`<kpi.dir>/subscribers.json`), never an address; the report
shows the new subscribers and the total with the month's sign-ups. Tell the author to delete the
export after the import.

## Rules

- Read-only: the skill never changes anything in Google Analytics or Search Console.
- Credentials, tokens and the PageSpeed key stay outside the repository and are never shown or
  committed.
- The newsletter's export holds the subscribers' addresses: never read it into the conversation;
  the script keeps only the counts.
- Numbers come from the stored months only: never estimate a figure that is not there.
- The dashboard, the index, the PageSpeed results and the subscribers' counts stay in `kpi.dir`,
  out of git, like the months.
- A month that is not over is never stored; Search Console finalizes the last days of a month
  two or three days later.
