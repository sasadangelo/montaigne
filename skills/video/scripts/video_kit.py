"""
video_kit.py — what a video's scenes are drawn with: the theme, the timing of the spoken lines, shapes and text.

A video's scenes.py (written by the video skill for each video) imports it:

    from video_kit import Frame

    def hook(f: Frame):
        f.text("When was AI born?", f.cx, f.y(0.2), 72 * f.u, alpha=f.on(0))
        year = round(f.lerp(2022, 1950, f.since(f.cue(2).start, 1.5)))
        f.text(str(year), f.cx, f.cy, 220 * f.u, color="accent", alpha=f.on(1))

    SCENES = {"long": {1: hook}, "short": {1: hook}}

A scene is a function of the frame, drawn 30 times a second. f.t is the time in the scene, in seconds; f.cue(i) the
i-th spoken line of the scene, with its start and end; f.on(i) rises from 0 to 1 as line i begins, so a drawing
appears with the words that name it. Sizes are pixels of the frame: multiply by f.u (1 on a 1080-pixel short
side) to keep them right in 16:9 and 9:16. f.portrait tells a vertical short, to lay the scene out for it.

render.py draws the background, the watermark and the captions around each scene, and fades scenes in and out.
"""

from __future__ import annotations
import hashlib
import math
import shutil
import subprocess
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
import skia

SANS = ["Inter", "Helvetica Neue", "Helvetica", "Arial", "Roboto", "DejaVu Sans", "Liberation Sans"]
MONO = ["JetBrains Mono", "SF Mono", "Menlo", "Monaco", "DejaVu Sans Mono", "Liberation Mono", "Courier New"]
DEFAULT_ACCENTS = ["#a78bfa", "#60a5fa", "#2dd4bf", "#fbbf24", "#fb923c", "#f472b6"]
CACHE: Path | None = None  # render.py sets it: where SVG images are turned into PNG once


# ------------------------------------------------------------------------------------------- colours


def _hex(value: str) -> tuple[int, int, int]:
    value = value.strip().lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    if len(value) != 6:
        raise ValueError(f"not a colour: #{value}")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


@dataclass
class Theme:
    background: tuple[str, str] = ("#0c1016", "#192232")  # a diagonal gradient, top left to bottom right
    text: str = "#ffffff"
    muted: str = "#9ca3af"
    surface: str = "#1e293b"
    border: str = "#334155"
    caption_fill: str = "#0b0f14"
    accents: list[str] = field(default_factory=lambda: list(DEFAULT_ACCENTS))
    font: str = ""  # a font family; empty: the first of SANS installed
    mono: str = ""
    watermark: str = ""

    @classmethod
    def from_profile(cls, profile) -> Theme:
        theme = cls()
        settings = profile.get("video.theme") or {}
        palette = settings.get("accents") or profile.get("illustrations.palette")
        if isinstance(palette, list) and palette:
            theme.accents = [str(c) for c in palette] + DEFAULT_ACCENTS[len(palette) :]
        background = settings.get("background")
        if isinstance(background, list) and len(background) == 2:
            theme.background = (str(background[0]), str(background[1]))
        elif isinstance(background, str) and background:
            theme.background = (background, background)
        for name in ("text", "muted", "surface", "border", "font", "mono"):
            if settings.get(name):
                setattr(theme, name, str(settings[name]))
        mark = profile.get("video.watermark")
        if mark is None or mark == "":
            url = str(profile.get("blog.url") or "")
            mark = url.split("//", 1)[-1].split("/", 1)[0].removeprefix("www.")
        theme.watermark = str(mark or "")
        return theme

    def resolve(self, name: str) -> str:
        """A colour by name (text, muted, surface, border, accent, accent2…) or as #hex."""
        if name.startswith("#"):
            return name
        if name == "accent":
            return self.accents[0]
        if name.startswith("accent") and name[6:].isdigit():
            return self.accents[(int(name[6:]) - 1) % len(self.accents)]
        if hasattr(self, name) and isinstance(getattr(self, name), str):
            return getattr(self, name)
        raise ValueError(f"unknown colour '{name}': text, muted, surface, border, accent, accent2… or #hex")


