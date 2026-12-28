#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6", "numpy>=1.26", "skia-python>=87.6"]
# ///
"""
render.py — a video from its script, its voice and its scenes: the MP4, the captions (.srt) and YouTube's chapters.

It reads <video.dir>/<video>/: script.md, the voice's audio/manifest-<version>.json (voice.py) and scenes.py, the
drawings of the scenes (video_kit.py). Each scene lasts as long as its spoken lines, with short pauses between
them; a scene scenes.py does not draw yet shows its title and what it should show. ffmpeg encodes the frames
with the voice into <video.out>/<video>/<video>-<version>.mp4 (default videos/<video>/, a folder Finder shows).
The long version keeps its captions apart, in an .srt file for YouTube; the others have them burned in, for
phones without sound, and need none.

<video.out>/<video>/ holds only what is uploaded: the MP4s, the long version's .srt and the thumbnails. The chapters
(<video>-chapters.txt, for the YouTube description) go beside publish.md in <video.dir>/<video>/; what is made only
to look at (the sheets, the scenes line by line, the stills, the previews) in its cache/.

Usage:
  uv run render.py <video>                          # every version with a voice
  uv run render.py <video> --version short
  uv run render.py <video> --preview --scenes 1-2   # a quick draft of some scenes, to judge the style
  uv run render.py <video> --sheet                  # one frame of every scene in one picture
  uv run render.py <video> --lines 3-5              # scenes 3 to 5 line by line: one picture each
  uv run render.py <video> --still 3@4.5            # scene 3, 4.5 seconds in, as a PNG
  uv run render.py <video> --thumbnail              # only the thumbnails, one per version (made with every render)
Options: --captions on|off (the version's default otherwise), --fps 30, --draft (a script not approved yet)
"""

from __future__ import annotations
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "scripts"))
import storyboard  # noqa: E402
import video_kit  # noqa: E402
from montaigne_profile import Profile, load_profile_or_exit  # noqa: E402

LEAD = 0.35  # seconds of quiet before a scene's first line
PAUSE = 0.35  # between two lines
TAIL = 0.6  # after a scene's last line
FADE = 0.3  # scenes fade in and out
RATE = 48000  # the audio track's sample rate
LOUDNESS = -16.0  # LUFS: the level of spoken videos on YouTube and the social apps, which turn louder ones down
TRUE_PEAK = -1.5  # dBTP
CHAPTER_MIN = 10  # YouTube wants chapters of 10 seconds at least


class RenderError(Exception):
    """The video cannot be made: no voice, a script changed since the voice, a scene that fails."""


@dataclass
class TimedScene:
    scene: storyboard.Scene
    start: float  # seconds from the start of the video
    duration: float
    cues: list[video_kit.Cue] = field(default_factory=list)  # starts relative to the scene
    clips: list[tuple[float, str]] = field(default_factory=list)  # (start in the video, file)

    @property
    def end(self) -> float:
        return self.start + self.duration


def timeline(version: storyboard.Version, manifest: dict) -> list[TimedScene]:
    """Each scene's start and length from the lengths of its lines; each line's start in its scene."""
    by_scene: dict[int, list[dict]] = {}
    for cue in manifest["cues"]:
        by_scene.setdefault(cue["scene"], []).append(cue)
    scenes, clock = [], 0.0
    for scene in version.scenes:
        spoken = sorted(by_scene.get(scene.number, []), key=lambda c: c["line"])
        if [c["text"] for c in spoken] != scene.lines:
            raise RenderError(
                f"scene {scene.number} of '{version.name}' changed since its voice was made: run voice.py again"
            )
        timed = TimedScene(scene, clock, 0.0)
        at = LEAD
        for n, cue in enumerate(spoken):
            timed.cues.append(video_kit.Cue(n, cue["text"], at, at + cue["seconds"]))
            timed.clips.append((clock + at, cue["file"]))
            at += cue["seconds"] + (PAUSE if n < len(spoken) - 1 else 0)
        timed.duration = at + TAIL
        clock += timed.duration
        scenes.append(timed)
    return scenes


