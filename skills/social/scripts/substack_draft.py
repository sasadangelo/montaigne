#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""
substack_draft.py — copy a Substack newsletter intro to the clipboard as
formatted text and open the Substack editor (macOS).

Substack has no public API for publishing posts, so the intro goes into a new
post by paste: the body is copied as rich text (paragraphs, bullet lists,
bold, links survive), the title and subtitle are printed to type or paste
into their own fields, and the user clicks Publish.

The intro is read from stdin in the format blog-social produces:

  uv run substack_draft.py --open <<'EOF'
  **Title:** Short punchy title
  **Subtitle:** One sentence that adds context.

  Body paragraph with a [link](https://example.com/slug/).

  → First takeaway
  → Second takeaway

  Read the full article here: [Title](https://example.com/slug/)
  EOF

Options:
  (none)                copy the body to the clipboard and print title and subtitle
  --open                also open the editor of a new post on the blog's Substack
                        (channels.substack.url in .montaigne/profile.yml)
  --publication=URL     the Substack to open instead of the profile's
  --html                print the body HTML only (no clipboard, no browser)

Body markup understood: blank lines between paragraphs; lines starting with
"→ ", "- " or "* " are bullets; **bold**, *italic*, [text](url).
"""

import html
import re
import subprocess
import sys
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from montaigne_profile import load_profile_or_exit  # noqa: E402

EDITOR_PATH = "/publish/post?type=newsletter"
TITLE_RE = re.compile(r"^\*\*Title:\*\*\s*(.+)$")
SUBTITLE_RE = re.compile(r"^\*\*Subtitle:\*\*\s*(.+)$")
BULLET_RE = re.compile(r"^(?:→|-|\*)\s+(.*)$")
LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
ITALIC_RE = re.compile(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])")

# Writes HTML and plain text to the general pasteboard, so editors that read
# text/html get the formatting and the rest get plain text.
CLIPBOARD_JXA = """
ObjC.import('AppKit');
function run(argv) {
  var pb = $.NSPasteboard.generalPasteboard;
  pb.clearContents;
  pb.setStringForType($(argv[0]), $.NSPasteboardTypeHTML);
  pb.setStringForType($(argv[1]), $.NSPasteboardTypeString);
}
"""


def inline(text):
    """Escape text and turn Markdown links, bold and italic into HTML."""
    links = []

    def keep_link(m):
        links.append((m.group(1), m.group(2)))
        return f"\x00{len(links) - 1}\x00"

    text = LINK_RE.sub(keep_link, text)
    text = html.escape(text, quote=False)
    text = BOLD_RE.sub(r"<strong>\1</strong>", text)
    text = ITALIC_RE.sub(r"<em>\1</em>", text)

    def put_link(m):
        label, url = links[int(m.group(1))]
        return f'<a href="{html.escape(url)}">{html.escape(label, quote=False)}</a>'

    return re.sub(r"\x00(\d+)\x00", put_link, text)


def parse(source):
    """Split the intro into title, subtitle and body lines."""
    title = subtitle = ""
    body = []
    for line in source.splitlines():
        stripped = line.strip()
        if not title and (m := TITLE_RE.match(stripped)):
            title = m.group(1).strip()
        elif not subtitle and (m := SUBTITLE_RE.match(stripped)):
            subtitle = m.group(1).strip()
        else:
            body.append(stripped)
    return title, subtitle, body


def body_html(lines):
    """Render body lines as paragraphs and bullet lists."""
    blocks, paragraph, bullets = [], [], []

    def flush():
        if paragraph:
            blocks.append(f"<p>{inline(' '.join(paragraph))}</p>")
            paragraph.clear()
        if bullets:
            items = "".join(f"<li><p>{inline(b)}</p></li>" for b in bullets)
            blocks.append(f"<ul>{items}</ul>")
            bullets.clear()

    for line in lines:
        if not line:
            flush()
        elif m := BULLET_RE.match(line):
            if paragraph:
                flush()
            bullets.append(m.group(1))
        else:
            if bullets:
                flush()
            paragraph.append(line)
    flush()
    return "\n".join(blocks)


def plain_text(html_text):
    """Plain-text fallback: drop tags, keep link URLs, one block per line."""
    text = re.sub(r'<a href="([^"]+)">([^<]+)</a>', r"\2 (\1)", html_text)
    text = text.replace("<li><p>", "• ").replace("</p></li>", "\n")
    text = text.replace("</ul>", "\n").replace("</p>", "\n\n")
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(re.sub(r"\n{3,}", "\n\n", text)).strip()


def copy_to_clipboard(html_text):
    subprocess.run(
        ["osascript", "-l", "JavaScript", "-e", CLIPBOARD_JXA, html_text, plain_text(html_text)],
        check=True,
        capture_output=True,
    )


def editor_url(publication):
    """URL of a new post's editor, from --publication or the profile."""
    if not publication:
        publication = load_profile_or_exit().get("channels.substack.url", "")
    if not publication:
        print("ERROR: no Substack URL: set channels.substack.url in the profile.", file=sys.stderr)
        sys.exit(1)
    return publication.rstrip("/") + EDITOR_PATH


def main():
    publication = ""
    args = set()
    for arg in sys.argv[1:]:
        if arg.startswith("--publication="):
            publication = arg.split("=", 1)[1]
        else:
            args.add(arg)
    unknown = args - {"--open", "--html"}
    if unknown:
        print(f"Unknown option: {' '.join(sorted(unknown))}", file=sys.stderr)
        sys.exit(2)

    title, subtitle, lines = parse(sys.stdin.read())
    body = body_html(lines)
    if not body:
        print("ERROR: empty body (pass the intro on stdin).", file=sys.stderr)
        sys.exit(1)
    if "--html" in args:
        print(body)
        return
    if not title or not subtitle:
        print("ERROR: missing **Title:** or **Subtitle:** line.", file=sys.stderr)
        sys.exit(1)
    if sys.platform != "darwin":
        print("ERROR: the clipboard copy needs macOS (osascript).", file=sys.stderr)
        sys.exit(1)

    copy_to_clipboard(body)
    print(f"Title:    {title}")
    print(f"Subtitle: {subtitle}")
    print("Body copied to the clipboard as formatted text.")
    if "--open" in args:
        url = editor_url(publication)
        webbrowser.open(url)
        print(f"Opened the Substack editor: {url}")
        print("Type the title and subtitle, paste the body (Cmd+V) into the body, then Publish.")


if __name__ == "__main__":
    main()
