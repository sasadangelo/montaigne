# Changelog

## 0.1.0 (unreleased)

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