def load_manifest(folder: Path, version: str) -> dict:
    path = folder / "audio" / f"manifest-{version}.json"
    if not path.is_file():
        raise RenderError(f"no voice for '{version}' yet: run voice.py first ({path} is missing)")
    return json.loads(path.read_text(encoding="utf-8"))


def _scenes_module(folder: Path):
    path = folder / "scenes.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location(f"scenes_{folder.name.replace('-', '_')}", path)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as e:
        raise RenderError(f"scenes.py does not load: {e}\n{traceback.format_exc(limit=3)}") from e
    return module


def load_scenes(folder: Path) -> dict:
    """SCENES from the video's scenes.py: version → scene number → a function of the frame."""
    module = _scenes_module(folder)
    if module is None:
        return {}
    scenes = getattr(module, "SCENES", None)
    if not isinstance(scenes, dict):
        raise RenderError("scenes.py has no SCENES = {'long': {1: draw, …}, 'short': {…}}")
    return scenes


def load_thumbnails(folder: Path) -> dict:
    """THUMBNAIL from the video's scenes.py: {version: a function of one still frame}; {} when it has none.

    A single function is the long video's thumbnail; {'long': …, 'short': …} draws one for each version.
    """
    module = _scenes_module(folder)
    drawing = getattr(module, "THUMBNAIL", None) if module is not None else None
    if drawing is None:
        return {}
    drawings = drawing if isinstance(drawing, dict) else {"long": drawing}
    if not all(callable(d) for d in drawings.values()):
        raise RenderError("scenes.py: THUMBNAIL is a function of the frame, or {'long': draw, 'short': draw}")
    return drawings


# -------------------------------------------------------------------------------------------- frames


class Painter:
    """Draws any moment of a version: the background, the scene, the watermark and the caption."""

    def __init__(
        self,
        profile: Profile,
        folder: Path,
        version: storyboard.Version,
        timed: list[TimedScene],
        drawings: dict,
        captions: bool,
        size: tuple[int, int] | None = None,
    ):
        self.width, self.height = size or version.format["size"]
        self.surface = video_kit.surface(self.width, self.height)
        self.theme = video_kit.Theme.from_profile(profile)
        self.root = profile.root
        self.version = version
        self.timed = timed
        self.drawings = drawings.get(version.name, {}) if drawings else {}
        self.captions = captions
        video_kit.CACHE = folder / "cache" / "images"

    def scene_at(self, seconds: float) -> TimedScene:
        for timed in self.timed:
            if seconds < timed.end:
                return timed
        return self.timed[-1]

    def draw(self, seconds: float):
        timed = self.scene_at(seconds)
        return self.draw_scene(timed, seconds - timed.start)

    def draw_scene(self, timed: TimedScene, t: float):
        canvas = self.surface.getCanvas()
        canvas.save()
        video_kit.background(canvas, self.width, self.height, self.theme)
        f = video_kit.Frame(
            canvas, self.width, self.height, t, timed.duration, timed.cues, self.theme, self.root, self.version.name
        )
        first = timed is self.timed[0]
        fade = min(1.0 if first else f.since(0, FADE, video_kit.ease_out), 1 - f.since(timed.duration - FADE, FADE))
        drawing = self.drawings.get(timed.scene.number)
        canvas.save()
        if fade < 1:
            canvas.saveLayerAlpha(None, round(255 * video_kit.clamp(fade)))
        try:
            if drawing is None:
                video_kit.placeholder(f, timed.scene.number, timed.scene.title, timed.scene.visual)
            else:
                drawing(f)
        except Exception as e:
            canvas.restoreToCount(1)
            raise RenderError(
                f"scene {timed.scene.number} of '{self.version.name}' failed at {t:.2f} s: {e}\n"
                + traceback.format_exc(limit=-2)
            ) from e
        if fade < 1:
            canvas.restore()
        canvas.restore()
        video_kit.watermark(f)
        if self.captions:
            cue = _cue_at(timed, t)
            if cue is not None:
                shown = min(f.since(cue.start - 0.05, 0.12), 1 - f.since(_caption_end(timed, cue) - 0.1, 0.12))
                video_kit.caption(f, cue.text, shown)
        canvas.restore()
        return self.surface