def color(theme: Theme, name: str, alpha: float = 1.0) -> int:
    r, g, b = _hex(theme.resolve(name))
    return skia.ColorSetARGB(round(255 * clamp(alpha)), r, g, b)


# ---------------------------------------------------------------------------------------------- time


def clamp(x: float, low: float = 0.0, high: float = 1.0) -> float:
    return low if x < low else high if x > high else x


def ease(x: float) -> float:
    """Slow, fast, slow: the default motion."""
    x = clamp(x)
    return 4 * x * x * x if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def ease_out(x: float) -> float:
    x = clamp(x)
    return 1 - (1 - x) ** 3


def ease_in(x: float) -> float:
    x = clamp(x)
    return x * x * x


def pop(x: float) -> float:
    """Overshoots a little and settles: for something that lands."""
    x = clamp(x)
    c = 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


@dataclass
class Cue:
    index: int
    text: str
    start: float  # seconds from the start of the scene
    end: float


# ------------------------------------------------------------------------------------------- fonts


@lru_cache(maxsize=16)
def _family(wanted: tuple[str, ...]) -> str:
    manager = skia.FontMgr()
    for name in wanted:
        if not name:
            continue
        face = manager.matchFamilyStyle(name, skia.FontStyle.Normal())
        if face is not None and face.getFamilyName().lower() == name.lower():
            return name
    return ""


@lru_cache(maxsize=256)
def _font(family: str, weight: str, size: float) -> skia.Font:
    style = {
        "bold": skia.FontStyle.Bold(),
        "regular": skia.FontStyle.Normal(),
        "italic": skia.FontStyle.Italic(),
        "semibold": skia.FontStyle(600, skia.FontStyle.kNormal_Width, skia.FontStyle.kUpright_Slant),
        "light": skia.FontStyle(300, skia.FontStyle.kNormal_Width, skia.FontStyle.kUpright_Slant),
    }.get(weight, skia.FontStyle.Bold())
    face = skia.Typeface(family, style) if family else skia.Typeface.MakeDefault()
    font = skia.Font(face, size)
    font.setEdging(skia.Font.Edging.kSubpixelAntiAlias)
    font.setSubpixel(True)
    return font


def wrap(font: skia.Font, text: str, width: float) -> list[str]:
    """The text in lines no wider than width, broken between words."""
    lines: list[str] = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split():
            candidate = f"{line} {word}".strip()
            if line and font.measureText(candidate) > width:
                lines.append(line)
                line = word
            else:
                line = candidate
        lines.append(line)
    return lines


# ------------------------------------------------------------------------------------------- frame


