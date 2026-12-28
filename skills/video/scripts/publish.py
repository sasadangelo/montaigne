#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# ///
"""
publish.py — prepare a video's upload on a platform for a click: the text on the clipboard, the file at hand.

No platform lets a free tool publish a video for the user (YouTube keeps the videos of an unaudited app private,
X charges for its API, Instagram, Facebook, LinkedIn and TikTok want an approved app), so the text (YouTube's
title and description, a post's caption) is copied to the clipboard, the video file is shown in the file
manager to drag in, and the platform's upload page is opened: the user drops the file, pastes and publishes.

  uv run publish.py youtube --file videos/what-ai-really-is/what-ai-really-is-long.mp4 --open <<'EOF'
  Title and description
  EOF

Platforms: youtube, shorts (YouTube Shorts), x, linkedin, facebook, instagram, tiktok
Options:
  --file PATH   the video to upload: shown in the file manager
  --open        open the upload page (otherwise only copy and print what to do)

shorts needs the long video's YouTube address in the text: every Short sends to its long video.
"""

import re
import subprocess
import sys
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "social" / "scripts"))
from share import copy  # noqa: E402

PAGES = {
    "youtube": ("https://www.youtube.com/upload", "drop the long video, paste the title and the description"),
    "shorts": ("https://www.youtube.com/upload", "drop the vertical short (YouTube makes it a Short), paste the text"),
    "x": ("https://x.com/compose/post", "attach the video, paste the post; the link goes in the first reply"),
    "linkedin": ("https://www.linkedin.com/feed/?shareActive=true", "add the video, paste the post"),
    "facebook": ("https://www.facebook.com/reels/create", "upload the short as a reel, paste the text"),
    "instagram": ("https://www.instagram.com/", "Create → Post, choose the short (a reel), paste the caption"),
    "tiktok": ("https://www.tiktok.com/tiktokstudio/upload", "drop the short, paste the caption"),
}


def reveal(path: Path) -> bool:
    """Show the file in the file manager: Finder on macOS, the folder elsewhere."""
    try:
        if sys.platform == "darwin":
            subprocess.run(["open", "-R", str(path)], check=True)
        elif sys.platform.startswith("win"):
            subprocess.run(["explorer", f"/select,{path}"], check=False)
        else:
            subprocess.run(["xdg-open", str(path.parent)], check=True)
        return True
    except (OSError, subprocess.CalledProcessError):
        return False


def links_long_video(text: str) -> bool:
    """True when the text links to a YouTube video and has no [link …] placeholder left."""
    return bool(re.search(r"(youtube\.com/watch\?v=|youtu\.be/)[\w-]{6,}", text)) and not re.search(r"\[link\b", text)


def main() -> None:
    argv = sys.argv[1:]
    if not argv or argv[0] not in PAGES:
        print(f"Usage: publish.py {{{'|'.join(PAGES)}}} [--file PATH] [--open] < text", file=sys.stderr)
        sys.exit(2)
    platform = argv[0]
    page, todo = PAGES[platform]
    file = Path(argv[argv.index("--file") + 1]).expanduser() if "--file" in argv else None
    if file is not None and not file.is_file():
        print(f"ERROR: no video at {file}: render it first (render.py)", file=sys.stderr)
        sys.exit(1)
    text = sys.stdin.read().strip() if not sys.stdin.isatty() else ""
    if platform == "shorts" and not links_long_video(text):
        print("ERROR: the Short's description must link to the long video: upload the long video first and put its "
              "YouTube address (youtube.com/watch?v=… or youtu.be/…) in the text, not a [link …] placeholder",
              file=sys.stderr)  # fmt: skip
        sys.exit(1)
    copied = bool(text) and copy(text)
    if "--open" in argv:
        if file is not None:
            reveal(file)
        webbrowser.open(page)
    print(f"{platform}: {todo}.")
    if text and not copied:
        print("No clipboard tool: paste this text by hand.\n\n" + text)
    elif copied:
        print("The text is on the clipboard.")
    if file is not None:
        print(f"File: {file}")
    if "--open" not in argv:
        print(f"Upload page: {page}")


if __name__ == "__main__":
    main()
