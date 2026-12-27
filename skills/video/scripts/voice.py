#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6", "numpy>=1.26", "kokoro-onnx>=0.4", "boto3>=1.34"]
# ///
"""
voice.py — the voice of a video: one audio clip per spoken line of the script, and their lengths.

Two voices:
- kokoro (the default): Kokoro, an open model (Apache 2.0) that runs on this computer, free. Its files (about
  350 MB) are downloaded once into ~/.cache/montaigne/kokoro (MONTAIGNE_KOKORO_DIR to change it).
- polly: Amazon Polly's generative voices, paid (about 30 dollars a million characters), with the AWS credentials
  of this computer (aws configure, or the usual AWS variables).

Each line is a clip in <video.dir>/<video>/audio/, named by what it says and how: a changed line is made again,
the others are kept. audio/manifest-<version>.json lists the clips with their lengths in seconds, which
render.py turns into the video's timing. The script must be approved (status: approved) unless --draft.

Usage:
  uv run voice.py <video>                       # every version of the script
  uv run voice.py <video> --version short       # one version
  uv run voice.py <video> --samples             # the first scene in a few voices, to choose one
  uv run voice.py <video> --dry-run             # what would be made, and Polly's cost
Options: --engine kokoro|polly, --voice NAME, --speed 1.0, --draft, --prune (delete the clips no line uses)
"""

import hashlib
import json
import os
import subprocess
import sys
import urllib.request
import wave
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import storyboard  # noqa: E402
from montaigne_profile import Profile, load_profile_or_exit  # noqa: E402

KOKORO_FILES = {
    "kokoro-v1.0.onnx": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx",
    "voices-v1.0.bin": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin",
}
# Kokoro's language codes and a voice for each, by the blog's language.
KOKORO_LANGUAGES = {
    "en": ("en-us", "am_michael"),
    "it": ("it", "im_nicola"),
    "fr": ("fr-fr", "ff_siwis"),
    "es": ("es", "em_alex"),
    "pt": ("pt-br", "pm_alex"),
    "ja": ("ja", "jm_kumo"),
    "zh": ("cmn", "zm_yunxi"),
    "hi": ("hi", "hm_omega"),
}
KOKORO_SAMPLES = {"en": ["am_michael", "am_fenrir", "am_puck", "bm_george"], "it": ["im_nicola", "if_sara"]}
POLLY_SAMPLES = {"en": ["Matthew", "Stephen", "Brian"]}
POLLY_PRICE = 30.0  # dollars a million characters, the generative engine's list price


class VoiceError(Exception):
    """A voice cannot be made: no model, no credentials, an unknown voice."""


@dataclass
class Settings:
    engine: str
    voice: str
    language: str  # the script's language, two letters
    speed: float = 1.0
    region: str = "eu-west-2"

    @property
    def key(self) -> str:
        return f"{self.engine}|{self.voice}|{self.speed}|{self.language}"


def settings(profile: Profile, script: storyboard.Script, engine: str = "", voice: str = "", speed=None) -> Settings:
    engine = (engine or str(profile.get("video.voice.engine") or "kokoro")).lower()
    if engine not in ("kokoro", "polly"):
        raise VoiceError(f"unknown voice engine '{engine}': kokoro or polly")
    language = script.language.split("-")[0].lower()
    if not voice:
        voice = str(profile.get(f"video.voice.{engine}") or "")
    if not voice:
        if engine == "kokoro":
            voice = KOKORO_LANGUAGES.get(language, KOKORO_LANGUAGES["en"])[1]
        else:
            voice = "Matthew" if language == "en" else ""
    if not voice:
        raise VoiceError(f"no Polly voice for '{language}': set video.voice.polly (AWS lists the generative voices)")
    return Settings(
        engine=engine,
        voice=voice,
        language=language,
        speed=float(speed if speed is not None else profile.get("video.voice.speed") or 1.0),
        region=str(profile.get("video.voice.polly_region") or "eu-west-2"),
    )


