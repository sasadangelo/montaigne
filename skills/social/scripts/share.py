#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# ///
"""
share.py — prepare a LinkedIn, Facebook or Instagram post for a click.

None of these platforms lets a free tool publish for the user, so the post's
text is copied to the clipboard and the platform's own share page is opened:
the user pastes, reviews and publishes.

  uv run share.py linkedin --open <<'EOF'
  Post text
  EOF

  uv run share.py facebook --url https://example.com/slug/ --open <<'EOF'
  Post text
  EOF

Channels:
  linkedin    opens the LinkedIn post composer
  facebook    opens Facebook's share dialog for --url (the post's URL), which
              shows the link preview; the text goes in the dialog by paste
  instagram   copies the caption only: Instagram posts are made in its app

Options:
  --open      open the share page (otherwise only copy and print what to do)
  --url URL   the blog post's URL (required for facebook)

The clipboard copy uses pbcopy (macOS), wl-copy or xclip (Linux), or clip
(Windows). Without one, the text is printed to paste by hand.
"""

import shutil
import subprocess
import sys
import webbrowser
from urllib.parse import quote

PAGES = {
    "linkedin": lambda url: "https://www.linkedin.com/feed/?shareActive=true",
    "facebook": lambda url: "https://www.facebook.com/sharer/sharer.php?u=" + quote(url, safe=""),
    "instagram": None,
}
CLIPBOARD_TOOLS = [["pbcopy"], ["wl-copy"], ["xclip", "-selection", "clipboard"], ["clip"]]


def copy(text):
    """Copy text to the clipboard; return False when no tool is available."""
    for cmd in CLIPBOARD_TOOLS:
        if shutil.which(cmd[0]):
            subprocess.run(cmd, input=text.encode("utf-8"), check=True)
            return True
    return False


def main():
    argv = sys.argv[1:]
    if not argv or argv[0] not in PAGES:
        print(f"Usage: share.py {{{'|'.join(PAGES)}}} [--url URL] [--open] < text", file=sys.stderr)
        sys.exit(2)
    channel, rest = argv[0], argv[1:]
    url, do_open = "", False
    while rest:
        arg = rest.pop(0)
        if arg == "--open":
            do_open = True
        elif arg == "--url" and rest:
            url = rest.pop(0)
        else:
            print(f"Unknown option: {arg}", file=sys.stderr)
            sys.exit(2)
    if channel == "facebook" and not url:
        print("ERROR: facebook needs --url, the blog post's URL.", file=sys.stderr)
        sys.exit(2)

    text = sys.stdin.read().strip()
    if not text:
        print("ERROR: empty post (pass the text on stdin).", file=sys.stderr)
        sys.exit(1)

    if copy(text):
        print(f"{channel.capitalize()} text copied to the clipboard.")
    else:
        print("No clipboard tool found: copy this text by hand.\n")
        print(text)

    page = PAGES[channel]
    if page is None:
        print("Instagram has no web composer: paste the caption in the Instagram app.")
        return
    target = page(url)
    print(f"Share page: {target}")
    if do_open:
        webbrowser.open(target)
        print("Opened it in the browser: paste the text (Cmd+V / Ctrl+V), review, and publish.")


if __name__ == "__main__":
    main()