class Frame:
    """One frame of a scene: the canvas, the time, the scene's spoken lines, and what to draw with."""

    def __init__(
        self,
        canvas: skia.Canvas,
        width: int,
        height: int,
        t: float,
        duration: float,
        cues: list[Cue],
        theme: Theme,
        root: Path | None = None,
        version: str = "long",
    ):
        self.canvas = canvas
        self.w, self.h = width, height
        self.t = t
        self.duration = duration
        self.cues = cues
        self.theme = theme
        self.root = root or Path.cwd()
        self.version = version

    # -- layout
    @property
    def u(self) -> float:
        """1 on a 1080-pixel short side: multiply sizes by it."""
        return min(self.w, self.h) / 1080

    @property
    def portrait(self) -> bool:
        return self.h > self.w

    @property
    def cx(self) -> float:
        return self.w / 2

    @property
    def cy(self) -> float:
        return self.h / 2

    def x(self, share: float) -> float:
        return self.w * share

    def y(self, share: float) -> float:
        return self.h * share

    # -- time
    def cue(self, index: int) -> Cue:
        """The scene's spoken line index (negative from the end); past the last, the last."""
        if not self.cues:
            return Cue(0, "", 0.0, self.duration)
        if index < 0:
            index += len(self.cues)
        return self.cues[max(0, min(index, len(self.cues) - 1))]

    @property
    def current(self) -> int:
        """The index of the line being said now."""
        current = 0
        for cue in self.cues:
            if self.t >= cue.start:
                current = cue.index
        return current

    def since(self, start: float, duration: float = 0.6, easing=ease) -> float:
        """0 before start, rising to 1 over duration seconds."""
        if duration <= 0:
            return 1.0 if self.t >= start else 0.0
        return easing(clamp((self.t - start) / duration))

    def on(self, index: int, duration: float = 0.6, delay: float = 0.0, easing=ease) -> float:
        """Rises from 0 to 1 as line index begins (plus delay seconds)."""
        return self.since(self.cue(index).start + delay, duration, easing)

    def during(self, start: float, end: float, fade: float = 0.4) -> float:
        """1 between start and end, fading in and out."""
        return min(self.since(start, fade), 1 - self.since(end - fade, fade))

    @staticmethod
    def lerp(a: float, b: float, p: float) -> float:
        return a + (b - a) * p

    # -- paint
    def color(self, name: str, alpha: float = 1.0) -> int:
        return color(self.theme, name, alpha)

    def _paint(self, colour: str, alpha: float, stroke: float | None = None, dash=None) -> skia.Paint:
        paint = skia.Paint(AntiAlias=True, Color=self.color(colour, alpha))
        if stroke is not None:
            paint.setStyle(skia.Paint.kStroke_Style)
            paint.setStrokeWidth(stroke)
            paint.setStrokeCap(skia.Paint.kRound_Cap)
            paint.setStrokeJoin(skia.Paint.kRound_Join)
            if dash:
                paint.setPathEffect(skia.DashPathEffect.Make(list(dash), 0))
        return paint

    @contextmanager
    def group(self, alpha: float = 1.0, x: float = 0, y: float = 0, scale: float = 1.0, rotate: float = 0.0):
        """Draw what follows moved, scaled around (x, y), turned, or faded, together."""
        self.canvas.save()
        if alpha < 1:
            self.canvas.saveLayerAlpha(None, round(255 * clamp(alpha)))
        self.canvas.translate(x, y)
        if scale != 1:
            self.canvas.scale(scale, scale)
        if rotate:
            self.canvas.rotate(rotate)
        try:
            yield self
        finally:
            if alpha < 1:
                self.canvas.restore()
            self.canvas.restore()

    # -- shapes
    def rect(self, x, y, w, h, radius=0, fill=None, stroke=None, width=2.0, alpha=1.0, dash=None):
        """A box from its top left corner; fill and stroke are colour names or #hex."""
        if alpha <= 0:
            return
        shape = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), radius, radius)
        if fill:
            self.canvas.drawRRect(shape, self._paint(fill, alpha))
        if stroke:
            self.canvas.drawRRect(shape, self._paint(stroke, alpha, width, dash))

    def circle(self, cx, cy, r, fill=None, stroke=None, width=2.0, alpha=1.0, dash=None):
        if alpha <= 0 or r <= 0:
            return
        if fill:
            self.canvas.drawCircle(cx, cy, r, self._paint(fill, alpha))
        if stroke:
            self.canvas.drawCircle(cx, cy, r, self._paint(stroke, alpha, width, dash))

    def glow(self, cx, cy, r, colour="accent", alpha=0.6):
        """A soft light around a point."""
        if alpha <= 0:
            return
        shader = skia.GradientShader.MakeRadial(
            (cx, cy), r, [self.color(colour, alpha), self.color(colour, 0)], [0.0, 1.0]
        )
        self.canvas.drawCircle(cx, cy, r, skia.Paint(AntiAlias=True, Shader=shader))

    def path(
        self,
        points,
        colour="accent",
        width=4.0,
        alpha=1.0,
        progress=1.0,
        close=False,
        fill=None,
        smooth=False,
        dash=None,
    ):
        """A line through the points, drawn up to progress (0 to 1) of its length; smooth for a curve."""
        if alpha <= 0 or len(points) < 2 or progress <= 0:
            return
        shape = _smooth(points) if smooth else _polyline(points)
        if close:
            shape.close()
        if fill:
            self.canvas.drawPath(shape, self._paint(fill, alpha))
        if progress < 1:
            measure = skia.PathMeasure(shape, False)
            part = skia.Path()
            measure.getSegment(0, measure.getLength() * clamp(progress), part, True)
            shape = part
        if colour:
            self.canvas.drawPath(shape, self._paint(colour, alpha, width, dash))

    def line(self, x1, y1, x2, y2, colour="muted", width=3.0, alpha=1.0, progress=1.0, dash=None):
        self.path([(x1, y1), (x2, y2)], colour, width, alpha, progress, dash=dash)

    def arrow(self, x1, y1, x2, y2, colour="muted", width=3.0, alpha=1.0, progress=1.0, head=None):
        """A line with a head at its end, drawn from (x1, y1) up to progress."""
        if alpha <= 0 or progress <= 0:
            return
        ex, ey = self.lerp(x1, x2, clamp(progress)), self.lerp(y1, y2, clamp(progress))
        self.line(x1, y1, ex, ey, colour, width, alpha)
        head = head or width * 4.5
        angle = math.atan2(y2 - y1, x2 - x1)
        tip = [
            (ex - head * math.cos(angle - 0.45), ey - head * math.sin(angle - 0.45)),
            (ex, ey),
            (ex - head * math.cos(angle + 0.45), ey - head * math.sin(angle + 0.45)),
        ]
        self.path(tip, colour, width, alpha)

    def person(self, cx, cy, size, colour="accent2", alpha=1.0):
        """A person: a head and shoulders, size tall, centred on (cx, cy)."""
        if alpha <= 0:
            return
        head = size * 0.22
        self.circle(cx, cy - size * 0.24, head, fill=colour, alpha=alpha)
        body = skia.Path()
        top, bottom, half = cy + size * 0.04, cy + size * 0.5, size * 0.36
        body.moveTo(cx - half, bottom)
        body.cubicTo(cx - half, top - size * 0.02, cx + half, top - size * 0.02, cx + half, bottom)
        body.close()
        self.canvas.drawPath(body, self._paint(colour, alpha))

    # -- text
    def font(self, size: float, weight: str = "bold", mono: bool = False) -> skia.Font:
        family = (
            _family(((self.theme.mono,) if self.theme.mono else ()) + tuple(MONO))
            if mono
            else _family(((self.theme.font,) if self.theme.font else ()) + tuple(SANS))
        )
        return _font(family, weight, round(size, 1))

    def text(
        self,
        value,
        x,
        y,
        size=48.0,
        colour="text",
        weight="bold",
        align="center",
        alpha=1.0,
        max_width=None,
        mono=False,
        line_height=1.18,
        anchor="middle",
    ):
        """
        Text at (x, y): align left, center or right of x; anchor top, middle or bottom of the block at y. Wrapped to
        max_width when given. Returns the block's width and height.
        """
        font = self.font(size, weight, mono)
        lines = wrap(font, str(value), max_width) if max_width else str(value).split("\n")
        metrics = font.getMetrics()
        step = size * line_height
        height = step * (len(lines) - 1) + (metrics.fDescent - metrics.fAscent)
        top = y - {"top": 0, "middle": height / 2, "bottom": height}[anchor]
        widest = max((font.measureText(line) for line in lines), default=0)
        if alpha > 0:
            paint = self._paint(colour, alpha)
            for n, line in enumerate(lines):
                width = font.measureText(line)
                left = {"left": x, "center": x - width / 2, "right": x - width}[align]
                self.canvas.drawString(line, left, top - metrics.fAscent + n * step, font, paint)
        return widest, height

    def measure(self, value, size=48.0, weight="bold", mono=False) -> float:
        return self.font(size, weight, mono).measureText(str(value))

    def label(
        self,
        value,
        cx,
        cy,
        size=32.0,
        colour="accent",
        fill="surface",
        alpha=1.0,
        pad=None,
        weight="semibold",
        stroke=True,
    ):
        """A word in a rounded box, centred on (cx, cy): a pill. Returns its width and height."""
        pad = pad if pad is not None else size * 0.55
        width = self.measure(value, size, weight) + pad * 2
        height = size * 1.7
        if alpha > 0:
            self.rect(
                cx - width / 2,
                cy - height / 2,
                width,
                height,
                height / 2.6,
                fill=fill,
                stroke=colour if stroke else None,
                width=max(2, size / 14),
                alpha=alpha,
            )
            self.text(value, cx, cy, size, colour, weight, alpha=alpha)
        return width, height

    def card(self, x, y, w, h, title="", body="", colour="accent", alpha=1.0, size=None):
        """A panel with a coloured edge, a title and a line of text under it."""
        if alpha <= 0:
            return
        size = size or 34 * self.u
        self.rect(x, y, w, h, 18 * self.u, fill="surface", stroke="border", width=2, alpha=alpha)
        self.rect(x, y + 14 * self.u, 7 * self.u, h - 28 * self.u, 4 * self.u, fill=colour, alpha=alpha)
        if title:
            self.text(
                title,
                x + 34 * self.u,
                y + h * (0.36 if body else 0.5),
                size,
                "text",
                "bold",
                "left",
                alpha,
                max_width=w - 60 * self.u,
            )
        if body:
            self.text(
                body,
                x + 34 * self.u,
                y + h * 0.68,
                size * 0.62,
                "muted",
                "regular",
                "left",
                alpha,
                max_width=w - 60 * self.u,
            )

    # -- images
    def image(self, path, x, y, w, h, alpha=1.0, fit="contain", radius=0.0):
        """An image of the blog (PNG, JPEG, WebP or SVG) in the box, by path from the blog's root."""
        if alpha <= 0:
            return
        source = Path(path)
        if not source.is_absolute():
            source = self.root / source
        picture = _image(str(source), round(w), round(h))
        iw, ih = picture.width(), picture.height()
        scale = min(w / iw, h / ih) if fit == "contain" else max(w / iw, h / ih)
        dw, dh = iw * scale, ih * scale
        target = skia.Rect.MakeXYWH(x + (w - dw) / 2, y + (h - dh) / 2, dw, dh)
        paint = skia.Paint(AntiAlias=True, Color=skia.ColorSetARGB(round(255 * clamp(alpha)), 255, 255, 255))
        self.canvas.save()
        if radius:
            self.canvas.clipRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), radius, radius), True)
        elif fit == "cover":
            self.canvas.clipRect(skia.Rect.MakeXYWH(x, y, w, h))
        self.canvas.drawImageRect(picture, target, skia.SamplingOptions(skia.FilterMode.kLinear), paint)
        self.canvas.restore()


