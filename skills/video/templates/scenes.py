"""
The scenes of a video, drawn with video_kit: one function per scene of the script, by version and number.

Copied by the video skill into <video.dir>/<video>/scenes.py and rewritten for each video. The six scenes below
are patterns to start from: a question with a number that moves, a timeline, a diagram of the post, labels joined
by arrows, a comparison, a recap. Each lays itself out for 16:9 and for the vertical short (f.portrait).

Rules of thumb: one idea per scene; draw what the words say, when they say it (f.on(line)); a few words on screen,
never the narration itself (the captions carry it); figures from the post only, and a shape that only
illustrates (a curve, a chart) says so in the script's notes. THUMBNAIL, at the end, draws YouTube's thumbnail.
"""

from video_kit import Frame, ease_out, pop


def question(f: Frame):
    """Line 0 asks; line 1 gives the guess people make; line 2 the real answer, a number rolling back."""
    f.text("When was AI born?", f.cx, f.y(0.2 if f.portrait else 0.22), 76 * f.u, alpha=f.on(0))
    guess, answer = 2018, 1956
    rolled = f.on(2, duration=1.6)
    year = round(f.lerp(guess, answer, rolled))
    colour = "text" if rolled < 1 else "accent"
    f.text(str(year), f.cx, f.y(0.42 if f.portrait else 0.48), 220 * f.u, colour, alpha=f.on(1))
    if rolled >= 1:
        f.glow(f.cx, f.y(0.42 if f.portrait else 0.48), 260 * f.u, "accent", 0.25 * f.since(f.cue(2).end - 0.4, 0.6))


def timeline(f: Frame):
    """A line of years drawn left to right; each mark appears with the line that names it."""
    years = [(1950, "Turing's question"), (1956, "the name"), (1997, "Deep Blue"), (2012, "AlexNet"), (2022, "ChatGPT")]
    left, right = f.x(0.1), f.x(0.9)
    y = f.y(0.45 if f.portrait else 0.55)
    f.text("Seventy years of AI", f.cx, f.y(0.16), 64 * f.u, alpha=f.on(0))
    f.line(left, y, right, y, "border", 4 * f.u, progress=f.on(0, duration=1.2))
    for n, (year, what) in enumerate(years):
        x = f.lerp(left, right, (year - 1950) / (2022 - 1950))
        shown = f.on(min(n + 1, len(f.cues) - 1), duration=0.5, easing=pop)
        f.circle(x, y, 12 * f.u * shown, fill="accent")
        f.text(str(year), x, y + 48 * f.u, 30 * f.u, "text", "semibold", alpha=shown)
        above = y - (70 if n % 2 == 0 else 120) * f.u
        f.text(what, x, above, 30 * f.u, "muted", "regular", alpha=shown, max_width=280 * f.u)


def diagram(f: Frame):
    """A figure of the post, zooming in slowly while the lines explain it."""
    zoom = 1 + 0.06 * f.since(0, f.duration, ease_out)
    box_w = f.w * (0.9 if f.portrait else 0.62)
    box_h = box_w * 0.57
    with f.group(alpha=f.since(0, 0.6), x=f.cx, y=f.y(0.4 if f.portrait else 0.48), scale=zoom):
        f.rect(
            -box_w / 2 - 24 * f.u, -box_h / 2 - 24 * f.u, box_w + 48 * f.u, box_h + 48 * f.u, 24 * f.u, fill="#ffffff"
        )
        f.image("assets/img/what-ai-really-is-circles.svg", -box_w / 2, -box_h / 2, box_w, box_h)


def methods(f: Frame):
    """Labels on the left, each with an arrow to one goal on the right, one per spoken line."""
    names = ["Hand-written rules", "Search", "Learning from data"]
    colours = ["accent2", "accent3", "accent4"]
    goal_x, goal_y = (f.cx, f.y(0.62)) if f.portrait else (f.x(0.7), f.y(0.5))
    f.text("Many possible methods", f.cx if f.portrait else f.x(0.3), f.y(0.14), 52 * f.u, alpha=f.on(0))
    for n, (name, colour) in enumerate(zip(names, colours)):
        shown = f.on(n + 1, duration=0.5)
        x = f.cx if f.portrait else f.x(0.3)
        y = f.y(0.26 + 0.08 * n) if f.portrait else f.y(0.32 + 0.14 * n)
        width, _ = f.label(name, x, y, 30 * f.u, colour, alpha=shown)
        if not f.portrait:
            f.arrow(
                x + width / 2 + 16 * f.u,
                y,
                goal_x - 110 * f.u,
                goal_y,
                colour,
                4 * f.u,
                progress=f.on(n + 1, duration=0.8, delay=0.3),
            )
    ring = f.on(len(names) + 1 if len(f.cues) > len(names) + 1 else -1, duration=0.7, easing=pop)
    f.circle(goal_x, goal_y, 90 * f.u * ring, stroke="accent", width=26 * f.u)
    f.text("The goal", goal_x, goal_y + 150 * f.u, 40 * f.u, "accent", alpha=ring)