# ------------------------------------------------------------------------------------------ engines


def kokoro_dir() -> Path:
    return Path(os.environ.get("MONTAIGNE_KOKORO_DIR") or Path.home() / ".cache" / "montaigne" / "kokoro")


def kokoro_ready() -> bool:
    return all((kokoro_dir() / name).is_file() for name in KOKORO_FILES)


def download_kokoro(log=print) -> Path:
    folder = kokoro_dir()
    folder.mkdir(parents=True, exist_ok=True)
    for name, url in KOKORO_FILES.items():
        target = folder / name
        if target.is_file():
            continue
        log(f"Downloading {name} (once) into {folder}…")
        partial = target.with_suffix(".part")
        with urllib.request.urlopen(url, timeout=60) as response, open(partial, "wb") as out:
            while chunk := response.read(1 << 20):
                out.write(chunk)
        partial.replace(target)
    return folder


class Kokoro:
    extension = "wav"

    def __init__(self, s: Settings):
        if not kokoro_ready():
            download_kokoro()
        from kokoro_onnx import Kokoro as Model

        folder = kokoro_dir()
        self.model = Model(str(folder / "kokoro-v1.0.onnx"), str(folder / "voices-v1.0.bin"))
        if s.voice not in self.model.get_voices():
            raise VoiceError(f"Kokoro has no voice '{s.voice}': {', '.join(sorted(self.model.get_voices()))}")
        self.s = s
        self.lang = KOKORO_LANGUAGES.get(s.language, KOKORO_LANGUAGES["en"])[0]

    def speak(self, text: str, target: Path) -> None:
        import numpy as np

        samples, rate = self.model.create(text, voice=self.s.voice, speed=self.s.speed, lang=self.lang)
        pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()
        write_wav(target, pcm, rate)


class Polly:
    extension = "mp3"

    def __init__(self, s: Settings, client=None):
        if client is None:
            import boto3

            client = boto3.client("polly", region_name=s.region)
        self.client = client
        self.s = s

    def speak(self, text: str, target: Path) -> None:
        try:
            response = self.client.synthesize_speech(
                Engine="generative", VoiceId=self.s.voice, OutputFormat="mp3", Text=text
            )
        except Exception as e:  # botocore's errors: no credentials, an unknown voice, a region without it
            raise VoiceError(f"Amazon Polly refused the line: {e}") from e
        partial = target.with_suffix(".part")
        partial.write_bytes(response["AudioStream"].read())
        partial.replace(target)


def engine_for(s: Settings):
    return Kokoro(s) if s.engine == "kokoro" else Polly(s)


# ------------------------------------------------------------------------------------------- audio


def write_wav(target: Path, pcm: bytes, rate: int) -> None:
    partial = target.with_suffix(".part")
    with wave.open(str(partial), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(pcm)
    partial.replace(target)


def seconds_of(path: Path) -> float:
    """An audio file's length: from the header for WAV, with ffprobe for the rest."""
    if path.suffix == ".wav":
        with wave.open(str(path), "rb") as audio:
            return audio.getnframes() / audio.getframerate()
    done = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True,
        text=True,
    )
    if done.returncode != 0 or not done.stdout.strip():
        raise VoiceError(f"cannot read the length of {path.name}: is ffmpeg installed? {done.stderr.strip()}")
    return float(done.stdout.strip())


def clip_name(s: Settings, spoken: str, extension: str) -> str:
    digest = hashlib.sha256(f"{s.key}|{spoken}".encode()).hexdigest()[:12]
    return f"{s.engine}-{digest}.{extension}"


def audio_dir(profile: Profile, video: str) -> Path:
    return storyboard.video_dir(profile, video) / "audio"