def _polyline(points) -> skia.Path:
    shape = skia.Path()
    shape.moveTo(*points[0])
    for point in points[1:]:
        shape.lineTo(*point)
    return shape


def _smooth(points) -> skia.Path:
    """A curve through the points (Catmull-Rom as cubic Béziers)."""
    shape = skia.Path()
    shape.moveTo(*points[0])
    pts = [points[0], *points, points[-1]]
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        shape.cubicTo(*c1, *c2, *p2)
    return shape


@lru_cache(maxsize=64)
def _image(path: str, width: int, height: int) -> skia.Image:
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"no image at {source}")
    if source.suffix.lower() == ".svg":
        return skia.Image.open(str(_svg_png(source, width, height)))
    return skia.Image.open(str(source))


def _svg_png(source: Path, width: int, height: int) -> Path:
    """An SVG as a PNG twice the size it is drawn at, with rsvg-convert (its text included), kept in CACHE."""
    folder = CACHE or Path.home() / ".cache" / "montaigne" / "video-images"
    folder.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(f"{source}|{source.stat().st_mtime_ns}|{width}|{height}".encode()).hexdigest()[:12]
    target = folder / f"{source.stem}-{digest}.png"
    if target.is_file():
        return target
    if shutil.which("rsvg-convert"):
        size = 2 * max(width, height)
        subprocess.run(
            ["rsvg-convert", "-a", "-w", str(size), "-h", str(size), "-o", str(target), str(source)], check=True
        )
        return target
    dom = skia.SVGDOM.MakeFromStream(skia.Stream.MakeFromFile(str(source)))  # text needs rsvg-convert
    size = dom.containerSize()
    scale = 2 * max(width / max(size.width(), 1), height / max(size.height(), 1))
    picture = surface(max(1, round(size.width() * scale)), max(1, round(size.height() * scale)))
    canvas = picture.getCanvas()
    canvas.scale(scale, scale)
    dom.render(canvas)
    picture.makeImageSnapshot().save(str(target), skia.kPNG)
    return target


