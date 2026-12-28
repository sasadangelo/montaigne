"""The video skill: the script, the voice (with a fake engine), the timing, the drawing, the render, the upload."""

import io
import json
import math
import shutil
import struct
import wave
from pathlib import Path
import pytest

pytest.importorskip("skia")  # render.py draws with skia-python

import publish  # noqa: E402
import render  # noqa: E402
import storyboard  # noqa: E402
import voice  # noqa: E402

SCRIPT = """\
---
video: docker-volumes
posts: [docker-volumes]
status: approved
---

# Docker volumes in two minutes

## Long

### 1. Where does the data go?
> A container box, a file falling out of it.
Where does a container's data go when it stops?
Most people think it is gone.

### 2. Volumes
> The volume as a box outside the container.
A volume lives outside the container.
GPT-2 and GPT know nothing about it.

## Short

### 1. Gone?
- Your container stopped.
- Is the data gone?

## Pronunciation

- GPT-2: G P T two
- GPT: G P T

## Notes

- Not spoken.
"""


def write_script(profile, text: str = SCRIPT, video: str = "docker-volumes") -> Path:
    path = storyboard.video_dir(profile, video) / "script.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


# ---------------------------------------------------------------------------------------- the script


def test_the_script_is_read_by_version_scene_and_line(blog):
    write_script(blog)
    script = storyboard.load(blog, "docker-volumes")
    assert script.approved and script.title == "Docker volumes in two minutes" and script.language == "en"
    assert list(script.versions) == ["long", "short"]
    long = script.versions["long"]
    assert [(s.number, s.title) for s in long.scenes] == [(1, "Where does the data go?"), (2, "Volumes")]
    assert long.scenes[0].visual == ["A container box, a file falling out of it."]
    assert long.scenes[0].lines[1] == "Most people think it is gone."
    assert script.versions["short"].scenes[0].lines == ["Your container stopped.", "Is the data gone?"]
    assert long.format == {"size": (1920, 1080), "captions": False}
    assert script.versions["short"].format["size"] == (1080, 1920)
    assert "Not spoken" not in json.dumps([s.lines for s in long.scenes])
    assert "about 0:" in storyboard.summary(script)


def test_pronunciations_whole_words_longest_first(blog):
    write_script(blog)
    script = storyboard.load(blog, "docker-volumes")
    assert script.spoken("GPT-2 and GPT know nothing about it.") == "G P T two and G P T know nothing about it."
    assert script.spoken("GPTs") == "GPTs"


@pytest.mark.parametrize(
    "text, error",
    [
        ("## Long\nA line before any scene.\n", "before the first scene"),
        ("## Long\n### 1. A\nOne.\n### 1. B\nTwo.\n", "same number"),
        ("## Long\n### 1. A\n> only a visual\n", "nothing spoken"),
        ("# Title\n\n## Notes\n- a note\n", "no version"),
    ],
)
def test_a_script_out_of_format_says_where(blog, text, error):
    write_script(blog, text)
    with pytest.raises(storyboard.ScriptError, match=error):
        storyboard.load(blog, "docker-volumes")


# ----------------------------------------------------------------------------------------- the voice


class FakeEngine:
    """Writes a WAV of a tone, 0.08 s a character, and counts the lines it was asked for."""

    extension = "wav"

    def __init__(self):
        self.spoken = []

    def speak(self, text, target):
        self.spoken.append(text)
        tone(target, len(text) * 0.08)


def tone(target: Path, seconds: float, rate: int = 24000) -> None:
    frames = b"".join(
        struct.pack("<h", int(8000 * math.sin(2 * math.pi * 220 * n / rate))) for n in range(int(seconds * rate))
    )
    voice.write_wav(target, frames, rate)


def voiced(blog, text: str = SCRIPT):
    write_script(blog, text)
    script = storyboard.load(blog, "docker-volumes")
    s = voice.Settings("kokoro", "am_michael", "en")
    engine = FakeEngine()
    folder = voice.audio_dir(blog, "docker-volumes")
    manifests = {
        name: voice.make_version(engine, s, script, v, folder, log=lambda _: None)
        for name, v in script.versions.items()
    }
    return script, engine, folder, manifests, s


