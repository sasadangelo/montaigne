---
name: medium-mirror
description: Use after a post is published and deployed on the blog, when the user wants to mirror it on Medium.com — checks the post's Medium edition page (/medium/<slug>/), gives the import URL and the manual cleanup checklist, and marks the roadmap as distributed on Medium.
---

# Medium mirror — republish a post on Medium

The post is published on the blog first and mirrored on Medium afterwards, with Medium's
**Import a story** tool on a page made for it: the Medium edition.

## Step 0 — Load the blog profile

Follow `${CLAUDE_PLUGIN_ROOT}/references/profile.md`. This skill needs:

- `channels.medium.enabled` and `channels.medium.mirror` both `true`. Otherwise tell the user
  that mirroring is off in the profile (they can turn it on with `/montaigne:onboarding`) and
  stop;
- a Jekyll blog with `_plugins/medium_edition.rb` (see the platform guide, "Optional Jekyll
  plugins"). If the file is missing, offer to install it as the onboarding does, and stop until
  it is deployed.

Below, `<blog.url>` is the profile's `blog.url`.

## How the Medium edition works

`_plugins/medium_edition.rb` writes `<blog.url>/medium/<slug>/` at build time for every
post with `medium: true` in its front matter (the review skill adds the flag when it publishes a post).
The page is built for Medium's importer, whose limits were found by testing in December 2026:

| Medium's importer | What the Medium edition does |
| --- | --- |
| Drops SVG and WebP images | Converts them to PNG (GIF for animated WebP) in `/medium/img/` |
| Drops tables | Renders each table as a complete PNG with headless Chrome |
| Drops Rouge's highlighted code, and newlines in `<pre>` | Plain `<pre>` with `<br>` line breaks |
| Has two heading sizes, `<h3>` and `<h4>` | Shifts `<h2>`→`<h3>`, `<h3>`→`<h4>` |
| Follows `<link rel="canonical">` and takes the images from there | No canonical link; the page is `noindex` instead |
| Caches every URL it has imported | Add a query string (`?r=…`) to import again |

The links back to the blog are made absolute and tagged (`utm_source=medium`,
`utm_medium=referral`, `utm_campaign=<slug>`), so the readers the Medium story sends are counted
on Medium in the kpi skill's report, by post. A copy of `medium_edition.rb` older than this needs
the plugin copied again to tag them.

What no markup can fix, so it stays manual in the Medium draft: an empty line after each heading,
two empty lines after each quote, an empty code block after each code block, and the canonical link.
Do not spend time testing new markup variants for these.

Image conversion is cached in `.jekyll-cache/medium-images/` (and in the CI cache, when the build
workflow keeps it), so only new or changed images are converted.

## Step 1 — Find the post

1. Locate the post in the posts folder by slug or title, and its entry in the roadmap.
2. It must have `status: published`. If it is still a draft, stop: the post goes on the blog first.
3. If `distributed.medium` is already `true`, tell the user the post is already on Medium and ask before going on.
4. If the post came from Medium (medium-importer skill), it is already there: stop.

## Step 2 — Check the flag

If the front matter has no `medium: true`, add it after `author:` and tell the user that the page
appears only after commit, push, and deploy. Commit and push only when the user asks.

## Step 3 — Check the live page

Once the deploy is done, check the page with `curl`:

```shell
curl -s -o /dev/null -w "%{http_code}\n" <blog.url>/medium/<slug>/
curl -s <blog.url>/medium/<slug>/ | grep -cE '<h3>|<h4>'          # headings
curl -s <blog.url>/medium/<slug>/ | grep -c '<blockquote'        # quotes
curl -s <blog.url>/medium/<slug>/ | grep -c '<pre>'              # code blocks
curl -s <blog.url>/medium/<slug>/ | grep -cE '<table|\.svg"|\.webp"'  # must be 0
```

- The page must answer `200`.
- No `<table>`, `.svg`, or `.webp` may be left. If any are, read the build log for the lines that
  start with `Medium edition:` (on GitHub Actions: `gh run view <id> --log | grep "Medium edition"`):
  a converter or Chrome was missing, or failed.

## Step 4 — Hand over the import

Give the user:

1. **Import URL:** Medium → *Import a story* → `<blog.url>/medium/<slug>/?r=<YYYYMMDDHHMM>`
   (the query string avoids Medium's cache when the post is imported again).
2. **Cleanup checklist**, with the counts from Step 3:
   - delete the empty line after each heading (N headings);
   - delete the two empty lines at the end of each quote (N quotes);
   - delete the empty code block after each code block (N code blocks);
   - *Story settings → Advanced settings → Customize canonical link*: `<blog.url>/<slug>/`.
     Required: without it Medium is the original for search engines.

## Step 5 — Mark as distributed

When the user confirms the story is published on Medium, set `distributed.medium: true` on the post's
entry in the roadmap (see the calendar skill, "Mark as distributed").

The `medium: true` flag stays in the front matter after the import: the page is harmless (`noindex`,
linked from nowhere) and stays ready for a new import.

## Periodic cleanup

When the user asks to clean up the Medium editions:

1. List the posts with `medium: true` whose roadmap entry has `distributed.medium: true`:
   ```shell
   grep -l '^medium: true' <posts_dir>/*.md
   ```
2. Show the list and ask which ones to clean (default: all of them).
3. Remove `medium: true` from their front matter. With the next deploy their `/medium/<slug>/` pages
   and images disappear. Commit and push only when the user asks.

## Import again

To import a post again (for example after updating it), add `medium: true` back to its front matter,
commit, push, and wait for the deploy: the page is regenerated from the current post. Then go on from
Step 3, with a new `?r=` value in the import URL.

## Rules

- Never mirror a post that is not published and deployed on the blog.
- Never add a canonical link to the Medium edition: Medium would take the images from the original article.
- Commit and push only when the user asks.
