#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""
utm.py — the post's link for each channel, tagged so the readers it brings are counted on that channel.

Without tags, a click from an app (X, LinkedIn, a mail client) often arrives without a referrer and GA4 counts it
as direct traffic. Each link carries utm_source (the channel), utm_medium (social, email for the newsletter,
referral for Medium) and utm_campaign (the post's slug): the kpi skill reports the readers of each post by channel.

Usage:
  uv run utm.py <slug>                    # one link per channel enabled in the profile
  uv run utm.py <slug> --channel twitter  # one link only
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from montaigne_posts import find_post, post_url, tagged_url  # noqa: E402
from montaigne_profile import load_profile_or_exit  # noqa: E402


def main() -> None:
    args = sys.argv[1:]
    if not args or args[0].startswith("--"):
        print("Usage: utm.py <slug> [--channel <channel>]", file=sys.stderr)
        sys.exit(2)
    profile = load_profile_or_exit()
    try:
        post = find_post(profile, args[0])
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    channels = [args[args.index("--channel") + 1]] if "--channel" in args else profile.active_channels
    url = post_url(profile, post)
    for channel in channels:
        print(f"{channel}: {tagged_url(url, channel, post.slug)}")


if __name__ == "__main__":
    main()