def test_one_clip_per_line_kept_until_the_line_changes(blog):
    script, engine, folder, manifests, s = voiced(blog)
    assert len(engine.spoken) == 6
    assert "G P T two and G P T know nothing about it." in engine.spoken
    cue = manifests["long"]["cues"][0]
    assert cue["text"] == "Where does a container's data go when it stops?"
    assert cue["seconds"] == pytest.approx(len(cue["spoken"]) * 0.08, abs=0.01)
    again = FakeEngine()
    voice.make_version(again, s, script, script.versions["long"], folder, log=lambda _: None)
    assert again.spoken == []  # nothing changed, nothing made
    changed = SCRIPT.replace("Most people think it is gone.", "Most people think it is lost.")
    write_script(blog, changed)
    script = storyboard.load(blog, "docker-volumes")
    voice.make_version(again, s, script, script.versions["long"], folder, log=lambda _: None)
    assert again.spoken == ["Most people think it is lost."]
    assert voice.prune(folder) == 1  # the clip of the old line


def test_voice_settings_by_language_and_profile(blog):
    write_script(blog, SCRIPT.replace("status: approved", "language: it"))
    script = storyboard.load(blog, "docker-volumes")
    assert voice.settings(blog, script).voice == "im_nicola"
    with pytest.raises(voice.VoiceError, match="no Polly voice"):
        voice.settings(blog, script, engine="polly")
    blog.data["video"] = {"voice": {"engine": "polly", "polly": "Bianca", "speed": 1.1}}
    s = voice.settings(blog, script)
    assert (s.engine, s.voice, s.speed) == ("polly", "Bianca", 1.1)
    with pytest.raises(voice.VoiceError, match="unknown voice engine"):
        voice.settings(blog, script, engine="festival")


def test_polly_writes_the_clip_and_explains_a_refusal(tmp_path):
    class Client:
        def synthesize_speech(self, **request):
            if request["VoiceId"] == "Nobody":
                raise RuntimeError("Voice Nobody is not available")
            assert request["Engine"] == "generative" and request["OutputFormat"] == "mp3"
            return {"AudioStream": io.BytesIO(b"ID3 mp3 bytes")}

    polly = voice.Polly(voice.Settings("polly", "Matthew", "en"), client=Client())
    polly.speak("Hello.", tmp_path / "a.mp3")
    assert (tmp_path / "a.mp3").read_bytes() == b"ID3 mp3 bytes"
    with pytest.raises(voice.VoiceError, match="Polly refused"):
        voice.Polly(voice.Settings("polly", "Nobody", "en"), client=Client()).speak("Hi.", tmp_path / "b.mp3")


# ---------------------------------------------------------------------------------------- the timing


def test_scenes_last_as_long_as_their_lines(blog):
    script, _, folder, manifests, _ = voiced(blog)
    timed = render.timeline(script.versions["long"], manifests["long"])
    first, second = timed
    seconds = [c["seconds"] for c in manifests["long"]["cues"]]
    assert first.cues[0].start == render.LEAD
    assert first.cues[1].start == pytest.approx(render.LEAD + seconds[0] + render.PAUSE)
    assert first.duration == pytest.approx(render.LEAD + seconds[0] + render.PAUSE + seconds[1] + render.TAIL)
    assert second.start == pytest.approx(first.duration)
    assert second.clips[0][0] == pytest.approx(first.duration + render.LEAD)


def test_a_script_changed_after_its_voice_is_refused(blog):
    script, _, _, manifests, _ = voiced(blog)
    write_script(blog, SCRIPT.replace("A volume lives outside the container.", "A volume lives outside."))
    changed = storyboard.load(blog, "docker-volumes")
    with pytest.raises(render.RenderError, match="run voice.py again"):
        render.timeline(changed.versions["long"], manifests["long"])


def test_captions_and_chapters(blog):
    script, _, _, manifests, _ = voiced(blog)
    timed = render.timeline(script.versions["long"], manifests["long"])
    srt = render.srt(timed)
    assert srt.startswith("1\n00:00:00,350 --> 00:00:0")
    assert "Where does a container's\ndata go when it stops?" in srt  # two lines on a phone
    assert render._two_lines("A caption that is far too long to stay on one line of a phone") == (
        "A caption that is far too long\nto stay on one line of a phone"
    )
    chapters = render.chapters(timed).splitlines()
    assert chapters[0] == "0:00 Where does the data go?"
    timed[1].duration = 30
    timed.append(render.TimedScene(timed[0].scene, 40.0, 5.0))  # under 10 seconds: no chapter of its own
    assert len(render.chapters(timed).splitlines()) == 2


# --------------------------------------------------------------------------------------- the drawing


def test_a_frame_has_the_theme_the_watermark_and_the_caption(blog):
    script, _, folder, manifests, _ = voiced(blog)
    version = script.versions["short"]
    timed = render.timeline(version, manifests["short"])
    painter = render.Painter(blog, folder, version, timed, {}, captions=True, size=(270, 480))
    frame = painter.draw_scene(timed[0], timed[0].cues[0].start + 0.5)
    assert frame.imageInfo().colorType() == render.video_kit.skia.ColorType.kRGBA_8888_ColorType  # ffmpeg reads rgba
    pixels = frame.toarray()
    assert pixels.shape == (480, 270, 4)
    assert tuple(pixels[2, 2, :3]) == pytest.approx((12, 16, 22), abs=3)  # the gradient's top left
    caption_band = pixels[int(480 * 0.62) : int(480 * 0.72), 60:210, :3]
    assert caption_band.max() > 200  # white caption text