def compare(f: Frame):
    """Two cards side by side (stacked in a short): line 1 the first, line 2 the second."""
    if f.portrait:
        boxes = [(f.x(0.1), f.y(0.18)), (f.x(0.1), f.y(0.4))]
        w, h = f.x(0.8), f.y(0.17)
    else:
        boxes = [(f.x(0.12), f.y(0.3)), (f.x(0.53), f.y(0.3))]
        w, h = f.x(0.35), f.y(0.34)
    items = [("Narrow AI", "one kind of task", "accent2"), ("General AI", "any intellectual task", "accent4")]
    for n, ((x, y), (title, body, colour)) in enumerate(zip(boxes, items)):
        shown = f.on(n + 1 if len(f.cues) > 1 else 0, duration=0.6)
        with f.group(alpha=shown, y=(1 - shown) * 30 * f.u):
            f.card(x, y, w, h, title, body, colour, size=(56 if f.portrait else 40) * f.u)


def recap(f: Frame):
    """The points of the video, one per line, ticked as the voice names them."""
    points = ["~70 years old", "two winters", "ChatGPT is the smallest circle"]
    f.text("What AI really is", f.cx, f.y(0.16), 64 * f.u, alpha=f.on(0))
    for n, point in enumerate(points):
        shown = f.on(min(n + 1, len(f.cues) - 1), duration=0.5)
        y = f.y(0.3 + 0.1 * n) if f.portrait else f.y(0.36 + 0.14 * n)
        x = f.x(0.12) if f.portrait else f.x(0.3)
        f.circle(x, y, 18 * f.u * shown, fill="accent")
        f.text(point, x + 44 * f.u, y, 40 * f.u, "text", "semibold", "left", shown, max_width=f.x(0.7))


# version → scene number (as numbered in script.md) → the function that draws it
def thumbnail(f: Frame):
    """A thumbnail, one still frame: 1280×720 for the long video, 1080×1920 for the short (f.portrait).

    Three to five words, huge, that add to the title instead of repeating it; one number or one picture; the
    same years and words the video says; strong colours on the dark background; the bottom-right corner of the
    long one clear for YouTube's duration badge, the bottom fifth of the short one clear for its title.
    """
    s = f.u
    guess, answer = "2018", "1956"  # what the opening scene says: the usual guess, the real year
    if f.portrait:
        spots = [(f.cx, 380), (f.cx, 720), (f.cx, 1060), (f.cx, 1240), (f.cx, 1410)]
    else:
        spots = [(560 * s, 290), (560 * s, 640), (1430 * s, 380), (1430 * s, 560), (1430 * s, 740)]
    (gx, gy), (ax, ay), (x1, y1), (x2, y2), (x3, y3) = spots
    f.text(guess, gx, gy * s, 190 * s, "muted")
    width = f.measure(guess, 190 * s) + 50 * s
    f.line(gx - width / 2, (gy + 6) * s, gx + width / 2, (gy + 6) * s, "#f87171", 18 * s)
    f.glow(ax, ay * s, 330 * s, "accent", 0.45)
    f.text(answer, ax, ay * s, 330 * s, "accent")
    f.text("AI is", x1, y1 * s, 120 * s, "text")
    f.text("older", x2, y2 * s, 190 * s, "accent4")
    f.text("than you think", x3, y3 * s, 96 * s, "text")


THUMBNAIL = {"long": thumbnail, "short": thumbnail}

SCENES = {
    "long": {1: question, 2: timeline, 3: diagram, 4: methods, 5: compare, 6: recap},
    "short": {1: question, 2: compare, 3: recap},
}