# ----------------------------------------------------------------------------- what frames every scene


def surface(width: int, height: int) -> skia.Surface:
    """A picture to draw on, its pixels always in RGBA order: skia's native order is BGRA on Linux and Windows,
    and ffmpeg reads the frames as rgba."""
    info = skia.ImageInfo.Make(width, height, skia.ColorType.kRGBA_8888_ColorType, skia.AlphaType.kPremul_AlphaType)
    return skia.Surface.MakeRaster(info)


def background(canvas: skia.Canvas, width: int, height: int, theme: Theme) -> None:
    top, bottom = (_hex(c) for c in theme.background)
    shader = skia.GradientShader.MakeLinear(
        [(0, 0), (width, height)], [skia.ColorSetRGB(*top), skia.ColorSetRGB(*bottom)]
    )
    canvas.drawPaint(skia.Paint(Shader=shader))


def watermark(f: Frame) -> None:
    if f.theme.watermark:
        f.text(f.theme.watermark, 40 * f.u, 44 * f.u, 22 * f.u, "muted", "semibold", "left", 0.9)


def caption(f: Frame, value: str, alpha: float = 1.0) -> None:
    """The line being said, in a dark box: low in 16:9; in a vertical short above the apps' buttons."""
    if not value or alpha <= 0:
        return
    size = (46 if f.portrait else 34) * f.u
    width = f.w * (0.84 if f.portrait else 0.7)
    font = f.font(size, "semibold")
    lines = wrap(font, value, width)
    step = size * 1.25
    height = step * len(lines) + size * 0.7
    widest = max(font.measureText(line) for line in lines) + size * 1.2
    bottom = f.h * 0.72 if f.portrait else f.h - 34 * f.u
    top = bottom - height
    f.rect(f.cx - widest / 2, top, widest, height, 12 * f.u, fill="caption_fill", alpha=0.82 * alpha)
    for n, line in enumerate(lines):
        f.text(line, f.cx, top + size * 0.35 + step * (n + 0.5), size, "text", "semibold", alpha=alpha)


def placeholder(f: Frame, number: int, title: str, visual: list[str]) -> None:
    """A scene not drawn yet: its title and what it should show, so a preview still runs."""
    f.text(title, f.cx, f.y(0.3), 64 * f.u, "text", alpha=f.since(0, 0.5), max_width=f.w * 0.8)
    f.text(f"Scene {number} — to draw", f.cx, f.y(0.3) - 80 * f.u, 26 * f.u, "accent", "semibold")
    if visual:
        f.text(
            " ".join(visual),
            f.cx,
            f.y(0.48),
            30 * f.u,
            "muted",
            "regular",
            max_width=f.w * 0.7,
            anchor="top",
            alpha=f.since(0.3, 0.5),
        )
