# Platform: Jekyll

What the Montaigne skills need to know to work on a Jekyll blog. Every skill
reads this file when the profile says `platform.name: jekyll`. Paths in `<>`
come from the profile (`platform.*`).

## Detection

A repository is a Jekyll blog when it has a `_config.yml` and a `Gemfile` that
mentions `jekyll` (or `github-pages`). The onboarding reads `_config.yml` for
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

## Markup

- **Internal links:** `{{ site.baseurl }}/<slug>/` (or `{% post_url YYYY-MM-DD-<slug> %}`),
  never the hard-coded domain, so the link works with any `baseurl`.
- **Images:** `![Alt text]({{ site.baseurl }}/<images_dir>/<file>)`. Kramdown attribute lists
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

## Checks after a deploy

```shell
curl -s -o /dev/null -w "%{http_code}\n" <blog.url>/<slug>/
curl -s <blog.url>/<slug>/ | grep -oE '(og|twitter):image" content="[^"]*"'
```
