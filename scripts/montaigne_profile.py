"""
montaigne_profile.py — read a blog's Montaigne profile.

Every blog that uses Montaigne has a profile at .montaigne/profile.yml in its
repository, written by the onboarding skill. The scripts of the plugin import
this module to find it and read their settings from it, instead of carrying
values for one particular blog.

The profile is looked up from the current directory upwards, so the scripts
work from anywhere inside the blog's repository.

  import sys
  from pathlib import Path
  sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
  from montaigne_profile import load_profile

  profile = load_profile()
  profile.roadmap_path        # absolute Path of the roadmap file
  profile.active_channels     # channels with enabled: true
  profile.get("blog.url")     # any value by dotted path
"""

import sys
from pathlib import Path

import yaml

PROFILE_DIR = ".montaigne"
PROFILE_FILE = "profile.yml"
# Channels Montaigne knows, in the order they are shown.
KNOWN_CHANNELS = ["medium", "substack", "twitter", "linkedin", "instagram", "facebook"]


class ProfileError(Exception):
    """The profile is missing or cannot be read."""


class Profile:
    def __init__(self, path: Path, data: dict):
        self.path = path
        self.root = path.parent.parent  # the blog's repository
        self.data = data

    def get(self, dotted: str, default=None):
        """Return the value at a dotted path such as "blog.url", or default."""
        node = self.data
        for key in dotted.split("."):
            if not isinstance(node, dict) or key not in node:
                return default
            node = node[key]
        return node

    def path_of(self, dotted: str, default: str) -> Path:
        """Return a path setting resolved against the blog's root."""
        return self.root / str(self.get(dotted, default))

    @property
    def roadmap_path(self) -> Path:
        return self.path_of("platform.roadmap", "_data/roadmap.yml")

    @property
    def channels(self) -> list[str]:
        """Every channel the profile lists, known ones first."""
        listed = list((self.get("channels") or {}).keys())
        return [c for c in KNOWN_CHANNELS if c in listed] + [
            c for c in listed if c not in KNOWN_CHANNELS
        ]

    @property
    def active_channels(self) -> list[str]:
        """Channels with enabled: true."""
        return [c for c in self.channels if self.get(f"channels.{c}.enabled", False)]

    @property
    def categories(self) -> list[str]:
        return list(self.get("categories") or [])


def find_profile(start: Path | None = None) -> Path:
    """Return the profile file above start (default: the current directory)."""
    here = (start or Path.cwd()).resolve()
    for folder in [here, *here.parents]:
        candidate = folder / PROFILE_DIR / PROFILE_FILE
        if candidate.is_file():
            return candidate
    raise ProfileError(
        f"No {PROFILE_DIR}/{PROFILE_FILE} found from {here} upwards. "
        "Run the Montaigne onboarding skill (/montaigne:onboarding) in the blog's repository first."
    )


def load_profile(start: Path | None = None) -> Profile:
    path = find_profile(start)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        raise ProfileError(f"{path} is not valid YAML: {e}") from e
    if not isinstance(data, dict):
        raise ProfileError(f"{path} must contain a YAML mapping.")
    return Profile(path, data)


def load_profile_or_exit(start: Path | None = None) -> Profile:
    """load_profile for command-line scripts: print the error and exit 1."""
    try:
        return load_profile(start)
    except ProfileError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