def _cue_at(timed: TimedScene, t: float):
    current = None
    for cue in timed.cues:
        if t >= cue.start - 0.05 and t < _caption_end(timed, cue):
            current = cue
    return current


def _caption_end(timed: TimedScene, cue) -> float:
    """A caption stays until the next line starts, or until the scene's tail."""
    following = [c.start for c in timed.cues if c.start > cue.start]
    return following[0] if following else min(cue.end + TAIL, timed.duration)


# --------------------------------------------------------------------------------------------- audio


def audio_track(folder: Path, timed: list[TimedScene], target: Path) -> Path:
    """The voice of every line at its time, in one WAV file, at the loudness of spoken videos."""
    import numpy as np

    total = timed[-1].end if timed else 0
    track = np.zeros(int(total * RATE) + RATE, dtype=np.int32)
    for scene in timed:
        for start, name in scene.clips:
            pcm = _decode(folder / "audio" / name)
            at = int(start * RATE)
            track[at : at + len(pcm)] += pcm[: max(0, len(track) - at)]
    pcm = np.clip(track[: int(total * RATE)], -32768, 32767).astype("<i2")
    target.parent.mkdir(parents=True, exist_ok=True)
    import wave

    raw = target.with_name(f"{target.stem}-raw.wav")
    with wave.open(str(raw), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(pcm.tobytes())
    return normalize(raw, target)


def normalize(source: Path, target: Path, loudness: float = LOUDNESS, peak: float = TRUE_PEAK) -> Path:
    """
    The track at the given loudness, measured first (ffmpeg's loudnorm in two passes, linear: the voice is not
    compressed). A voice engine gives clips at its own level, often far quieter than the videos around them.
    """
    settings = f"I={loudness}:TP={peak}:LRA=11"
    measured = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(source), "-af", f"loudnorm={settings}:print_format=json",
         "-f", "null", "-"],
        capture_output=True, text=True,
    )  # fmt: skip
    found = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", measured.stderr)
    if measured.returncode != 0 or not found:
        raise RenderError(f"ffmpeg cannot measure the loudness of the voice: {measured.stderr[-300:]}")
    values = json.loads(found.group(0))
    if float(values["input_i"]) == float("-inf"):  # silence: nothing to level
        shutil.copyfile(source, target)
        return target
    second = (
        f"loudnorm={settings}:measured_I={values['input_i']}:measured_TP={values['input_tp']}"
        f":measured_LRA={values['input_lra']}:measured_thresh={values['input_thresh']}"
        f":offset={values['target_offset']}:linear=true"
    )
    done = subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(source), "-af", second, "-ar", str(RATE), "-ac", "1", str(target)],
        capture_output=True, text=True,
    )  # fmt: skip
    if done.returncode != 0:
        raise RenderError(f"ffmpeg cannot level the voice: {done.stderr[:300]}")
    return target


def _decode(path: Path):
    import numpy as np

    if not path.is_file():
        raise RenderError(f"the clip {path.name} is missing: run voice.py again")
    done = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(RATE), "-"],
        capture_output=True,
    )
    if done.returncode != 0:
        raise RenderError(f"ffmpeg cannot read {path.name}: {done.stderr.decode(errors='replace')[:300]}")
    return np.frombuffer(done.stdout, dtype="<i2").astype(np.int32)


# --------------------------------------------------------------------------------------------- video