def test_the_template_draws_every_scene_in_both_formats(blog):
    template = Path(render.HERE).parent / "templates" / "scenes.py"
    folder = storyboard.video_dir(blog, "docker-volumes")
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copy(template, folder / "scenes.py")
    svg = blog.root / "assets" / "img" / "what-ai-really-is-circles.svg"
    svg.write_text(
        "<svg xmlns='http://www.w3.org/2000/svg' width='760' height='430'><circle cx='380' cy='215' r='200'"
        " fill='#a78bfa'/></svg>"
    )
    drawings = render.load_scenes(folder)
    lines = "\n".join(f"Line {n}." for n in range(5))
    text = "---\nstatus: approved\n---\n## Long\n" + "".join(f"### {n}. Scene {n}\n{lines}\n" for n in range(1, 7))
    text += "## Short\n" + "".join(f"### {n}. Scene {n}\n{lines}\n" for n in range(1, 4))
    script, _, _, manifests, _ = voiced(blog, text)
    for name, size in (("long", (480, 270)), ("short", (270, 480))):
        version = script.versions[name]
        timed = render.timeline(version, manifests[name])
        painter = render.Painter(blog, folder, version, timed, drawings, captions=True, size=size)
        assert set(painter.drawings) == {s.number for s in version.scenes}
        for scene in timed:
            for moment in (0.1, scene.duration / 2, scene.duration - 0.05):
                painter.draw_scene(scene, moment)


def test_a_scene_that_fails_names_itself(blog):
    script, _, folder, manifests, _ = voiced(blog)
    version = script.versions["long"]
    timed = render.timeline(version, manifests["long"])

    def broken(f):
        f.text("x", 0, 0, colour="no-such-colour")

    painter = render.Painter(blog, folder, version, timed, {"long": {2: broken}}, captions=False, size=(320, 180))
    painter.draw_scene(timed[0], 0.5)  # not drawn yet: the placeholder
    with pytest.raises(render.RenderError, match="scene 2 of 'long' failed"):
        painter.draw_scene(timed[1], 0.5)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg is not installed")
def test_the_render_makes_the_videos_captions_chapters_and_a_sheet(blog):
    voiced(blog)
    made = render.render(blog, "docker-volumes", ["--fps", "10"], log=lambda _: None)
    names = sorted(p.name for p in made)
    assert names == [
        "docker-volumes-chapters.txt",
        "docker-volumes-long.mp4",
        "docker-volumes-long.srt",
        "docker-volumes-short-thumbnail.jpg",
        "docker-volumes-short.mp4",
        "docker-volumes-thumbnail.jpg",
    ]  # no .srt for the short: its captions are burned in
    uploads = {p.parent for p in made if not p.name.endswith("-chapters.txt")}
    assert uploads == {storyboard.out_dir(blog, "docker-volumes")}  # only what is uploaded, seen in Finder
    chapters = next(p for p in made if p.name.endswith("-chapters.txt"))
    assert chapters.parent == storyboard.video_dir(blog, "docker-volumes")  # beside publish.md
    assert storyboard.out_dir(blog, "docker-volumes") == blog.root / "videos" / "docker-volumes"
    long = next(p for p in made if p.name == "docker-volumes-long.mp4")
    with wave.open(str(storyboard.video_dir(blog, "docker-volumes") / "cache" / "voice-long.wav")) as track:
        assert track.getframerate() == render.RATE and track.getnframes() > render.RATE
    assert long.stat().st_size > 10_000
    sheet = render.render(blog, "docker-volumes", ["--sheet", "--version", "long"], log=lambda _: None)
    assert sheet[0].name == "docker-volumes-long-sheet.png" and sheet[0].stat().st_size > 1000
    assert sheet[0].parent == storyboard.video_dir(blog, "docker-volumes") / "cache"  # checks stay out of videos/
    poster = next(p for p in made if p.name == "docker-volumes-thumbnail.jpg")
    image = render.video_kit.skia.Image.open(str(poster))
    assert (image.width(), image.height()) == render.THUMBNAIL_SIZE and poster.read_bytes()[:2] == b"\xff\xd8"
    assert poster.stat().st_size < 2_000_000  # YouTube's limit
    vertical = render.video_kit.skia.Image.open(str(poster.with_name("docker-volumes-short-thumbnail.jpg")))
    assert (vertical.width(), vertical.height()) == (1080, 1920)  # a Short's thumbnail is vertical
    built = render.render(blog, "docker-volumes", ["--lines", "1-2", "--version", "long"], log=lambda _: None)
    assert [p.name for p in built] == ["docker-volumes-long-lines-01.png", "docker-volumes-long-lines-02.png"]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg is not installed")
