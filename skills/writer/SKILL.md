---
name: writer
description: Use when the user wants to write a new blog post — takes the plan from the planner (and the research bundle when there is one) and produces the complete draft in the blog's format, following the blog's style guide.
---

# Writer — draft a post

This skill writes the complete draft of a post, from a plan, in the blog's own style.

## Step 0 — Load the blog profile

Follow `${CLAUDE_PLUGIN_ROOT}/references/profile.md`. Read the style guide (`style.guide`) in
full, and `style.reference` when it exists: every rule in them applies to the draft. Read the
platform guide for the markup of links, images and front matter.

## Step 1 — Load the context

1. Take the post plan from the conversation, or ask the user to paste it.
2. If the post belongs to a series, read 1–2 adjacent posts to match their tone and get the
   cross-references right.
3. **Research bundle:** if `<research.dir>/<slug>/notes.md` exists, read it, `seed.md`, and the
   articles in `articles/`. Read the author's input first: `seed.md`, the "Your articles and
   resources" and "Your notes" sections, and the `user_*.txt` articles. It takes precedence: the
   author's angle is the post's thesis, their experience its examples. If the author added a
   link to `notes.md` after the research and no `user_*.txt` holds it, fetch it now. Then use
   the reference articles' data (with sources), technical points and competitor gaps. If there
   is no bundle, write from the plan and your own knowledge without mentioning it.

## Step 2 — Write the draft

Produce the complete file: front matter and full body.

- **Template:** follow the style guide's "Post template" exactly: front matter fields, hero image
  line, sections, and the closing. Write in `blog.language`.
- **Closing block:** when `style.closing_block` is not empty, end the post with it, word for
  word, after a `---` line. Fill in its `<placeholders>` (for example `<book title>`) for this
  post.
- **Voice, tone, structure, formatting, series, length:** apply the style guide's sections.
- **Links:** internal links in the platform's format (see the platform guide); external links
  with descriptive text, to the sources of every number or claim.
- **Hero image:** depends on `illustrations.hero` in the profile.
  - `svg`: reference `<images_dir>/<slug>-hero.svg` where the post template has the hero, even
    though the file does not exist yet: the illustrator skill draws it next.
  - `photo`: the author provides the picture. Use the path and format the post template shows
    (for example `<images_dir>/<slug>.jpg`) and list the missing file in the summary.
  - `none`: no hero.
- **Diagrams:** where a diagram would replace prose the reader has to imagine, put the image line
  for `<images_dir>/<slug>-<concept>.svg` with a descriptive alt text, and list it in the summary
  for the illustrator.

## Step 3 — Save the draft and link it

1. Write it to `<drafts_dir>/<slug>.md`.
2. **Internal links.** Run, from the blog's repository:

   ```shell
   uv run ${CLAUDE_PLUGIN_ROOT}/skills/writer/scripts/internal_links.py <slug>
   ```

   Part 1 lists the published posts closest to the draft, each with the paragraph where a link
   fits, an anchor text from that paragraph, and the link in the form the blog's posts use. Add
   the links that help the reader, 3 to 10 in all, on descriptive words: rephrase the anchor
   when the suggested one reads badly, and skip a post that does not fit. Do not add a sentence
   only to hold a link. Part 2 lists the older posts that should link to the new one: do not
   change them now (the post is not live yet); list them in the summary: the review adds those
   links at publication.
3. Set the roadmap entry's `status: draft`.
4. If the post is in a series and the profile names a `series_index`, check it: if the series has
   no entry yet, note in the summary that one must be created at publication.

## Step 4 — Summary

Show:

- the file created and an estimated word count;
- the internal links added, and the older posts that will link to it at publication;
- the diagrams the illustrator must draw (file names and what each shows);
- what needs the user's input (real command output, screenshots, repository links, data to check);
- open questions (for example, the next post's slug);
- the next step: `/montaigne:illustrator <slug>` for the hero image and diagrams, then
  `/montaigne:review <slug>`.

## Rules

- Never truncate the draft: write the complete post.
- Never add sections that are not in the plan without flagging them.
- Never invent data, quotes or sources: every number has a source the reader can check.
- Follow the style guide over your own habits; where the guide is silent, follow the blog's most
  recent posts.
