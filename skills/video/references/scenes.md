# Drawing the scenes

A video's `scenes.py` draws every scene of its `script.md` with `video_kit.py`. Start from
`${CLAUDE_PLUGIN_ROOT}/skills/video/templates/scenes.py`: six patterns (a question with a number
that moves, a timeline, a figure of the post, labels joined by arrows, a comparison, a recap),
each laid out for 16:9 and for the vertical short.

## The frame

A scene is a function `def name(f: Frame)`, drawn 30 times a second, listed in `SCENES` by
version and by the scene's number in the script:

```python
SCENES = {"long": {1: question, 2: timeline}, "short": {1: question_short}}
```

| What | Gives |
| --- | --- |
| `f.t`, `f.duration` | seconds since the scene began; its length |
| `f.cue(i)` | the scene's spoken line `i` (from 0; `-1` the last): `.start`, `.end`, `.text` |
| `f.on(i, duration=0.6, delay=0)` | 0 → 1 as line `i` begins: make a drawing appear with its words |
| `f.since(seconds, duration)` | 0 → 1 from a moment of the scene |
| `f.during(start, end)` | 1 between two moments, fading in and out |
| `f.current` | the index of the line being said now |
| `f.w`, `f.h`, `f.cx`, `f.cy`, `f.x(0.3)`, `f.y(0.5)` | the frame's size, centre, and a share of it |
| `f.u` | 1 on a 1080-pixel short side: multiply every size by it |
| `f.portrait` | the vertical short: lay the scene out for it |
| `f.lerp(a, b, p)` | from `a` to `b` as `p` goes from 0 to 1 |
| `ease`, `ease_out`, `ease_in`, `pop` | motions to pass as `easing=` |

Drawing (colours are names of the theme — `text`, `muted`, `surface`, `border`, `accent`,
`accent2` to `accent6` — or `#hex`):

| Call | Draws |
| --- | --- |
| `f.text(value, x, y, size, colour, weight, align, alpha, max_width)` | text; `align` left, center, right of `x`; `anchor` top, middle, bottom at `y`; wraps to `max_width` |
| `f.label(value, cx, cy, size, colour)` | a word in a rounded box (a pill) |
| `f.card(x, y, w, h, title, body, colour, size=)` | a panel with a coloured edge |
| `f.rect(x, y, w, h, radius, fill, stroke, width, alpha, dash)` | a box from its top left |
| `f.circle(cx, cy, r, fill, stroke, width, alpha)` | a circle or a ring |
| `f.line(…, progress=)`, `f.arrow(…, progress=)` | a line or an arrow drawn up to `progress` |
| `f.path(points, colour, width, progress, smooth, fill, close)` | a line or curve through points, drawn as it goes |
| `f.person(cx, cy, size, colour)` | a person |
| `f.glow(cx, cy, r, colour, alpha)` | a soft light |
| `f.image(path, x, y, w, h, alpha, fit)` | an image of the blog by its path from the root: PNG, JPEG, WebP, SVG |
| `with f.group(alpha, x, y, scale, rotate):` | what is drawn inside moves, scales or fades together |
| `f.canvas` | the skia canvas, for anything else |

render.py draws the background, the watermark and the captions; it fades each scene in and out.

## Rules

- **One idea per scene, drawn when it is said.** Every drawing appears with the line that names
  it (`f.on(line)`), not all at once: the eye follows the voice.
- **Few words on screen.** A title, labels, a number; never the narration itself, which the
  captions carry. In the long version (no captions burned in) the screen still holds only labels.
- **Big enough for a phone.** In the short: titles 64–80, labels 40–56, nothing under 32 (times
  `f.u`). In 16:9: titles 56–76, labels 28–40, nothing under 24.
- **The short's safe area.** Draw between 8% and 60% of the height: the captions sit around 62–72%,
  and the apps' buttons and texts cover the bottom fifth and the right edge.
- **The post's own figures first.** Its SVG diagrams (`assets/img/…`) are exact and in its
  style: show them with `f.image`, reveal or zoom into parts, rather than redrawing them.
- **No invented data.** Numbers, dates and names come from the post. A shape that only
  illustrates (a growth curve, a board position) is listed in the script's notes as illustrative.
- **Motion with a purpose.** Fade, slide by a few pixels, draw lines as they are named, roll a
  number to its value; no spinning or bouncing for its own sake. A scene that holds still for
  more than four seconds needs something to move (a slow zoom, the next label).
- **Code** only as a few lines in a box (`mono=True`), the line that matters highlighted; a long
  listing belongs in the post, and the video sends to it.
- **Colours from the theme** (`accent` first), the same colour for the same thing in every scene.

## The thumbnail

`THUMBNAIL = {"long": thumbnail, "short": short_thumbnail}` in scenes.py: for each version a
function of one still frame, like a scene: 1280×720 for the long video, 1080×1920 for the short
(sizes written for 1080 on the short side, times `f.u`; `f.portrait` tells them apart). A single
function is the long video's. It has no time and no lines: draw everything at once, no `f.on`.
Every version has one; without it the thumbnail is the title. It is seen small, next to other
videos, so:

- **Three to five words, huge**, that add to the title instead of repeating it (the title says
  *what*, the thumbnail the surprise: "AI is older than you think").
- **One number or one picture**: a year struck through and the real one, a before and after, the
  video's key drawing; strong colours from the theme on the dark background.
- **What the video says**: the same years, words and numbers as its first scene (a thumbnail
  that promises "2015" when the video says "2010 to 2022" breaks the viewer's trust).
- **The bottom-right corner clear** on the long one: YouTube puts the duration there. On the
  short, the bottom fifth: the title covers it.
- No small text, no screenshot of the narration, nothing the video does not keep.

Check them with `render.py <video> --thumbnail` and read each JPEG at a small size.

## Checking a scene

Before rendering, look at the scenes as pictures, and read them like a viewer:

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/video/scripts/render.py <video> --sheet               # every scene, complete
uv run ${CLAUDE_PLUGIN_ROOT}/skills/video/scripts/render.py <video> --lines 3-5           # scenes 3–5, line by line
uv run ${CLAUDE_PLUGIN_ROOT}/skills/video/scripts/render.py <video> --still 4@3.2         # scene 4 at 3.2 s
uv run ${CLAUDE_PLUGIN_ROOT}/skills/video/scripts/render.py <video> --still 4@3.2 --version short
```

Open each PNG and check: nothing overlaps or leaves the frame; every word is readable at the
size it will be seen; the scene shows what its lines say; the short's drawing is in its safe
area. The sheet shows each scene complete; `--lines` shows it build, one frame near the end of each
spoken line, labelled with the line: check that every drawing appears with its words and nothing is
left on screen from the phase before. Read every scene this way once before the first full render.
A character the font lacks (an arrow, a symbol) shows as a box: draw it (`f.arrow`) instead. A
scene that raises an error names its line in scenes.py: fix it and look again.
