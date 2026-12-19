"""
build.py — build the animated scenes of the README.

The scenes are SVG files animated with CSS only, so GitHub shows them as plain images and they
play by themselves. An SVG shown as an image cannot load other files: the Montaigne portrait
(src/montaigne.webp) is inlined as a data URI.

Each scene has a timeline in seconds. Every animated element is hidden at the start of the
loop, appears at its moment, and stays until the whole scene fades out and starts again. With
"reduce motion" set, or without CSS animation, a scene shows its last frame, complete.

The scenes are written to docs/assets/, which both the README and the Montaigne site (served by
GitHub Pages from docs/ only) show.

  python3 assets/readme/build.py        # writes hero.svg, onboarding.svg, calendar.svg and install.svg
"""

import base64
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORTRAIT = HERE / "src" / "montaigne.webp"
OUT = HERE.parent.parent / "docs" / "assets"
# The version the install scene shows, from the plugin manifest.
VERSION = json.loads((HERE.parent.parent / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
NUMBERS = {14: "fourteen", 15: "fifteen", 16: "sixteen", 17: "seventeen", 18: "eighteen"}  # skills, in words

WIDTH, HEIGHT = 1200, 420

# The palette of the Montaigne site (docs/style.css).
PAPER = "#f8f3e7"
LANE = "#f1e9d6"
CARD = "#fffdf7"
BORDER = "#e6dcc6"
TEXT = "#1d1a16"
MUTED = "#6a5f52"
NAVY = "#1b2a52"
GOLD = "#b8892a"
GOLD_LIGHT = "#e3c46a"
GOLD_DARK = "#8a6a1f"
INK_LINE = "#cbbfa6"
OFF = "#d8cfbd"

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
SERIF = "Georgia, 'Times New Roman', serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

BASE_CSS = (
    f".sans{{font-family:{SANS}}}.serif{{font-family:{SERIF}}}.mono{{font-family:{MONO}}}"
    ".grow{transform-box:fill-box;transform-origin:0 50%}"
    ".pop{transform-box:fill-box;transform-origin:50% 50%}"
    ".draw{stroke-dasharray:1;stroke-dashoffset:0}"
    "@keyframes blink{0%{opacity:1}50%{opacity:0}}"
    ".blink{animation:blink 1s steps(1) infinite}"
)

# The channels, as a mark on a circle of the channel's colour.
CHANNELS = {
    "x": ("X", "X", "#111111"),
    "linkedin": ("LinkedIn", "in", "#0a66c2"),
    "medium": ("Medium", "M", "#111111"),
    "substack": ("Substack", "S", "#ff6719"),
}

Frame = tuple[float, str] | tuple[float, str, str]


class Timeline:
    """
    The CSS animations of one scene, on a loop of `length` seconds.

    Args:
        length: Seconds of one loop
        fade: Seconds at which the scene starts to fade out before the loop starts again
    """

    def __init__(self, length: float, fade: float) -> None:
        self.length = length
        self.fade = fade
        self.gone = fade + 0.7
        self._rules: list[str] = []

    def _pct(self, t: float) -> str:
        return f"{t / self.length * 100:.3f}%"

    def frames(self, name: str, frames: list[Frame]) -> str:
        """
        Add an animation made of keyframes and return the class that runs it.

        Args:
            name: Name of the animation and of its class
            frames: (seconds, css) or (seconds, css, timing function of the segment that starts there)

        Returns:
            The class name, to put on the element
        """
        steps = []
        for frame in frames:
            t, css = frame[0], frame[1]
            timing = f"animation-timing-function:{frame[2]};" if len(frame) == 3 else ""
            steps.append(f"{self._pct(t)}{{{css};{timing}}}")
        self._rules.append(f"@keyframes {name}{{{''.join(steps)}}}")
        self._rules.append(f".{name}{{animation:{name} {self.length}s linear infinite}}")
        return name

    def show(
        self,
        name: str,
        at: float,
        hidden: str = "opacity:0",
        shown: str = "opacity:1",
        lasts: float = 0.35,
        until: float | None = None,
        timing: str = "ease-out",
    ) -> str:
        """
        Add an element that goes from `hidden` to `shown` at `at` seconds.

        Args:
            name: Name of the animation and of its class
            at: Seconds at which it starts to appear
            hidden: CSS of the hidden state
            shown: CSS of the shown state
            lasts: Seconds the appearance takes
            until: Seconds at which it disappears again; by default it stays until the scene fades out.
                An element that disappears is hidden in the still last frame too.
            timing: Timing function of the appearance

        Returns:
            The class name, to put on the element
        """
        frames: list[Frame] = [(0, hidden), (at, hidden, timing), (at + lasts, shown)]
        if until is not None:
            frames += [(until, shown), (until + 0.3, hidden), (self.length, hidden)]
            self._rules.append(f".{name}{{{hidden}}}")
        else:
            frames += [(self.gone, shown), (self.gone + 0.01, hidden), (self.length, hidden)]
        return self.frames(name, frames)

    def grow(self, name: str, start: float, end: float, timing: str = "linear") -> str:
        """
        Add an element that grows from its left edge between `start` and `end`; put it with the class "grow".

        Returns:
            The class name, to put on the element
        """
        return self.frames(
            name,
            [
                (0, "transform:scaleX(0)"),
                (start, "transform:scaleX(0)", timing),
                (end, "transform:scaleX(1)"),
                (self.gone, "transform:scaleX(1)"),
                (self.gone + 0.01, "transform:scaleX(0)"),
                (self.length, "transform:scaleX(0)"),
            ],
        )

    def fade_out(self, name: str) -> str:
        """Add the fade of the whole scene at the end of the loop, and return its class."""
        return self.frames(
            name,
            [
                (0, "opacity:1"),
                (self.fade, "opacity:1"),
                (self.gone, "opacity:0"),
                (self.length - 0.2, "opacity:0"),
                (self.length, "opacity:1"),
            ],
        )

    def css(self) -> str:
        """Return the CSS of every animation added."""
        return "".join(self._rules)


def svg_document(label: str, css: str, body: str) -> str:
    """
    Wrap a scene in an SVG document with the paper background.

    Args:
        label: What the scene shows, for screen readers
        css: The scene's CSS
        body: The scene's elements

    Returns:
        The SVG document
    """
    reduced = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
    background = (
        f'<rect x="1" y="1" width="{WIDTH - 2}" height="{HEIGHT - 2}" rx="18" fill="{PAPER}" stroke="{BORDER}" '
        f'stroke-width="2"/><rect x="9" y="9" width="{WIDTH - 18}" height="{HEIGHT - 18}" rx="12" fill="none" '
        f'stroke="{GOLD}" stroke-opacity=".35"/>'
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" '
        f'role="img" aria-label="{label}"><title>{label}</title><style>{BASE_CSS}{css}{reduced}</style>'
        f"{background}{body}</svg>\n"
    )


def portrait_uri() -> str:
    """Return the Montaigne portrait as a data URI."""
    return "data:image/webp;base64," + base64.b64encode(PORTRAIT.read_bytes()).decode("ascii")


def quill() -> str:
    """Return a quill whose tip is at (0, 0)."""
    return (
        f'<path d="M0 0 L5 -9 C18 -38 42 -58 64 -66 C58 -46 42 -22 11 -11 Z" fill="{GOLD_LIGHT}" '
        f'stroke="{GOLD_DARK}" stroke-width="1.5" stroke-linejoin="round"/>'
        f'<path d="M1 -2 L52 -56" stroke="{GOLD_DARK}" stroke-width="1.6" stroke-linecap="round"/>'
    )


def terminal(tl: Timeline, command: str, x: int, width: int, typed: tuple[float, float]) -> list[str]:
    """
    A terminal at the top of a scene where a command is typed.

    Args:
        tl: The scene's timeline
        command: The command typed
        x: Left edge of the terminal
        width: Width of the terminal
        typed: Seconds at which the typing starts and ends

    Returns:
        The terminal's elements
    """
    start, end = typed
    typed_width = 13 * len(command)
    steps = f"steps({len(command)},end)"
    clip = tl.grow("type", start, end, timing=steps)
    moved = f"transform:translateX({typed_width}px)"
    cursor = tl.frames(
        "cursor",
        [
            (0, "transform:translateX(0)"),
            (start, "transform:translateX(0)", steps),
            (end, moved),
            (tl.gone, moved),
            (tl.gone + 0.01, "transform:translateX(0)"),
            (tl.length, "transform:translateX(0)"),
        ],
    )
    return [
        f'<clipPath id="typing"><rect class="grow {clip}" x="{x + 46}" y="48" width="{typed_width}" height="36"/>'
        f"</clipPath>",
        f'<rect x="{x}" y="36" width="{width}" height="58" rx="10" fill="{NAVY}"/>',
        f'<text class="mono" x="{x + 20}" y="72" font-size="20" fill="{GOLD_LIGHT}">❯</text>',
        f'<text class="mono" x="{x + 46}" y="72" font-size="20" fill="{PAPER}" textLength="{typed_width}" '
        f'lengthAdjust="spacingAndGlyphs" clip-path="url(#typing)">{command}</text>',
        f'<g class="blink"><rect class="{cursor}" x="{x + 47}" y="56" width="10" height="22" fill="{GOLD_LIGHT}"/></g>',
    ]


def terminal_result(cls: str, text: str, right: int) -> str:
    """A result shown at the right end of the terminal."""
    return (
        f'<text class="sans {cls}" x="{right}" y="71" font-size="16" font-weight="600" text-anchor="end" '
        f'fill="{GOLD_LIGHT}">{text}</text>'
    )


def channel_mark(key: str, cx: float, cy: float, r: float, size: float, off: bool = False) -> str:
    """The mark of a channel: its letter on a circle, in its colour or greyed out."""
    _, mark, color = CHANNELS[key]
    return (
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{OFF if off else color}"/>'
        f'<text class="sans" x="{cx}" y="{cy + size * 0.36}" font-size="{size}" font-weight="700" '
        f'text-anchor="middle" fill="#ffffff">{mark}</text>'
    )


def hero() -> str:
    """
    The hero: from a command to a post written, illustrated, reviewed and ready on every channel.

    Returns:
        The SVG document
    """
    tl = Timeline(length=16.0, fade=14.8)
    css = [
        "@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}",
        ".float{animation:float 6s ease-in-out infinite}",
    ]
    portrait = f'<g class="float"><image href="{portrait_uri()}" x="14" y="14" width="392" height="392"/></g>'

    scene = terminal(tl, "/montaigne:idea a post about Docker volumes", 430, 740, (0.4, 2.4))
    scene.append(terminal_result(tl.show("approved", 2.7), "✓ approved", 1152))

    # The pipeline: each stage lights up in turn.
    stages = [
        ("idea", 2.7),
        ("plan", 3.5),
        ("research", 4.3),
        ("write", 5.1),
        ("illustrate", 7.5),
        ("review", 8.9),
        ("promote", 10.6),
    ]
    for i, (stage, at) in enumerate(stages):
        x = 430 + i * 107
        lit = tl.show(f"stage{i}", at, lasts=0.25)
        scene.append(f'<rect x="{x}" y="110" width="98" height="34" rx="17" fill="{CARD}" stroke="{BORDER}"/>')
        scene.append(
            f'<text class="sans" x="{x + 49}" y="132" font-size="15" text-anchor="middle" fill="{MUTED}">{stage}</text>'
        )
        scene.append(
            f'<g class="{lit}"><rect x="{x}" y="110" width="98" height="34" rx="17" fill="{NAVY}"/>'
            f'<text class="sans" x="{x + 49}" y="132" font-size="15" font-weight="600" text-anchor="middle" '
            f'fill="{GOLD_LIGHT}">{stage}</text></g>'
        )

    # plan: the page appears.
    page = tl.show("page", 3.5, hidden="opacity:0;transform:translateY(8px)", shown="opacity:1;transform:translateY(0)")
    scene.append(
        f'<g class="{page}"><rect x="430" y="160" width="380" height="240" rx="12" fill="{CARD}" stroke="{BORDER}" '
        f'stroke-width="1.5"/></g>'
    )

    # research: the sources come in, then make room for the picture.
    for i, label in enumerate(["official docs", "5 references", "your notes"]):
        x = 460 + i * 110
        chip = tl.show(
            f"source{i}",
            4.4 + i * 0.2,
            hidden="opacity:0;transform:translateY(-6px)",
            shown="opacity:1;transform:translateY(0)",
            until=7.4,
        )
        scene.append(
            f'<g class="{chip}"><rect x="{x}" y="206" width="100" height="28" rx="14" fill="{PAPER}" stroke="{GOLD}"/>'
            f'<text class="sans" x="{x + 50}" y="225" font-size="13" text-anchor="middle" fill="{GOLD_DARK}">{label}'
            f"</text></g>"
        )

    # write: the lines of the post, with the quill going along them.
    lines = [
        (282, 230, 9, NAVY),
        (302, 330, 6, INK_LINE),
        (318, 312, 6, INK_LINE),
        (334, 336, 6, INK_LINE),
        (350, 288, 6, INK_LINE),
        (366, 322, 6, INK_LINE),
        (382, 196, 6, INK_LINE),
    ]
    t = 5.2
    quill_frames: list[Frame] = [
        (0, "opacity:0;transform:translate(450px,286px)"),
        (5.0, "opacity:0;transform:translate(450px,286px)"),
    ]
    for i, (y, width, height, color) in enumerate(lines):
        start, end = t, t + 0.28
        grow = tl.grow(f"line{i}", start, end)
        scene.append(
            f'<rect class="grow {grow}" x="450" y="{y}" width="{width}" height="{height}" rx="{height / 2}" '
            f'fill="{color}"/>'
        )
        tip_y = y + height / 2
        quill_frames.append((start, f"opacity:1;transform:translate(450px,{tip_y}px)"))
        quill_frames.append((end, f"opacity:1;transform:translate({450 + width}px,{tip_y}px)"))
        t = end + 0.04
    last = f"opacity:0;transform:translate({450 + lines[-1][1]}px,{lines[-1][0] + lines[-1][2] / 2}px)"
    quill_frames += [(t + 0.25, last), (tl.length, last)]
    quill_class = tl.frames("quillmove", quill_frames)
    css.append(f".{quill_class}{{opacity:0}}")

    # illustrate: the hero picture, drawn by hand, then coloured.
    outline = tl.frames(
        "outline",
        [
            (0, "stroke-dashoffset:1"),
            (7.6, "stroke-dashoffset:1", "ease-in-out"),
            (8.5, "stroke-dashoffset:0"),
            (tl.gone, "stroke-dashoffset:0"),
            (tl.gone + 0.01, "stroke-dashoffset:1"),
            (tl.length, "stroke-dashoffset:1"),
        ],
    )
    colour = tl.show("colour", 8.2, lasts=0.5)
    scene.append(
        f'<g class="{colour}">'
        f'<rect x="450" y="176" width="340" height="92" rx="6" fill="#f1e4c4"/>'
        f'<circle cx="735" cy="206" r="15" fill="{GOLD_LIGHT}"/>'
        f'<path d="M450 268 L450 250 C520 232 590 248 650 238 C700 230 750 244 790 236 L790 268 Z" fill="#cdb98c"/>'
        f'<path d="M548 256 L548 206 L582 206 L582 256 Z" fill="#9c8a6a"/>'
        f'<path d="M544 206 L544 196 L552 196 L552 201 L561 201 L561 196 L569 196 L569 201 L578 201 L578 196 '
        f'L586 196 L586 206 Z" fill="#9c8a6a"/>'
        f'<path d="M562 222 L568 222 L568 234 L562 234 Z" fill="{NAVY}"/>'
        f"</g>"
    )
    stroke = f'fill="none" stroke="{GOLD_DARK}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"'
    for d in [
        "M450 182 Q450 176 456 176 L784 176 Q790 176 790 182 L790 262 Q790 268 784 268 L456 268 Q450 268 450 262 Z",
        "M450 250 C520 232 590 248 650 238 C700 230 750 244 790 236",
        "M548 256 L548 206 L544 206 L544 196 L552 196 L552 201 L561 201 L561 196 L569 196 L569 201 L578 201 "
        "L578 196 L586 196 L586 206 L582 206 L582 256",
        "M720 206 A15 15 0 1 0 750 206 A15 15 0 1 0 720 206",
        "M612 200 q6 -6 12 0 q6 -6 12 0",
    ]:
        scene.append(f'<path class="draw {outline}" pathLength="1" d="{d}" {stroke}/>')

    scene.append(f'<g class="{quill_class}">{quill()}</g>')

    # review: the score climbs while the checks pass.
    card = tl.show("card", 8.9, hidden="opacity:0;transform:scale(.92)", shown="opacity:1;transform:scale(1)")
    scene.append(
        f'<g class="pop {card}"><rect x="830" y="160" width="340" height="76" rx="12" fill="{CARD}" stroke="{GOLD}" '
        f'stroke-width="1.5"/>'
        f'<text class="sans" x="850" y="184" font-size="12" font-weight="600" letter-spacing="1.5" fill="{MUTED}">'
        f"REVIEW</text>"
        f'<text class="sans" x="902" y="222" font-size="16" fill="{MUTED}">/100</text></g>'
    )
    for score, at, until in [("78", 9.0, 9.55), ("86", 9.55, 10.0), ("92", 10.0, None)]:
        cls = tl.show(f"score{score}", at, lasts=0.15, until=until)
        scene.append(
            f'<text class="serif {cls}" x="850" y="222" font-size="34" font-weight="700" fill="{NAVY}">{score}</text>'
        )
    for i, check in enumerate(["style guide", "SEO", "sources"]):
        cls = tl.show(f"check{i}", 9.2 + i * 0.4, lasts=0.2)
        scene.append(
            f'<text class="sans {cls}" x="1052" y="{186 + i * 20}" font-size="14" fill="{TEXT}">'
            f'<tspan fill="{GOLD}" font-weight="700">✓</tspan> {check}</text>'
        )
    exceptional = tl.show("exceptional", 10.1)
    scene.append(
        f'<text class="sans {exceptional}" x="946" y="221" font-size="11" font-weight="700" letter-spacing="1" '
        f'fill="{GOLD}">EXCEPTIONAL</text>'
    )

    # promote: one post per channel, ready for a click.
    for i, key in enumerate(["x", "substack", "linkedin", "medium"]):
        x = 830 + (i % 2) * 175
        y = 250 + (i // 2) * 80
        cls = tl.show(
            f"channel{i}",
            10.8 + i * 0.35,
            hidden="opacity:0;transform:translateX(24px)",
            shown="opacity:1;transform:translateX(0)",
        )
        scene.append(
            f'<g class="{cls}"><rect x="{x}" y="{y}" width="165" height="70" rx="12" fill="{CARD}" stroke="{BORDER}" '
            f'stroke-width="1.5"/>{channel_mark(key, x + 30, y + 35, 17, 16)}'
            f'<text class="sans" x="{x + 56}" y="{y + 31}" font-size="15" font-weight="700" fill="{NAVY}">'
            f"{CHANNELS[key][0]}</text>"
            f'<text class="sans" x="{x + 56}" y="{y + 51}" font-size="12.5" fill="{GOLD_DARK}">'
            f"✓ ready to post</text></g>"
        )

    label = (
        "Montaigne, the AI blog engine for Claude Code: you type /montaigne:idea with a topic and the idea is "
        "approved; the pipeline lights up stage by stage as the post is planned, researched from the official docs, "
        "five references and your notes, written line by line with a quill, illustrated with a hand-drawn picture, "
        "reviewed with a score that climbs to 92 out of 100 as the style guide, SEO and sources checks pass, and "
        "promoted with a post ready for X, Substack, LinkedIn and Medium."
    )
    body = portrait + f'<g class="{tl.fade_out("scene")}">{"".join(scene)}</g>'
    return svg_document(label, "".join(css) + tl.css(), body)


def column_label(x: int, text: str) -> str:
    """A small capitalised label above a column."""
    return (
        f'<text class="sans" x="{x}" y="124" font-size="12" font-weight="700" letter-spacing="1.5" fill="{MUTED}">'
        f"{text}</text>"
    )


def onboarding() -> str:
    """
    The onboarding: Montaigne reads the blog's posts, learns its voice and settings, and writes the profile
    and the style guide.

    Returns:
        The SVG document
    """
    tl = Timeline(length=14.0, fade=12.6)
    static = [
        column_label(40, "YOUR POSTS"),
        column_label(420, "WHAT MONTAIGNE LEARNS"),
        column_label(800, "WHAT IT WRITES"),
    ]
    scene = terminal(tl, "/montaigne:onboarding", 40, 1120, (0.3, 1.3))
    scene.append(terminal_result(tl.show("done", 11.0), "✓ profile and style guide written", 1140))

    # The posts, read one by one.
    static.append(
        f'<rect x="40" y="134" width="340" height="256" rx="12" fill="{CARD}" stroke="{BORDER}" stroke-width="1.5"/>'
    )
    static.append(f'<text class="mono" x="58" y="160" font-size="14" font-weight="700" fill="{NAVY}">_posts/</text>')
    posts = [
        "2025-03-11-docker-volumes.md",
        "2025-05-02-python-packaging.md",
        "2025-09-18-kubernetes-probes.md",
        "2026-01-27-git-worktrees.md",
        "2026-06-10-ollama-locally.md",
    ]
    for i, post in enumerate(posts):
        y = 174 + i * 42
        row = tl.show(
            f"post{i}",
            1.5 + i * 0.12,
            hidden="opacity:0;transform:translateX(-12px)",
            shown="opacity:1;transform:translateX(0)",
        )
        scan_at = 2.6 + i * 0.7
        scan = tl.show(f"scan{i}", scan_at, lasts=0.15, until=scan_at + 0.55)
        read = tl.show(f"read{i}", scan_at + 0.55, lasts=0.2)
        scene.append(
            f'<g class="{row}"><rect x="52" y="{y}" width="316" height="34" rx="7" fill="{PAPER}"/>'
            f'<rect class="{scan}" x="52" y="{y}" width="316" height="34" rx="7" fill="{GOLD_LIGHT}" '
            f'fill-opacity=".45"/>'
            f'<text class="mono" x="66" y="{y + 22}" font-size="13" fill="{TEXT}">{post}</text>'
            f'<text class="sans {read}" x="354" y="{y + 23}" font-size="15" font-weight="700" text-anchor="end" '
            f'fill="{GOLD}">✓</text></g>'
        )

    # What it learns from them.
    facts = [
        ("voice", "first person, plain words"),
        ("audience", "developers"),
        ("structure", "intro · steps · what I learned"),
        ("code", "bash, python, yaml"),
        ("categories", "DevOps, Python, AI, Tools"),
        ("channels", "X, Medium, Substack"),
    ]
    for i, (key, value) in enumerate(facts):
        y = 134 + i * 44
        chip = tl.show(
            f"fact{i}",
            3.0 + i * 0.62,
            hidden="opacity:0;transform:translateX(-20px)",
            shown="opacity:1;transform:translateX(0)",
        )
        scene.append(
            f'<g class="{chip}"><rect x="420" y="{y}" width="340" height="36" rx="18" fill="{CARD}" stroke="{GOLD}"/>'
            f'<text class="sans" x="438" y="{y + 23}" font-size="13" font-weight="700" fill="{GOLD_DARK}">{key}</text>'
            f'<text class="sans" x="528" y="{y + 23}" font-size="13" fill="{TEXT}">{value}</text></g>'
        )

    # What it writes: the profile, then the style guide, line by line.
    files = [
        (
            ".montaigne/profile.yml",
            134,
            128,
            6.8,
            [
                (0, "blog:", ""),
                (1, "title:", " My Dev Blog"),
                (1, "audience:", " developers"),
                (0, "categories:", " [DevOps, Python, AI, Tools]"),
                (0, "channels:", " [x, medium, substack]"),
            ],
        ),
        (
            ".montaigne/style.md",
            274,
            116,
            8.9,
            [
                (0, "# Style guide", ""),
                (0, "- First person, plain words", ""),
                (0, "- Code blocks name their language", ""),
                (0, "- End with “What I learned”", ""),
            ],
        ),
    ]
    n = 0
    for name, top, height, at, lines in files:
        card = tl.show(
            f"file{n}", at, hidden="opacity:0;transform:translateY(8px)", shown="opacity:1;transform:translateY(0)"
        )
        scene.append(
            f'<g class="{card}"><rect x="800" y="{top}" width="360" height="{height}" rx="12" fill="{CARD}" '
            f'stroke="{BORDER}" stroke-width="1.5"/>'
            f'<text class="mono" x="816" y="{top + 24}" font-size="13" font-weight="700" fill="{NAVY}">'
            f"{name}</text></g>"
        )
        for j, (indent, key, value) in enumerate(lines):
            y = top + 46 + j * 19
            start = at + 0.4 + j * 0.36
            grow = tl.grow(f"write{n}", start, start + 0.32)
            heading = key.startswith("#")
            scene.append(
                f'<clipPath id="clip{n}"><rect class="grow {grow}" x="816" y="{y - 14}" width="336" height="19"/>'
                f"</clipPath>"
                f'<text class="mono" clip-path="url(#clip{n})" x="{816 + indent * 16}" y="{y}" font-size="12.5" '
                f'fill="{NAVY if key.endswith(":") or heading else TEXT}" font-weight="{700 if heading else 400}">'
                f'{key}<tspan fill="{TEXT}">{value}</tspan></text>'
            )
            n += 1
        n += 1

    label = (
        "Montaigne's onboarding: you type /montaigne:onboarding; Montaigne reads your posts one by one, learns your "
        "voice, audience, structure, code languages, categories and channels, and writes the blog's profile, "
        ".montaigne/profile.yml, and its style guide, .montaigne/style.md, line by line."
    )
    body = "".join(static) + f'<g class="{tl.fade_out("scene")}">{"".join(scene)}</g>'
    return svg_document(label, tl.css(), body)


def calendar() -> str:
    """
    The calendar: a post moves from idea to published, and its distribution flags light up channel by channel
    until no post has a gap.

    Returns:
        The SVG document
    """
    tl = Timeline(length=14.0, fade=12.6)
    scene = terminal(tl, "/montaigne:calendar", 40, 1120, (0.3, 1.2))
    scene.append(terminal_result(tl.show("gaps", 1.5, until=9.9), "1 post in progress · 2 distribution gaps", 1140))
    scene.append(terminal_result(tl.show("nogaps", 10.3), "✓ every post on every channel", 1140))

    static: list[str] = []
    columns = ["idea", "planned", "draft", "published"]
    for i, column in enumerate(columns):
        x = 40 + i * 285
        static.append(
            f'<rect x="{x}" y="108" width="265" height="288" rx="12" fill="{LANE}"/>'
            f'<rect x="{x + 12}" y="118" width="241" height="28" rx="14" fill="{NAVY}"/>'
            f'<text class="sans" x="{x + 132}" y="137" font-size="14" font-weight="700" text-anchor="middle" '
            f'fill="{GOLD_LIGHT}">{column}</text>'
        )

    def card(x: int, y: int, title: str, meta: str, stroke: str = BORDER) -> str:
        return (
            f'<rect x="{x}" y="{y}" width="241" height="68" rx="10" fill="{CARD}" stroke="{stroke}" '
            f'stroke-width="1.5"/>'
            f'<text class="sans" x="{x + 14}" y="{y + 27}" font-size="15" font-weight="700" fill="{NAVY}">'
            f"{title}</text>"
            f'<text class="sans" x="{x + 14}" y="{y + 50}" font-size="12.5" fill="{MUTED}">{meta}</text>'
        )

    def slot(column: int, row: int) -> tuple[int, int]:
        return 52 + column * 285, 158 + row * 78

    order = ["x", "linkedin", "medium", "substack"]

    def marks(x: int, y: int, lit: dict[int, str | None]) -> str:
        """The four channel marks of a card: greyed out, with the lit ones on top (None: lit, still)."""
        out = []
        for k, key in enumerate(order):
            cx, cy = x + 150 + k * 24, y + 46
            out.append(channel_mark(key, cx, cy, 10, 10, off=True))
            if k in lit:
                cls = lit[k]
                mark = channel_mark(key, cx, cy, 10, 10)
                out.append(mark if cls is None else f'<g class="pop {cls}">{mark}</g>')
        return "".join(out)

    def light(name: str, at: float) -> str:
        return tl.show(name, at, hidden="opacity:0;transform:scale(.4)", shown="opacity:1;transform:scale(1)")

    # The posts that stay where they are.
    for column, row, title, meta in [
        (0, 0, "Rust for Pythonistas", "Tools"),
        (0, 1, "RAG on a laptop", "AI"),
        (1, 0, "Helm in ten minutes", "DevOps · Jan 5"),
        (2, 0, "uv in practice", "Python · Dec 22"),
    ]:
        static.append(card(*slot(column, row), title, meta))
    x, y = slot(3, 0)
    static.append(card(x, y, "Git worktrees", "Tools · Nov 27") + marks(x, y, {0: None, 1: None, 2: None, 3: None}))
    # A published post with two gaps, filled at the end.
    x, y = slot(3, 1)
    static.append(card(x, y, "Ollama locally", "AI · Dec 10") + marks(x, y, {0: None, 1: None}))
    for k, at in [(2, 9.4), (3, 9.8)]:
        cx, cy = x + 150 + k * 24, y + 46
        scene.append(f'<g class="pop {light(f"late{k}", at)}">{channel_mark(order[k], cx, cy, 10, 10)}</g>')

    # The post that moves from idea to published, then goes out on every channel.
    x, y = slot(3, 2)
    stops = [slot(0, 2), slot(1, 1), slot(2, 1), slot(3, 2)]
    offsets = [f"transform:translate({sx - x}px,{sy - y}px)" for sx, sy in stops]
    move = tl.frames(
        "move",
        [
            (0, f"opacity:0;{offsets[0]}"),
            (1.6, f"opacity:0;{offsets[0]}", "ease-out"),
            (1.9, f"opacity:1;{offsets[0]}"),
            (2.8, f"opacity:1;{offsets[0]}", "ease-in-out"),
            (3.4, f"opacity:1;{offsets[1]}"),
            (4.6, f"opacity:1;{offsets[1]}", "ease-in-out"),
            (5.2, f"opacity:1;{offsets[2]}"),
            (6.4, f"opacity:1;{offsets[2]}", "ease-in-out"),
            (7.0, f"opacity:1;{offsets[3]}"),
            (tl.gone, f"opacity:1;{offsets[3]}"),
            (tl.gone + 0.01, f"opacity:0;{offsets[0]}"),
            (tl.length, f"opacity:0;{offsets[0]}"),
        ],
    )
    date = tl.show("date", 3.5)
    flags = tl.show("flags", 7.0)
    lit = marks(x, y, {k: light(f"flag{k}", 7.6 + k * 0.45) for k in range(4)})
    scene.append(
        f'<g class="{move}">{card(x, y, "Docker volumes", "DevOps", stroke=GOLD)}'
        f'<text class="sans {date}" x="{x + 62}" y="{y + 50}" font-size="12.5" fill="{MUTED}">· Jan 12</text>'
        f'<g class="{flags}">{lit}</g></g>'
    )

    label = (
        "Montaigne's calendar: you type /montaigne:calendar on a board with four columns, idea, planned, draft and "
        "published; a post on Docker volumes moves from idea to published, then its distribution flags light up for "
        "X, LinkedIn, Medium and Substack, the two gaps of an older post are filled, and no post is left with a gap."
    )
    body = "".join(static) + f'<g class="{tl.fade_out("scene")}">{"".join(scene)}</g>'
    return svg_document(label, tl.css(), body)


def typed_line(
    tl: Timeline, name: str, text: str, x: int, y: int, typed: tuple[float, float], keep_cursor: bool = False
) -> list[str]:
    """
    A line typed after a prompt, in a terminal of several lines.

    Args:
        tl: The scene's timeline
        name: Prefix of the line's animations
        text: The text typed
        x: Left edge of the prompt
        y: Baseline of the line
        typed: Seconds at which the typing starts and ends
        keep_cursor: Whether the cursor stays, blinking, after the line is typed

    Returns:
        The line's elements
    """
    start, end = typed
    width = round(10.2 * len(text))
    steps = f"steps({len(text)},end)"
    clip = tl.grow(f"{name}type", start, end, timing=steps)
    moved = f"transform:translateX({width}px)"
    after = 1 if keep_cursor else 0
    cursor = tl.frames(
        f"{name}cursor",
        [
            (0, "opacity:0;transform:translateX(0)"),
            (start - 0.3, "opacity:0;transform:translateX(0)"),
            (start - 0.29, "opacity:1;transform:translateX(0)"),
            (start, "opacity:1;transform:translateX(0)", steps),
            (end, f"opacity:1;{moved}"),
            (end + 0.3, f"opacity:{after};{moved}"),
            (tl.gone, f"opacity:{after};{moved}"),
            (tl.gone + 0.01, "opacity:0;transform:translateX(0)"),
            (tl.length, "opacity:0;transform:translateX(0)"),
        ],
    )
    prompt = tl.show(f"{name}prompt", start - 0.3, lasts=0.01)
    text_x = x + 24
    return [
        f'<clipPath id="{name}clip"><rect class="grow {clip}" x="{text_x}" y="{y - 18}" width="{width}" height="24"/>'
        f"</clipPath>",
        f'<text class="mono {prompt}" x="{x}" y="{y}" font-size="17" fill="{GOLD_LIGHT}">❯</text>',
        f'<text class="mono" x="{text_x}" y="{y}" font-size="17" fill="{PAPER}" textLength="{width}" '
        f'lengthAdjust="spacingAndGlyphs" clip-path="url(#{name}clip)">{text}</text>',
        f'<g class="blink"><rect class="{cursor}" x="{text_x + 1}" y="{y - 15}" width="9" height="19" '
        f'fill="{GOLD_LIGHT}"/></g>',
    ]


def install() -> str:
    """
    The install: the two commands in a terminal, and what they install, skill by skill.

    Returns:
        The SVG document
    """
    tl = Timeline(length=12.0, fade=10.6)
    static = [
        f'<rect x="40" y="36" width="600" height="360" rx="12" fill="{NAVY}"/>',
        f'<circle cx="64" cy="58" r="6" fill="#e0685a"/><circle cx="84" cy="58" r="6" fill="{GOLD_LIGHT}"/>'
        f'<circle cx="104" cy="58" r="6" fill="#7fb77e"/>',
        f'<text class="mono" x="340" y="63" font-size="13" text-anchor="middle" fill="{MUTED}">claude</text>',
        f'<text class="sans" x="680" y="62" font-size="12" font-weight="700" letter-spacing="1.5" fill="{MUTED}">'
        f"WHAT YOU GET</text>",
    ]
    scene: list[str] = []

    def output(name: str, at: float, y: int, text: str, color: str = GOLD_LIGHT) -> str:
        cls = tl.show(name, at, lasts=0.2)
        return f'<text class="mono {cls}" x="64" y="{y}" font-size="15" fill="{color}">{text}</text>'

    scene += typed_line(tl, "add", "claude plugin marketplace add sasadangelo/montaigne", 64, 106, (0.4, 2.0))
    scene.append(output("added", 2.3, 136, "✓ Marketplace montaigne added"))
    scene += typed_line(tl, "inst", "claude plugin install montaigne@montaigne", 64, 186, (2.9, 4.3))
    scene.append(output("installed", 4.6, 216, f"✓ Installed montaigne {VERSION}"))
    scene += typed_line(tl, "first", "/montaigne:onboarding", 64, 300, (7.4, 8.4), keep_cursor=True)
    scene.append(output("next", 8.7, 330, "→ learns your blog and your voice"))

    # What the plugin brings: every skill, then the agent and the Jekyll plugins.
    skills = [
        "onboarding",
        "advisor",
        "idea",
        "planner",
        "research",
        "writer",
        "illustrator",
        "review",
        "refresh",
        "calendar",
        "kpi",
        "social",
        "medium-mirror",
        "medium-importer",
        "style",
        "blog",
    ]
    scene.append(output("contents", 4.8, 242, f"  {len(skills)} skills · 1 agent · 2 Jekyll plugins", "#a9a08f"))
    for i, skill in enumerate(skills):
        x = 680 + (i % 3) * 165
        y = 76 + (i // 3) * 38
        cls = tl.show(
            f"skill{i}",
            4.9 + i * 0.12,
            hidden="opacity:0;transform:scale(.6)",
            shown="opacity:1;transform:scale(1)",
            lasts=0.25,
        )
        scene.append(
            f'<g class="pop {cls}"><rect x="{x}" y="{y}" width="150" height="30" rx="15" fill="{CARD}" '
            f'stroke="{BORDER}" stroke-width="1.5"/><circle cx="{x + 18}" cy="{y + 15}" r="4" fill="{GOLD}"/>'
            f'<text class="mono" x="{x + 30}" y="{y + 20}" font-size="12.5" fill="{NAVY}">{skill}</text></g>'
        )
    for i, (what, kind) in enumerate([("researcher", "agent"), ("medium_edition · social_image", "Jekyll plugins")]):
        y = 310 + i * 40
        cls = tl.show(
            f"extra{i}",
            6.8 + i * 0.25,
            hidden="opacity:0;transform:translateY(8px)",
            shown="opacity:1;transform:translateY(0)",
        )
        scene.append(
            f'<g class="{cls}"><rect x="680" y="{y}" width="480" height="30" rx="15" fill="{PAPER}" stroke="{GOLD}"/>'
            f'<text class="sans" x="698" y="{y + 20}" font-size="13" font-weight="700" fill="{GOLD_DARK}">{kind}</text>'
            f'<text class="mono" x="808" y="{y + 20}" font-size="13" fill="{NAVY}">{what}</text></g>'
        )

    label = (
        "Installing Montaigne in Claude Code: you type claude plugin marketplace add sasadangelo/montaigne, then "
        f"claude plugin install montaigne@montaigne; the plugin's {NUMBERS[len(skills)]} skills appear one by one, "
        "from onboarding to blog, with the researcher agent and two Jekyll plugins, and the first command is "
        "/montaigne:onboarding, which learns your blog and your voice."
    )
    body = "".join(static) + f'<g class="{tl.fade_out("scene")}">{"".join(scene)}</g>'
    return svg_document(label, tl.css(), body)


def main() -> None:
    """Write every scene to docs/assets/."""
    for name, scene in [("hero", hero), ("onboarding", onboarding), ("calendar", calendar), ("install", install)]:
        (OUT / f"{name}.svg").write_text(scene(), encoding="utf-8")


if __name__ == "__main__":
    main()
