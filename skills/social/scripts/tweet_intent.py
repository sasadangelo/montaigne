#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# ///
"""
tweet_intent.py — check a tweet's length and open the X composer pre-filled.

Posting through the X API costs money, so this script uses X's free "Web
Intent" instead: a link that opens the composer with the text already in it.
The user reviews it and clicks Post.

The tweet text is read from stdin, so pass it with a quoted heredoc:

  uv run tweet_intent.py --open <<'EOF'
  Tweet text here
  https://example.com/slug/
  EOF

Options:
  (none)   print the weighted length and the intent URL
  --open   also open the URL in the default browser
  --check  print the weighted length only

Exit status is 1 when the tweet is empty or over 280, so nothing is opened.

Length is counted the way X counts it (twitter-text v3): every URL counts as
23, characters in the Latin and general-punctuation ranges count as 1, and
all other characters count as 2 (CJK, emoji, and symbols such as the arrow →).
Emoji built from several code points may be overcounted, which errs on the
safe side.
"""

import re
import sys
import unicodedata
import webbrowser
from urllib.parse import quote

MAX_WEIGHT = 280
URL_WEIGHT = 23
INTENT_BASE = "https://x.com/intent/post?text="
URL_RE = re.compile(r"https?://\S+")
# Code point ranges that weigh 1; everything else weighs 2.
LIGHT_RANGES = [(0, 4351), (8192, 8205), (8208, 8223), (8242, 8247)]
# Emoji modifiers that X does not count on their own.
ZERO_WEIGHT = {0xFE0E, 0xFE0F} | set(range(0x1F3FB, 0x1F400))


def char_weight(ch):
    cp = ord(ch)
    if cp in ZERO_WEIGHT:
        return 0
    for low, high in LIGHT_RANGES:
        if low <= cp <= high:
            return 1
    return 2


def weighted_length(text):
    text = unicodedata.normalize("NFC", text)
    urls = URL_RE.findall(text)
    rest = URL_RE.sub("", text)
    return len(urls) * URL_WEIGHT + sum(char_weight(ch) for ch in rest)


def main():
    args = set(sys.argv[1:])
    unknown = args - {"--open", "--check"}
    if unknown:
        print(f"Unknown option: {' '.join(sorted(unknown))}", file=sys.stderr)
        sys.exit(2)

    text = sys.stdin.read().strip()
    if not text:
        print("ERROR: empty tweet (pass the text on stdin).", file=sys.stderr)
        sys.exit(1)

    length = weighted_length(text)
    status = "OK" if length <= MAX_WEIGHT else "TOO LONG"
    print(f"Length: {length}/{MAX_WEIGHT} ({status})")
    if length > MAX_WEIGHT:
        print(f"Cut at least {length - MAX_WEIGHT} characters.", file=sys.stderr)
        sys.exit(1)
    if "--check" in args:
        return

    url = INTENT_BASE + quote(text, safe="")
    print(f"Intent URL: {url}")
    if "--open" in args:
        webbrowser.open(url)
        print("Opened the X composer in the browser: review the text and click Post.")


if __name__ == "__main__":
    main()