def encode(
    painter: Painter, timed: list[TimedScene], audio: Path, target: Path, fps: int = 30, quick: bool = False, log=print
) -> Path:
    """Every frame of the scenes, with the voice, into an MP4."""
    start, end = timed[0].start, timed[-1].end
    frames = int(round((end - start) * fps))
    target.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{painter.width}x{painter.height}", "-r", str(fps), "-i", "-",
        "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", "-i", str(audio),
        "-c:v", "libx264", "-preset", "veryfast" if quick else "medium", "-crf", "23" if quick else "19",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-shortest", str(target),
    ]  # fmt: skip
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    began, step = time.time(), max(1, frames // 10)
    try:
        for n in range(frames):
            surface = painter.draw(start + n / fps)
            process.stdin.write(surface.makeImageSnapshot().tobytes())
            if n and n % step == 0:
                log(f"  {n * 100 // frames}% ({n}/{frames} frames, {time.time() - began:.0f} s)")
        process.stdin.close()
    except BrokenPipeError:
        pass
    except BaseException:
        process.kill()
        raise
    error = process.stderr.read().decode(errors="replace")
    if process.wait() != 0:
        raise RenderError(f"ffmpeg failed: {error[:500]}")
    return target


def still(painter: Painter, scene: TimedScene, t: float, target: Path) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    painter.draw_scene(scene, t).makeImageSnapshot().save(str(target), video_kit.skia.kPNG)
    return target


THUMBNAIL_SIZE = (1280, 720)  # YouTube's for a video: 16:9, at least 640 wide, under 2 MB


def thumbnail_size(version: storyboard.Version) -> tuple[int, int]:
    """1280×720 for a landscape video; a vertical one keeps its own size (1080×1920 for Shorts)."""
    width, height = version.format["size"]
    return THUMBNAIL_SIZE if width >= height else (width, height)


def thumbnail_path(out: Path, video: str, version: str) -> Path:
    return out / (f"{video}-thumbnail.jpg" if version == "long" else f"{video}-{version}-thumbnail.jpg")


def title_thumbnail(f: video_kit.Frame, title: str) -> None:
    """The thumbnail of a video whose scenes.py draws none: its title, large, the part before a colon in colour."""
    head, _, tail = title.partition(":")
    if tail.strip():
        f.text(head.strip(), f.cx, f.y(0.4), 150 * f.u, "accent", anchor="bottom", max_width=f.w * 0.86)
        f.text(tail.strip(), f.cx, f.y(0.46), 92 * f.u, "text", anchor="top", max_width=f.w * 0.86)
    else:
        f.text(title, f.cx, f.cy, 130 * f.u, "accent", max_width=f.w * 0.86)


def thumbnail(
    profile: Profile,
    folder: Path,
    title: str,
    target: Path,
    drawing=None,
    size: tuple[int, int] = THUMBNAIL_SIZE,
    version: str = "long",
) -> Path:
    """A thumbnail, a JPEG: scenes.py's THUMBNAIL for the version (sizes times f.u, as in a scene), or the title."""
    width, height = size
    surface = video_kit.surface(width, height)
    canvas = surface.getCanvas()
    theme = video_kit.Theme.from_profile(profile)
    video_kit.CACHE = folder / "cache" / "images"
    video_kit.background(canvas, width, height, theme)
    f = video_kit.Frame(canvas, width, height, 0.0, 1.0, [], theme, profile.root, version)
    try:
        (drawing or (lambda frame: title_thumbnail(frame, title)))(f)
    except Exception as e:
        raise RenderError(f"the {version} thumbnail failed: {e}\n" + traceback.format_exc(limit=-2)) from e
    video_kit.watermark(f)
    target.parent.mkdir(parents=True, exist_ok=True)
    surface.makeImageSnapshot().save(str(target), video_kit.skia.kJPEG, 92)
    return target


def sheet(painter: Painter, timed: list[TimedScene], target: Path, columns: int = 4) -> Path:
    """One frame of every scene, complete (just before it fades out), in a grid with the scene numbers."""
    tiles = [
        (scene, max(0.0, scene.duration - FADE - 0.05), f"{scene.scene.number}. {scene.scene.title}"[:42])
        for scene in timed
    ]
    return _grid(painter, tiles, target, columns)


def lines(painter: Painter, scene: TimedScene, target: Path, columns: int = 4) -> Path:
    """
    One frame of a scene near the end of each of its spoken lines, labelled with the line: the scene as it builds,
    to check that every drawing appears with its words.
    """
    tiles = [
        (scene, cue.start + 0.85 * (cue.end - cue.start), f"{cue.index}: {cue.text}"[:60]) for cue in scene.cues
    ] or [(scene, max(0.0, scene.duration - FADE - 0.05), scene.scene.title)]
    return _grid(painter, tiles, target, columns)


def _grid(painter: Painter, tiles: list[tuple[TimedScene, float, str]], target: Path, columns: int) -> Path:
    skia = video_kit.skia
    tile_w = 480 if painter.width > painter.height else 270
    tile_h = round(tile_w * painter.height / painter.width)
    rows = (len(tiles) + columns - 1) // columns
    board = video_kit.surface(tile_w * columns, (tile_h + 34) * rows)
    canvas = board.getCanvas()
    canvas.clear(skia.ColorSetRGB(8, 10, 14))
    font = video_kit.Frame(canvas, 1, 1, 0, 0, [], painter.theme).font(16 if tile_w < 400 else 18, "semibold")
    for n, (scene, moment, label) in enumerate(tiles):
        image = painter.draw_scene(scene, moment).makeImageSnapshot()
        x, y = (n % columns) * tile_w, (n // columns) * (tile_h + 34)
        canvas.drawImageRect(
            image, skia.Rect.MakeXYWH(x, y + 34, tile_w, tile_h), skia.SamplingOptions(skia.FilterMode.kLinear)
        )
        canvas.save()
        canvas.clipRect(skia.Rect.MakeXYWH(x, y, tile_w - 6, 34))
        canvas.drawString(label, x + 8, y + 24, font, skia.Paint(AntiAlias=True, Color=skia.ColorWHITE))
        canvas.restore()
    target.parent.mkdir(parents=True, exist_ok=True)
    board.makeImageSnapshot().save(str(target), skia.kPNG)
    return target


# ------------------------------------------------------------------------------------ srt, chapters


def _stamp(seconds: float, srt: bool = True) -> str:
    ms = round(seconds * 1000)
    h, rest = divmod(ms, 3_600_000)
    m, rest = divmod(rest, 60_000)
    s, ms = divmod(rest, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}" if srt else (f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}")


def _two_lines(text: str, width: int = 42) -> str:
    """A caption in at most two lines, broken near the middle when it is long."""
    if len(text) <= width:
        return text
    words, best = text.split(), None
    for n in range(1, len(text.split())):
        first, second = " ".join(words[:n]), " ".join(words[n:])
        score = max(len(first), len(second))
        if best is None or score < best[0]:
            best = (score, f"{first}\n{second}")
    return best[1] if best else text


def srt(timed: list[TimedScene]) -> str:
    out, n = [], 0
    for scene in timed:
        for cue in scene.cues:
            n += 1
            end = _caption_end(scene, cue)
            out += [
                str(n),
                f"{_stamp(scene.start + cue.start)} --> {_stamp(scene.start + end)}",
                _two_lines(cue.text),
                "",
            ]
    return "\n".join(out)


def chapters(timed: list[TimedScene]) -> str:
    """YouTube's chapters: one per scene, from 0:00; a scene under 10 seconds joins the one before."""
    marks: list[tuple[float, str]] = []
    for scene in timed:
        if marks and scene.duration < CHAPTER_MIN:
            continue
        marks.append((0.0 if not marks else scene.start, scene.scene.title))
    return "\n".join(f"{_stamp(start, srt=False)} {title}" for start, title in marks) + "\n"


# ---------------------------------------------------------------------------------------------- main


def _option(args: list[str], name: str, default: str = "") -> str:
    return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else default


def _numbers(spec: str) -> set[int]:
    wanted = set()
    for part in spec.split(","):
        if "-" in part:
            a, b = part.split("-", 1)
            wanted |= set(range(int(a), int(b) + 1))
        elif part.strip():
            wanted.add(int(part))
    return wanted


def render(profile: Profile, video: str, args: list[str], log=print) -> list[Path]:
    script = storyboard.load(profile, video)
    if not script.approved and "--draft" not in args:
        raise RenderError("the script is not approved yet (status: approved in its front matter), or pass --draft")
    folder = storyboard.video_dir(profile, script.video)
    out, made = storyboard.out_dir(profile, script.video), []
    checks = folder / "cache"  # sheets, line by line, stills and previews: to look at, never to publish
    wanted = _option(args, "--version")
    if wanted and wanted not in script.versions:
        raise RenderError(f"no version '{wanted}' in the script: {', '.join(script.versions)}")

    def poster(name: str) -> Path:
        drawing = load_thumbnails(folder).get(name)
        size = thumbnail_size(script.versions[name])
        return thumbnail(profile, folder, script.title, thumbnail_path(out, script.video, name), drawing, size, name)

    if "--thumbnail" in args:
        return [poster(name) for name in ([wanted] if wanted else script.versions)]
    names = [wanted] if wanted else [n for n in script.versions if (folder / "audio" / f"manifest-{n}.json").is_file()]
    if not names:
        raise RenderError("no version has a voice yet: run voice.py first")
    drawings = load_scenes(folder)
    fps = int(_option(args, "--fps", "30"))
    for name in names:
        version = script.versions[name]
        timed = timeline(version, load_manifest(folder, name))
        flag = _option(args, "--captions")
        captions = version.format["captions"] if not flag else flag == "on"
        painter = Painter(profile, folder, version, timed, drawings, captions)
        missing = [s.number for s in version.scenes if s.number not in painter.drawings]
        if missing:
            log(f"{name}: scenes not drawn yet, shown as placeholders: {', '.join(map(str, missing))}")
        if "--still" in args:
            number, _, at = _option(args, "--still").partition("@")
            scene = next((s for s in timed if s.scene.number == int(number)), None)
            if scene is None:
                raise RenderError(f"no scene {number} in '{name}'")
            made.append(
                still(painter, scene, float(at or 0), checks / "stills" / f"{name}-{int(number):02d}-{at or 0}.png")
            )
            continue
        if "--sheet" in args:
            made.append(sheet(painter, timed, checks / f"{script.video}-{name}-sheet.png"))
            continue
        if "--lines" in args:
            numbers = _numbers(_option(args, "--lines", "1"))
            for scene in (s for s in timed if s.scene.number in numbers):
                made.append(lines(painter, scene, checks / f"{script.video}-{name}-lines-{scene.scene.number:02d}.png"))
            continue
        chosen = timed
        if "--scenes" in args or "--preview" in args:
            numbers = _numbers(_option(args, "--scenes", "1-2"))
            chosen = [s for s in timed if s.scene.number in numbers] or timed[:2]
        audio = audio_track(folder, timed, folder / "cache" / f"voice-{name}.wav")
        preview = chosen is not timed
        target = checks / f"{script.video}-{name}-preview.mp4" if preview else out / f"{script.video}-{name}.mp4"
        length = chosen[-1].end - chosen[0].start
        minutes, seconds = divmod(round(length), 60)
        size = f"{painter.width}×{painter.height}"
        log(
            f"{name}: {len(chosen)} scenes, {minutes}:{seconds:02d}, {size}"
            + (", captions burned in" if captions else "")
        )
        made.append(encode(painter, chosen, audio, target, fps, quick=preview, log=log))
        if not preview:
            if not captions:  # burned-in captions need no subtitle track: it would show the same words twice
                made.append(_write(out / f"{script.video}-{name}.srt", srt(timed)))
            if name == "long":
                made.append(_write(folder / f"{script.video}-chapters.txt", chapters(timed)))
            made.append(poster(name))
    return made


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def main() -> None:
    args = sys.argv[1:]
    if not args or args[0].startswith("--"):
        print(__doc__.split("Usage:")[1].rstrip(), file=sys.stderr)
        sys.exit(2)
    profile = load_profile_or_exit()
    try:
        for path in render(profile, args[0], args[1:], log=lambda line: print(line, file=sys.stderr)):
            print(path)
    except (storyboard.ScriptError, RenderError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
