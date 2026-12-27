---
name: social
description: Use when a blog post has been published and the user wants to promote it on social channels — writes the post for every channel enabled in the blog's profile (X/Twitter, Substack, LinkedIn, Instagram, Facebook) and prepares each one for a click: the X composer pre-filled, the Substack editor with the intro on the clipboard, the LinkedIn and Facebook share pages with the text on the clipboard.
---

# Social — promote a published post

One published post → one piece of content per enabled channel, each in that channel's format.
Nothing is published through an API (X charges for it; Substack, LinkedIn, Instagram and
Facebook offer none to individuals): the skill prepares each post so that publishing takes a
paste and a click by the user.

## Step 0 — Load the blog profile

Follow `${CLAUDE_PLUGIN_ROOT}/references/profile.md`. The channels to write for are the ones with
`enabled: true` in `channels`; ignore the others unless the user explicitly asks for one. Medium
is not handled here: it gets the whole article through the medium-mirror skill, and `youtube`
and `shorts` are the video skill's.

The post's URL is `<blog.url>` followed by the profile's `platform.permalink` resolved for the
post (the platform guide's "Post URL" section explains how). Write each channel's text in
`blog.language`.

Every link to the post is **tagged for its channel**, so the readers it brings are counted on
that channel and not as direct traffic (apps often send no referrer): `utm_source` is the
channel, `utm_medium` is `social` (`email` for Substack), `utm_campaign` is the post's slug. Get
the links once:

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/social/scripts/utm.py <slug>
```

and use each channel's own link in its text, in its helper's `--url` and in the first comment.
X counts every link as 23 characters, tags or not. The kpi skill reports the readers of each
tagged link by post and channel.

## Step 1 — Load the source post

Read the post from the posts folder. Extract: title, excerpt, the key sections (headings and
their opening paragraphs), examples, the conclusion's takeaways, links to related posts, and the
series context. Read the post's roadmap entry: its `distributed` flags tell which channels still
need it.

## Step 2 — Write the content for each enabled channel

Use only the sections of enabled channels. The voice is the blog's (style guide), adapted to
each channel's format.

### X / Twitter (`twitter`)

**Format:** one promotional post, **280 characters at most** as X counts them.

- Open with the core problem or a surprising insight, never "I wrote an article about…".
- 2–3 short lines with the post's main value, using `→` as bullets.
- The URL on its own line.
- At most 2 relevant hashtags at the end. No numbering: it is one post, not a thread.
- **Length check:** count the post the way X does (URLs count 23, `→` and emoji count 2):

  ```shell
  uv run ${CLAUDE_PLUGIN_ROOT}/skills/social/scripts/tweet_intent.py --check <<'EOF'
  <post text>
  EOF
  ```

  If it reports `TOO LONG`, shorten the lines and check again. Show the length next to the post.

### Substack (`substack`)

**Format:** the opening of a newsletter issue, 150–250 words, not a summary of the article.
Always start with a title and a subtitle:

```
**Title:** [short and punchy, at most 8 words, no final punctuation]
**Subtitle:** [one sentence that adds context or the key promise, at most 20 words]
```

- Open with 1–2 sentences of personal context: why the author wrote it, what triggered it.
- What the reader will learn: 3 bullets, each on its own line starting with `→ `.
- End with: "Read the full article here: [title](url)".
- More personal than the blog post: a letter, not a tutorial. Tease the article; do not
  reproduce it.
- Markup: paragraphs separated by blank lines, `**bold**`, `*italic*`, `[text](url)` only (Step
  4 converts exactly this).

### LinkedIn (`linkedin`)

**Format:** 150–300 words, one flowing post.

- Open with a 1–2 line hook (a problem or a surprising insight). No "Excited to share…".
- 2–3 short paragraphs with the main insight.
- 3–5 key takeaways as `→` bullets.
- Close with "Full article in the comments 👇": LinkedIn shows posts with links to fewer people,
  so the link goes in the first comment.
- 3–5 hashtags at the very end.
- Professional but direct; no "thrilled", "humbled", "passionate about".

### Instagram (`instagram`)

**Format:** a caption of 100–150 words, then a hashtag block.

- A first sentence strong enough to stop the scroll.
- 3–4 very short paragraphs (1–2 sentences each).
- End with "Link in bio 🔗".
- After a blank line, 15–20 hashtags mixing broad and niche ones.
- No code: describe the idea. At most 1–2 emoji per paragraph, only where they add meaning.
- Suggest the image: the hero image (as PNG) or a carousel of the post's diagrams.

### Facebook (`facebook`)

**Format:** 80–150 words, conversational.

- Open with a question or a relatable problem.
- 2–3 short paragraphs; warmer than LinkedIn.
- End with a question that invites comments.
- At most 2–3 hashtags. The link preview comes from the share dialog (Step 4).

## Step 3 — Show the content

Show each enabled channel's content in its own section, in this order: X, Substack, LinkedIn,
Instagram, Facebook. Each section must make sense on its own.

## Step 4 — Prepare each post for publishing

Go through the enabled channels one at a time, in the same order. For each:

1. If its `distributed` flag is already `true`, say so and ask before preparing it again.
2. Unless the user asked only for the text, run its helper. Pass the text exactly as shown in
   Step 3 through a quoted heredoc (no shell quoting problems, line breaks kept).
3. Wait for the user to confirm it is published (or skipped) before the next channel: the helpers
   for Substack, LinkedIn, Instagram and Facebook replace the clipboard.

**X:** opens the composer with the post written in it; the user clicks Post.

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/social/scripts/tweet_intent.py --open <<'EOF'
<post text>
EOF
```

If it exits with `TOO LONG`, nothing opens: shorten and run it again. If the browser does not
open, give the user the printed URL.

**Substack** (macOS): copies the body to the clipboard as formatted text (paragraphs, bullets,
bold, links), prints the title and subtitle, and opens a new post on `channels.substack.url`.

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/social/scripts/substack_draft.py --open <<'EOF'
**Title:** <title>
**Subtitle:** <subtitle>

<intro text>
EOF
```

Tell the user to type or paste the title and subtitle (show them again), paste the body with
Cmd+V, check the preview, and publish or schedule. If the editor does not open on a new post,
they create one from the dashboard: the body is still on the clipboard. Suggest the post's hero
image (as PNG) as the cover.

**LinkedIn:** copies the post and opens the composer; the user pastes and posts, then adds the
article's LinkedIn link (from `utm.py`) as the first comment (give it to them).

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/social/scripts/share.py linkedin --open <<'EOF'
<post text>
EOF
```

**Facebook:** copies the text and opens the share dialog for the post's URL, which shows the
link preview; the user pastes the text in the dialog and shares.

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/social/scripts/share.py facebook --url <the post's facebook link> --open <<'EOF'
<post text>
EOF
```

**Instagram:** copies the caption; the user posts from the Instagram app with the suggested
image, and puts the post's Instagram link in the bio.

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/social/scripts/share.py instagram <<'EOF'
<caption and hashtags>
EOF
```

## Step 5 — Update the distribution flags

For each channel the user confirmed as published, set its flag to `true` in the post's
`distributed` entry of the roadmap (see the calendar skill). Do not assume: only confirmed
channels. Leave disabled channels' flags untouched.

## Rules

- Never start a post with "I wrote an article" or "Check out my new post".
- Never publish through an API, an unofficial library, or by driving the browser: prepare the
  post with the helpers and let the user click.
- Each channel's content stands on its own.
- Link previews need a PNG or JPEG image: an SVG hero shows no image on X, LinkedIn, Facebook or
  Substack. On Jekyll, the `social_image.rb` plugin solves it (platform guide).
