# Platform: Jekyll

What the Montaigne skills need to know to work on a Jekyll blog. Every skill
reads this file when the profile says `platform.name: jekyll`. Paths in `<>`
come from the profile (`platform.*`).

## Detection

A repository is a Jekyll blog when it has a `_config.yml` and Jekyll among its gems: the
`Gemfile` mentions `jekyll` or `github-pages`, or it only says `gemspec` and the `.gemspec`
depends on `jekyll` (a theme repository used as a blog), or `Gemfile.lock` lists `jekyll`. The onboarding reads `_config.yml` for
defaults: `title`, `url` + `baseurl`, `description`, `author`, and the plugins
in `plugins:`.

## Files

| What | Where |
| --- | --- |
| Published post | `<posts_dir>/YYYY-MM-DD-<slug>.md` |
| Draft | `<drafts_dir>/<slug>.md` (no date in the name) |
| Images and diagrams | `<images_dir>/<slug>-hero.svg`, `<images_dir>/<slug>-<concept>.svg` |
| Editorial calendar | `<roadmap>` (YAML list; see the calendar skill) |
| Series index (optional) | `<series_index>`, e.g. `_data/post_sidebar.yml` |

## Post URL

A post's public URL is `<blog.url>` followed by `platform.permalink` (copied from the
`permalink:` of `_config.yml`), with these placeholders resolved from the post:

| Placeholder | Value |
| --- | --- |
| `:slug`, `:title` | the file name without the date and `.md` (or the `slug:` front matter) |
| `:categories` | the post's categories, lowercased, joined with `/`; spaces stay, written `%20` in a URL |
| `:year`, `:month`, `:day` | from the date in the file name (or the `date:` front matter) |

Named permalinks: `pretty` is `/:categories/:year/:month/:day/:title/`, `date` (Jekyll's
default when `permalink:` is missing) is `/:categories/:year/:month/:day/:title:output_ext`.
If the site is built locally (`_site/`), check the result against it.

Example: permalink `/:categories/:title/`, categories `[Self Help]`, file
`2025-06-08-ego-nemico.md` → `<blog.url>/self%20help/ego-nemico/`.

## Front matter

YAML between `---` lines at the top of the file. The fields each blog requires
are in its style guide (`.montaigne/style.md`, section "Front matter"). Common
Jekyll fields:

- `layout: post`, `title`, `date` (optional: the file name carries it), `author`
- `slug`: used for the URL when the permalink includes `:slug`
- `image`: hero image, read by `jekyll-seo-tag` for `og:image` and `twitter:image`
- `excerpt`: summary, read by `jekyll-seo-tag` for the meta description
- `categories`, `tags`
- the series key named in the profile (`platform.series_key`), e.g. `post_series_id`
- the date of the last real change, named in the profile (`platform.modified_key`, default
  `last_modified_at`, which `jekyll-seo-tag` writes as `dateModified`). A dotted name such as
  `sitemap.lastmod` is a nested field: `sitemap:` then `lastmod:` under it. Montaigne reads it to
  find stale posts and writes it when a refresh changes what the reader learns.

## Markup

- **Internal links:** `{{ site.baseurl }}{% post_url YYYY-MM-DD-<slug> %}`, which follows any
  permalink, or the post's path (see "Post URL") through `relative_url`, as in
  `{{ "/<path>/" | relative_url }}`. Never the hard-coded domain, and never a bare `/<path>`
  when `_config.yml` sets a `baseurl`: copy what the blog's posts do.
- **Images:** `![Alt text]({{ site.baseurl }}/<images_dir>/<file>)`; with a `baseurl`, a bare
  `/<images_dir>/<file>` is broken. Kramdown attribute lists
  such as `{:width="760" height="400" .responsive_img}` go right after the image when the
  theme uses them: copy what the blog's existing posts do.
- **Liquid:** `{{ }}` and `{% %}` in a post are executed. To show them literally in a code
  block, wrap the block in `{% raw %}` … `{% endraw %}`.

## Publishing a draft

1. Move `<drafts_dir>/<slug>.md` to `<posts_dir>/YYYY-MM-DD-<slug>.md`, with the date from the
   roadmap entry's `scheduled` (or today).
2. Add the front matter flags the enabled channels need (for example `medium: true`, below).
3. Set the roadmap entry to `status: published`.
4. The post goes live when the site is built and deployed (usually commit and push).

## Merging two posts

When the advisor proposes to merge two overlapping posts, the merged post's URL must keep working:

1. Fold what only the merged post says into the kept post, and set the kept post's modified date.
2. Redirect the merged post's URL to the kept post. With the `jekyll-redirect-from` plugin (on
   the GitHub Pages allow list), add to the kept post's front matter:

   ```yaml
   redirect_from:
     - /<path of the merged post>/
   ```

   Without the plugin, ask the author before adding it to the `Gemfile` and `_config.yml`.
3. Delete the merged post's file, and point the blog's links to it at the kept post.

## Building the site for the checks

