---
name: video
description: Use when the user wants to turn one or more published blog posts into videos — an explainer for YouTube (16:9, several minutes) and a vertical short for YouTube Shorts, Instagram, TikTok, Facebook, LinkedIn and X. Writes the script for the author's review, makes the voice (Kokoro, free, by default; Amazon Polly if chosen), draws animated scenes in the blog's style, renders the MP4s with captions and YouTube chapters, and prepares each upload for a click.
---

# Video — from a post to a YouTube explainer and a short

One or more published posts → a script the author approves → the voice → animated scenes → a
long video for YouTube and a vertical short for the social platforms, with captions, chapters
and the texts to publish them. Nothing is produced before the author approves the script, and
nothing is published by the skill: each upload is prepared for the author's click.

A video's sources and working files live in `<video.dir>/<video>/` (default
`.montaigne/video/<video>/`); the finished files go to `<video.out>/<video>/` (default
`videos/<video>/` at the blog's root), a folder the author sees in Finder:

| File | What |
| --- | --- |
| `<video.dir>/<video>/script.md` | the script: versions, scenes, spoken lines, what each scene shows, pronunciations, notes |
| `<video.dir>/<video>/audio/` | one clip per spoken line and `manifest-<version>.json` (voice.py) |
| `<video.dir>/<video>/scenes.py` | the drawing of every scene (video_kit) |
| `<video.dir>/<video>/publish.md` | the texts for each platform |
| `<video.dir>/<video>/<video>-chapters.txt` | YouTube's chapters, for the long video's description |
| `<video.dir>/<video>/cache/` | what is made only to look at: the sheets, the scenes line by line, the stills, the previews |
| `<video.out>/<video>/` | only what is uploaded: `<video>-long.mp4`, `<video>-short.mp4`, `<video>-long.srt`, the thumbnails |

## Step 0 — Load the profile and check the tools

Follow `${CLAUDE_PLUGIN_ROOT}/references/profile.md`. Read `blog.language`, `blog.url`,
`style.*` (the author's voice), `illustrations.palette`, the `video` section (voice, theme,
watermark, folder) and the enabled `channels`.

The tools: `ffmpeg` and `ffprobe` (required: `brew install ffmpeg` on macOS, the package manager
elsewhere), `rsvg-convert` (to show the post's SVG figures with their text: `brew install
librsvg`), and `uv`. The scripts' Python packages come with `uv run`.

The audio clips and the videos are large: the blog's `.gitignore` should leave them out. If it
does not, show the author these lines and add them when they agree:

```
# Montaigne videos: clips, cache and the finished files (the script and the scenes stay versioned)
.montaigne/video/*/audio/
.montaigne/video/*/cache/
videos/
```

The finished files' folder (`video.out`) is at the blog's root, so the site generator must not
publish it: with Jekyll, `videos` goes in the `exclude:` list of `_config.yml` (folders whose
name starts with `_` or `.` are left out already). Add it when the author agrees.

## Step 1 — Choose the posts and the video

Ask which post the video tells, or the posts it joins (a series, a topic): read each one, its
figures (`assets/img/…`) and its roadmap entry. The video's name is the main post's slug unless
the author gives another. A post that is mostly code or a terminal session makes a poor
animation: say so, and propose its idea (why, what changes) for the video and the code for the
post it sends to.

## Step 2 — The script, for the author's review

Write `<video.dir>/<video>/script.md` in the format `storyboard.py` reads (its docstring is the
reference): front matter `video`, `posts`, `language` (the blog's), `status: draft`; a `# Title`;
one `## Version` per video; `### N. Title` scenes; `>` lines for what the scene shows; then the
spoken lines, **one per line** (each is a caption and an audio clip; keep it under ~15 words);
`## Pronunciation`; `## Notes`.

**Long** (`## Long`, YouTube, 16:9): 6–8 minutes, about 900–1,200 words, 8–12 scenes.

- The first 10 seconds are a hook: a question, a surprise, a wrong answer most people give. No
  "hi, in this video".
- One idea per scene; each scene's title is a YouTube chapter (at least 10 seconds of voice).
- Spoken language, in the author's voice (the profile's style): short sentences, one idea each,
  concrete examples, no lists read aloud, no code read aloud.
- It follows the post but is not the post read aloud: cut what does not work on screen, and
  say in the notes what was cut.
- It ends with the recap and where to go next (the post, the next video of the series).

**Short** (`## Short`, vertical 9:16): up to 140 seconds (X's limit for a video; Shorts take up
to three minutes), about 75–330 words, 3–8 scenes; use the time to explain, not to pad. Written on
its own, not cut from the long one: a question or a surprise in the first two seconds, then the
idea step by step, understandable without sound (the captions are burned in). It always sends to
the long video: the last scene points to the full episode, in the voice and on screen. Another
version (`## X`, a 16:9 clip under 140 seconds for X and LinkedIn) only when the author asks.

**Facts**: every name, date and figure from the posts. In `## Notes` list: what the script says
differently from the post, what was cut, what a scene only illustrates (a curve, a board, a
chart shape), and anything to check. **Pronunciation**: names, acronyms and numbers the voice may
say wrong (`GPT-2: G P T two`, a surname, a year read as a number); the captions keep the
written form.

Then show the estimate:

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/video/scripts/storyboard.py <video>
```

and give the author the script's path, the lengths, the notes, and the choices to make (length,
versions, what was cut). **Stop.** Change the script as they ask, as many rounds as they need.
Set `status: approved` only when the author approves it in words.

## Step 3 — The voice

The profile's `video.voice.engine`: `kokoro` (the default, free, on this computer) or `polly`
(Amazon Polly's generative voices, paid, with the AWS credentials of the computer).

- Kokoro's files (about 350 MB) are downloaded once on its first use: say so before.
- Polly: `voice.py <video> --dry-run` prints the characters and the list price (about 30 dollars
  a million characters; a few cents a video). Ask before the first paid run. Never ask for,
  read or print AWS keys: the author runs `aws configure` in a terminal.

The first video of a blog: make samples and let the author choose the voice, then keep it in
the profile (`video.voice.kokoro` or `video.voice.polly`):

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/video/scripts/voice.py <video> --samples
```

Then the voice of every version:

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/video/scripts/voice.py <video>
```

A line changed later is made again; the others are kept. You cannot hear the audio: tell the
author what to listen for (names, acronyms, numbers, the pronunciations added).

## Step 4 — The scenes

Copy `${CLAUDE_PLUGIN_ROOT}/skills/video/templates/scenes.py` to the video's folder and rewrite
it for the script, following `${CLAUDE_PLUGIN_ROOT}/skills/video/references/scenes.md` (the
frame's API, the rules, how to check a scene). Draw every scene of every version; the short's
scenes are laid out for 9:16, not cropped from the long ones.

Draw the thumbnails too, always: `THUMBNAIL = {"long": …, "short": …}` in scenes.py, one still
frame for each version (1280×720 for the long video, 1080×1920 for the Short; the template's
`thumbnail` is the pattern, the rules are in scenes.md). Its words and years are the ones the
video says. A version without one gets the title, which says less: draw one for each.

Check them as pictures before any render (`render.py <video> --sheet`, `--lines N-M`, `--still N@seconds`):
read each PNG, fix and look again until every scene shows what its lines say, readable and
inside the frame. Then a preview of the first scenes, to judge the style and the pace with the
voice:

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/video/scripts/render.py <video> --preview --scenes 1-2
```

Check the thumbnails the same way (`render.py <video> --thumbnail`), then give the author the
preview (`<video.dir>/<video>/cache/<video>-long-preview.mp4`), the sheet (in the same `cache/`) and the
thumbnails (`<video.out>/<video>/`). **Stop** for
their opinion on the style before the whole video.

## Step 5 — The videos

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/video/scripts/render.py <video>
```

Every version with a voice, in `<video.out>/<video>/`: `<video>-long.mp4` (1920×1080, captions
in `<video>-long.srt` to upload to YouTube), `<video>-short.mp4` (1080×1920, captions burned in, so
no `.srt`), and the thumbnails `<video>-thumbnail.jpg` (1280×720) and `<video>-short-thumbnail.jpg`
(1080×1920), made again with every full render. The chapters go to
`<video.dir>/<video>/<video>-chapters.txt`, beside publish.md. Report the files, their lengths, the chapters, and what to
check when watching: the pronunciations, the scenes with illustrative shapes, the pace.

The author's changes: a spoken line → edit `script.md`, `voice.py`, `render.py`; a drawing →
edit `scenes.py`, `--still` to check it, `render.py`; a whole version → `--version short`.

## Step 6 — Publishing, for a click

Get the tagged links once (the readers they bring are counted by platform):

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/social/scripts/utm.py <post-slug> --channel youtube
```

(and `--channel shorts`, `twitter`, `linkedin`, `instagram`, `facebook`, `tiktok` for the others.)
Write `publish.md` in the blog's language, one section per platform:

- **YouTube** (the long video): a title under 70 characters that promises the answer; a
  description whose first two lines say what the viewer learns, then the post's tagged link,
  the chapters (`<video.dir>/<video>/<video>-chapters.txt`), the posts and videos it continues; 5–10 tags. After
  the upload: *Subtitles → Upload file* with the `.srt`, and *Thumbnail → Upload file* with
  `<video>-thumbnail.jpg` (a channel uploads its own thumbnails once its phone number is verified).
- **Shorts** (the short on YouTube): a title with the hook; the description always links to the
  long video (its YouTube address, not a placeholder), and the long video is its *related video*.
  So the long video is uploaded first: ask the author for its address, put it in `publish.md`
  (Shorts and X), then prepare the Short; *Thumbnail → Upload file* with
  `<video>-short-thumbnail.jpg` (YouTube Studio, desktop or app). No `.srt` on the Short: its
  captions are burned in, and a subtitle track would show the same words twice.
- **X**: under 280 characters with the hook; the link to the long video or the post in the first
  reply, not in the post.
- **LinkedIn**: two or three lines of the author's own experience, then the point; the link in
  the first comment.
- **Instagram**, **Facebook**, **TikTok**: the hook, three to five hashtags; on Instagram the link
  goes in the bio.

Show `publish.md` to the author. For each platform they choose, one at a time:

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/video/scripts/publish.py youtube --file <video.out>/<video>/<video>-long.mp4 --open <<'EOF'
<the YouTube section of publish.md>
EOF
```

(`shorts`, `instagram`, `facebook`, `tiktok` take the short; `x` and `linkedin` the short, or the
X version when there is one. `shorts` refuses a text without a link to a YouTube video, or with a
`[link …]` placeholder: the long video's address goes in first.) It copies the text, shows the file to drag in, and opens the upload
page; the author publishes.

When the author confirms a video is published, set the post's roadmap entry `distributed.youtube`
(the long video) and `distributed.shorts` to `true` (see the calendar skill); never assume. If the
profile's `channels` has no `youtube` or `shorts`, offer to add them (`enabled: true`), so the
calendar counts the videos still to make.

## Rules

- Never produce the voice or the videos from a script the author has not approved; never
  publish for the author.
- Facts only from the posts; what differs, what was cut and what only illustrates is in the
  script's notes and in the report to the author.
- Paid voices only after the author agrees to the cost; no credentials in the conversation.
- You cannot hear the videos: always say what the author should listen for.
