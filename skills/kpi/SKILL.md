---
name: kpi
description: Use when the user wants the blog's monthly numbers — visits, reading time, traffic sources and promotion channels, Search Console clicks, impressions, CTR and position per post and query, posts losing traffic, search opportunities — from Google Analytics 4 and Search Console, or wants to connect them; when the user wants to know which pages Google has indexed or to track indexing until every page is on Google; or wants the KPI dashboard. Keeps each month so months can be compared.
---

# KPI — the blog's month in numbers

This skill reads Google Analytics 4 and Search Console, with read-only access, and writes a
monthly report. Each month is kept, so months can be compared; the decaying posts it finds
feed the refresh skill and the advisor. It also tracks which pages of the sitemap Google has
indexed, and draws the stored months and the index as a dashboard to look at every month.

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
indexed pages with the month (`--no-index` skips it): the index cannot be read back for a past
month, so each month keeps the count it had when it was fetched.

To see a stored month again, without calling Google:

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/kpi/scripts/kpi.py report --month 2026-11 [--json]
```

## Step 3 — Read the report with the author

The report has:

- **Totals**: sessions, users, views, engaged sessions, search clicks, impressions, CTR and
  position, against the previous month and the same month last year; and every stored month.
- **Traffic sources**: sessions by channel. Social networks are named from the session source
  (t.co and x.com are twitter, lnkd.in is linkedin…), the rest by GA4's channel group.
- **Posts**: views, reading time (engagement per view), the share of views that scrolled to the
  end, clicks, impressions, CTR, position, and the sessions by source that landed on the post.
  ★ marks a channel the post was promoted on (the roadmap's `distributed` flags), even when it
  brought nobody: that is how promotion is measured.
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
- pages of the sitemap not indexed → Step 4.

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
chart per measure for the stored months, the traffic sources, the posts with their index status,
and what to do next. Write it after every `fetch` and `index`.

## Rules

- Read-only: the skill never changes anything in Google Analytics or Search Console.
- Credentials and tokens stay outside the repository and are never shown or committed.
- Numbers come from the stored months only: never estimate a figure that is not there.
- The dashboard and the index stay in `kpi.dir`, out of git, like the months.
- A month that is not over is never stored; Search Console finalizes the last days of a month
  two or three days later.