The review's on-page SEO check (`seo_check.py`) reads the post's page in the built site, so build
it first, with production URLs and the drafts:

```shell
JEKYLL_ENV=production bundle exec jekyll build --drafts
```

- `jekyll serve` (and a build without `JEKYLL_ENV=production`) writes `http://localhost:4000` in
  the canonical, og:url and JSON-LD: the check reports it and asks for a production build.
- A draft built with `--drafts` takes its date from the file: with a date in the permalink, the
  check finds the page by its slug.
- If `_config.yml` sets a `destination`, pass the folder with `--site <folder>`.
- When the site builds only in CI, check the live page after publishing:
  `seo_check.py <slug> --url <blog.url>/<path>/`.
- The blog audit (`audit.py`) reads the same build: every page of it, for the broken links and
  the duplicate titles and descriptions.

## Optional Jekyll plugins shipped with Montaigne

Montaigne ships two Jekyll plugins in `platforms/jekyll/_plugins/`. The onboarding offers to
copy them into the blog's `_plugins/`. Custom plugins run only when the site is built by the
blog's own workflow (GitHub Actions, Netlify, a local build): the classic GitHub Pages build
ignores them.

### `medium_edition.rb` — mirror posts on Medium

For each post with `medium: true` in its front matter, writes a copy at `/medium/<slug>/` made
for Medium's *Import a story* tool: SVG and WebP images become PNG, tables become PNG
screenshots, code blocks keep their line breaks, headings shift to Medium's two levels. Used by
the medium-mirror skill; needed when `channels.medium.mirror: true`.

Build requirements: `rsvg-convert` (librsvg), ImageMagick, and Google Chrome or Chromium.
In GitHub Actions, before the build step:

```yaml
- name: Install image converters
  run: sudo apt-get update && sudo apt-get install -y librsvg2-bin imagemagick

- name: Cache Medium images
  uses: actions/cache@v4
  with:
    path: .jekyll-cache/medium-images
    key: medium-images-${{ hashFiles('assets/img/**') }}
    restore-keys: medium-images-
```

(Chrome is already on GitHub's Ubuntu runners.)

### `social_image.rb` — PNG previews for SVG hero images

X, Substack, LinkedIn and Facebook do not show SVG images in link previews. For each post whose
`image:` is an SVG, renders a PNG copy at build time to `/assets/img/social/` and uses it for
`og:image`, `twitter:image` and the JSON-LD image of the post's page; listings keep the SVG.
Needs `medium_edition.rb` (it reuses its converter) and `rsvg-convert`. Recommended whenever the
illustrator draws SVG heroes and any social channel is enabled.

## The sign-up include shipped with Montaigne

`platforms/jekyll/_includes/montaigne-signup.html` sends the GA4 event `newsletter_signup` when a
reader submits a form inside an element marked `data-newsletter`, or clicks a link to the
newsletter's subscribe page (or inside `data-newsletter`). Copy it to the blog's `_includes/` and
include it once in the layout, before `</body>`:

```liquid
{% include montaigne-signup.html url="https://yourblog.substack.com" %}
```

`url` can also come from `_config.yml` (`montaigne: newsletter_url:`), and `event="…"` names
another event (then set `kpi.signup_event` to the same). The subscribe page is the address
followed by `/subscribe` (Substack); `subscribe="…"` gives another path, and `subscribe=""` makes the
address itself the subscribe page (Buttondown, a Mailchimp `eepurl.com` link); in `_config.yml`,
`montaigne: newsletter_subscribe:`. The settings travel as `data-` attributes of the script tag, so
the script is plain JavaScript. It works with gtag.js and with Google Tag
Manager, and in the classic GitHub Pages build (it is not a plugin). The kpi skill (Step 7)
reports the sign-ups by channel and by post.

## Images and page speed

The blog audit weighs every page of the build (`advisor/scripts/weight.py`). What it most often
finds on a Jekyll blog:

- **Images below the first screen loaded at once.** kramdown writes `<img>` without `loading`:
  add `loading="lazy"` to the images after the hero, in the Markdown
  (`![alt](src){: loading="lazy"}`) or for every post in the layout; never on the hero image,
  which is the Largest Contentful Paint.
- **Images without width and height**, so the page jumps while they load (CLS): add them in the
  attribute list (`{: width="760" height="400"}`), as `platform.image_attributes` does for the hero.
- **PNG and JPEG images of hundreds of KB:** WebP or AVIF weighs a third (`cwebp`,
  `magick in.png out.webp`); SVG for diagrams.
- **Images much wider than shown** (more than 2.5 times): resize them to twice the width they are
  shown at.

## Checks after a deploy

```shell
curl -s -o /dev/null -w "%{http_code}\n" <blog.url>/<slug>/
curl -s <blog.url>/<slug>/ | grep -oE '(og|twitter):image" content="[^"]*"'
uv run ${CLAUDE_PLUGIN_ROOT}/skills/kpi/scripts/pagespeed.py <slug>   # PageSpeed Insights, mobile and desktop
```
