# Changelog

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