def make_version(engine, s: Settings, script: storyboard.Script, version: storyboard.Version, folder: Path, log=print):
    """Every line of a version as a clip; the manifest of their lengths."""
    folder.mkdir(parents=True, exist_ok=True)
    cues, made = [], 0
    for scene in version.scenes:
        for index, line in enumerate(scene.lines):
            spoken = script.spoken(line)
            path = folder / clip_name(s, spoken, engine.extension)
            if not path.is_file():
                engine.speak(spoken, path)
                made += 1
            cues.append(
                {
                    "scene": scene.number,
                    "line": index,
                    "text": line,
                    "spoken": spoken,
                    "file": path.name,
                    "seconds": round(seconds_of(path), 3),
                }
            )
    manifest = {
        "video": script.video,
        "version": version.name,
        "engine": s.engine,
        "voice": s.voice,
        "speed": s.speed,
        "language": s.language,
        "cues": cues,
    }
    (folder / f"manifest-{version.name}.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False), "utf-8")
    total = sum(c["seconds"] for c in cues)
    minutes, seconds = divmod(round(total), 60)
    log(f"{version.name}: {len(cues)} lines, {made} new, {minutes}:{seconds:02d} of voice")
    return manifest


def prune(folder: Path) -> int:
    used = set()
    for manifest in folder.glob("manifest-*.json"):
        used |= {c["file"] for c in json.loads(manifest.read_text(encoding="utf-8"))["cues"]}
    removed = 0
    for clip in list(folder.glob("kokoro-*.wav")) + list(folder.glob("polly-*.mp3")):
        if clip.name not in used:
            clip.unlink()
            removed += 1
    return removed


def characters(script: storyboard.Script, versions: list[storyboard.Version]) -> int:
    return sum(len(script.spoken(line)) for v in versions for scene in v.scenes for line in scene.lines)


def _option(args: list[str], name: str, default: str = "") -> str:
    return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else default


def main() -> None:
    args = sys.argv[1:]
    if not args or args[0].startswith("--"):
        print(__doc__.split("Usage:")[1].rstrip(), file=sys.stderr)
        sys.exit(2)
    profile = load_profile_or_exit()
    try:
        script = storyboard.load(profile, args[0])
        speed = _option(args, "--speed")
        s = settings(
            profile, script, _option(args, "--engine"), _option(args, "--voice"), float(speed) if speed else None
        )
        wanted = _option(args, "--version")
        if wanted and wanted not in script.versions:
            raise VoiceError(f"no version '{wanted}' in the script: {', '.join(script.versions)}")
        versions = [script.versions[wanted]] if wanted else list(script.versions.values())
        folder = audio_dir(profile, script.video)
        chars = characters(script, versions)
        print(f"{s.engine} voice {s.voice} ({s.language}), {chars} characters", file=sys.stderr)
        if s.engine == "polly":
            print(
                f"Amazon Polly's list price: about ${chars * POLLY_PRICE / 1e6:.2f} (lines kept are free)",
                file=sys.stderr,
            )
        if "--dry-run" in args:
            for v in versions:
                print(f"{v.name}: {sum(len(sc.lines) for sc in v.scenes)} lines, ~{v.estimate / 60:.1f} minutes")
            return
        if "--samples" in args:
            first = versions[0].scenes[0]
            text = " ".join(script.spoken(line) for line in first.lines)
            names = (KOKORO_SAMPLES if s.engine == "kokoro" else POLLY_SAMPLES).get(s.language, [s.voice])
            (folder / "samples").mkdir(parents=True, exist_ok=True)
            for name in names:
                each = Settings(s.engine, name, s.language, s.speed, s.region)
                engine = engine_for(each)
                path = folder / "samples" / f"{name}.{engine.extension}"
                engine.speak(text, path)
                print(path)
            return
        if not script.approved and "--draft" not in args:
            raise VoiceError("the script is not approved yet (status: approved in its front matter), or pass --draft")
        engine = engine_for(s)
        for v in versions:
            make_version(engine, s, script, v, folder, log=lambda line: print(line, file=sys.stderr))
        if "--prune" in args:
            print(f"Removed {prune(folder)} clips no line uses.", file=sys.stderr)
    except (storyboard.ScriptError, VoiceError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