def test_the_voice_is_levelled_to_the_loudness_of_spoken_videos(tmp_path):
    def level(path):
        measured = render.subprocess.run(
            ["ffmpeg", "-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True
        )
        return float(measured.stderr.rsplit("I:", 1)[1].split("LUFS")[0])

    frames = b"".join(struct.pack("<h", int(800 * math.sin(2 * math.pi * 220 * n / 48000))) for n in range(48000 * 4))
    voice.write_wav(tmp_path / "quiet.wav", frames, 48000)  # a voice engine's clip, far too quiet
    assert level(tmp_path / "quiet.wav") < -30
    render.normalize(tmp_path / "quiet.wav", tmp_path / "level.wav")
    assert level(tmp_path / "level.wav") == pytest.approx(render.LOUDNESS, abs=1.0)
    voice.write_wav(tmp_path / "silent.wav", b"\0\0" * 48000, 48000)
    render.normalize(tmp_path / "silent.wav", tmp_path / "still-silent.wav")  # nothing to level, no error
    assert (tmp_path / "still-silent.wav").is_file()


def test_a_draft_is_not_rendered(blog):
    voiced(blog, SCRIPT.replace("status: approved", "status: draft"))
    with pytest.raises(render.RenderError, match="not approved"):
        render.render(blog, "docker-volumes", [], log=lambda _: None)


# ---------------------------------------------------------------------------------------- the upload


def test_publish_copies_the_text_shows_the_file_and_opens_the_page(tmp_path, monkeypatch, capsys):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"mp4")
    done = {}
    monkeypatch.setattr(publish, "copy", lambda text: done.setdefault("copied", text) is not None)
    monkeypatch.setattr(publish, "reveal", lambda path: done.setdefault("revealed", path) is not None)
    monkeypatch.setattr(publish.webbrowser, "open", lambda url: done.setdefault("opened", url))
    monkeypatch.setattr("sys.argv", ["publish.py", "youtube", "--file", str(video), "--open"])
    monkeypatch.setattr("sys.stdin", io.StringIO("Docker volumes in two minutes\n\nThe description."))
    publish.main()
    assert done == {
        "copied": "Docker volumes in two minutes\n\nThe description.",
        "revealed": video,
        "opened": "https://www.youtube.com/upload",
    }
    assert "The text is on the clipboard." in capsys.readouterr().out
    monkeypatch.setattr("sys.argv", ["publish.py", "tiktok", "--file", str(tmp_path / "missing.mp4")])
    with pytest.raises(SystemExit):
        publish.main()


def test_the_thumbnails_come_from_scenes_py_or_else_from_the_title(blog):
    voiced(blog)
    folder = storyboard.video_dir(blog, "docker-volumes")
    (folder / "scenes.py").write_text(
        "def thumbnail(f):\n    f.text('Volumes', f.cx, f.cy, 200 * f.u)\n\n\nTHUMBNAIL = thumbnail\nSCENES = {}\n"
    )
    assert list(render.load_thumbnails(folder)) == ["long"]  # one function: the long video's
    made = render.render(blog, "docker-volumes", ["--thumbnail"], log=lambda _: None)
    assert [p.name for p in made] == ["docker-volumes-thumbnail.jpg", "docker-volumes-short-thumbnail.jpg"]
    assert all(p.stat().st_size > 5000 for p in made)  # the short without its own drawing: the title
    (folder / "scenes.py").write_text(
        "def wide(f):\n    f.text('Wide', f.cx, f.cy, 200 * f.u)\n\n\n"
        "def tall(f):\n    f.text('Tall', f.cx, f.cy, 200 * f.u)\n\n\n"
        "THUMBNAIL = {'long': wide, 'short': tall}\nSCENES = {}\n"
    )
    assert list(render.load_thumbnails(folder)) == ["long", "short"]
    short = render.render(blog, "docker-volumes", ["--thumbnail", "--version", "short"], log=lambda _: None)
    assert [p.name for p in short] == ["docker-volumes-short-thumbnail.jpg"]
    (folder / "scenes.py").write_text("THUMBNAIL = 'cover.png'\nSCENES = {}\n")
    with pytest.raises(render.RenderError, match="THUMBNAIL is a function"):
        render.load_thumbnails(folder)
