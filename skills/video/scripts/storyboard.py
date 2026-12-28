#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""
storyboard.py — read a video's script: its versions, scenes, spoken lines and pronunciations.

The script is <video.dir>/<video>/script.md, written by the video skill and reviewed by the author:

  ---
  video: what-ai-really-is
  posts: [what-ai-really-is]
  language: en
  status: draft                 # the author sets approved: voice.py and render.py want it
  ---

  # What AI Really Is

  ## Long                       # a version: long (YouTube, 16:9), short (vertical), or another name
  ### 1. When was AI born?      # a scene, numbered; its title is a YouTube chapter in the long version
  > A counter hesitates between 2010 and 2022, then rolls back to 1950.   # what the scene shows
  When was AI born?             # one spoken line per line: it is one caption and one audio clip
  Most people say after 2010.

  ## Short
  ### 1. ...

  ## Pronunciation              # how the voice says a word; the captions keep the written form
  - Kasparov: Kasparoff
  - GPT-2: G P T two

  ## Notes                      # anything else: decisions, what differs from the post (not spoken)

Usage:
  uv run storyboard.py <video>          # the versions, scenes and estimated lengths, to review the script
  uv run storyboard.py <video> --json
"""

import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from montaigne_posts import split_front_matter  # noqa: E402
from montaigne_profile import Profile, load_profile_or_exit  # noqa: E402

WORDS_PER_MINUTE = 150  # a calm explainer voice: the estimate before the audio exists
VERSION_HEADING = re.compile(r"^##\s+(.+?)\s*$")
SCENE_HEADING = re.compile(r"^###\s+(\d+)[.)]?\s+(.+?)\s*$")
NOT_VERSIONS = {"pronunciation", "notes", "to check", "decisions", "sources"}
# The formats of the usual versions; another version is 16:9 with captions burned in (a clip for X or LinkedIn).
FORMATS = {
    "long": {"size": (1920, 1080), "captions": False},
    "short": {"size": (1080, 1920), "captions": True},
}
DEFAULT_FORMAT = {"size": (1920, 1080), "captions": True}


class ScriptError(Exception):
    """The script is missing or does not follow the format."""


@dataclass
class Scene:
    number: int
    title: str
    visual: list[str] = field(default_factory=list)  # the > lines: what the scene shows
    lines: list[str] = field(default_factory=list)  # the spoken lines, as written (the captions)

    @property
    def id(self) -> str:
        return f"{self.number:02d}"


@dataclass
class Version:
    name: str  # lowercase: long, short, x…
    scenes: list[Scene] = field(default_factory=list)

    @property
    def format(self) -> dict:
        return FORMATS.get(self.name, DEFAULT_FORMAT)

    @property
    def words(self) -> int:
        return sum(len(line.split()) for scene in self.scenes for line in scene.lines)

    @property
    def estimate(self) -> float:
        """Seconds at WORDS_PER_MINUTE, before the audio exists."""
        return self.words / WORDS_PER_MINUTE * 60


@dataclass
class Script:
    path: Path
    video: str
    title: str
    posts: list[str]
    language: str
    status: str
    versions: dict[str, Version]
    pronunciation: dict[str, str]

    @property
    def approved(self) -> bool:
        return self.status.lower() == "approved"

    def spoken(self, line: str) -> str:
        """A line as the voice says it: the pronunciations applied, whole words only."""
        return speakable(line, self.pronunciation)


def speakable(line: str, pronunciation: dict[str, str]) -> str:
    text = line
    for written in sorted(pronunciation, key=len, reverse=True):  # GPT-2 before GPT
        pattern = r"(?<![\w-])" + re.escape(written) + r"(?![\w-])"
        text = re.sub(pattern, lambda _m, said=pronunciation[written]: said, text)
    return text


def parse(text: str, path: Path, profile_language: str = "en") -> Script:
    """Read a script's text: its front matter, versions, scenes, lines and pronunciations."""
    meta, body, _ = split_front_matter(text)
    versions: dict[str, Version] = {}
    pronunciation: dict[str, str] = {}
    title = ""
    section = ""  # the ## section: a version, the pronunciation, or one not read
    scene: Scene | None = None
    for number, raw in enumerate(body.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("# ") and not title:
            title = line[2:].strip()
            continue
        heading = VERSION_HEADING.match(line)
        if heading and not line.startswith("###"):
            name = heading.group(1).strip().lower()
            section = name
            scene = None
            if name not in NOT_VERSIONS:
                if name in versions:
                    raise ScriptError(f"{path.name} line {number}: the version '{name}' appears twice")
                versions[name] = Version(name)
            continue
        if section == "pronunciation":
            item = re.match(r"^[-*]\s*(.+?)\s*:\s*(.+)$", line)
            if item:
                pronunciation[item.group(1).strip()] = item.group(2).strip()
            continue
        if section not in versions:
            continue  # notes, decisions, sources: for the author, not spoken
        found = SCENE_HEADING.match(line)
        if found:
            scene = Scene(int(found.group(1)), found.group(2).strip())
            versions[section].scenes.append(scene)
            continue
        if line.startswith("<!--"):
            continue
        if scene is None:
            raise ScriptError(
                f"{path.name} line {number}: a spoken line before the first scene of '{section}' "
                "(start a scene with ### 1. Title)"
            )
        if line.startswith(">"):
            scene.visual.append(line.lstrip("> ").strip())
        else:
            scene.lines.append(re.sub(r"^[-*]\s+", "", line))
    for version in versions.values():
        numbers = [s.number for s in version.scenes]
        if len(set(numbers)) != len(numbers):
            raise ScriptError(f"{path.name}: two scenes of '{version.name}' have the same number")
        empty = [s.title for s in version.scenes if not s.lines]
        if empty:
            raise ScriptError(f"{path.name}: scenes of '{version.name}' with nothing spoken: {', '.join(empty)}")
    if not versions:
        raise ScriptError(f"{path.name}: no version (## Long, ## Short…) with scenes")
    posts = meta.get("posts") or []
    return Script(
        path=path,
        video=str(meta.get("video") or path.parent.name),
        title=title or str(meta.get("title") or path.parent.name),
        posts=[str(p) for p in (posts if isinstance(posts, list) else [posts])],
        language=str(meta.get("language") or profile_language),
        status=str(meta.get("status") or "draft"),
        versions=versions,
        pronunciation=pronunciation,
    )


def video_dir(profile: Profile, video: str) -> Path:
    """The video's sources and working files: script.md, scenes.py, publish.md, the chapters, audio/, cache/."""
    return profile.path_of("video.dir", ".montaigne/video") / video


def out_dir(profile: Profile, video: str) -> Path:
    """What is uploaded, in a folder the author sees in Finder: the MP4s, the long video's .srt, the thumbnails."""
    return profile.path_of("video.out", "videos") / video


def load(profile: Profile, video: str) -> Script:
    path = video_dir(profile, video) / "script.md"
    if not path.is_file():
        raise ScriptError(f"no script at {path}: the video skill writes it first")
    return parse(path.read_text(encoding="utf-8"), path, str(profile.get("blog.language") or "en"))


def _clock(seconds: float) -> str:
    seconds = round(seconds)
    return f"{seconds // 60}:{seconds % 60:02d}"


def summary(script: Script) -> str:
    out = [f"# {script.title} ({script.video}) — {script.status}", ""]
    for version in script.versions.values():
        w, h = version.format["size"]
        out.append(
            f"## {version.name}: {len(version.scenes)} scenes, {version.words} words, about "
            f"{_clock(version.estimate)} at {WORDS_PER_MINUTE} words a minute ({w}×{h}"
            + (", captions burned in" if version.format["captions"] else ", captions in an .srt file")
            + ")"
        )
        for scene in version.scenes:
            words = sum(len(line.split()) for line in scene.lines)
            out.append(f"- {scene.number}. {scene.title} — {len(scene.lines)} lines, ~{_clock(words / 2.5)}")
        out.append("")
    if script.pronunciation:
        out.append("Pronunciation: " + "; ".join(f"{k} → {v}" for k, v in script.pronunciation.items()))
    if not script.approved:
        out.append("Not approved yet: set status: approved in the front matter when the author agrees.")
    return "\n".join(out).rstrip() + "\n"


def main() -> None:
    args = sys.argv[1:]
    if not args or args[0].startswith("--"):
        print("Usage: storyboard.py <video> [--json]", file=sys.stderr)
        sys.exit(2)
    profile = load_profile_or_exit()
    try:
        script = load(profile, args[0])
    except ScriptError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    if "--json" in args:
        data = asdict(script)
        data["path"] = str(script.path)
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        print(summary(script), end="")


if __name__ == "__main__":
    main()
