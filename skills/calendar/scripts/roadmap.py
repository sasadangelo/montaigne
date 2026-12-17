#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""
roadmap.py — read the blog's editorial calendar (the roadmap).

The roadmap's path and the distribution channels come from the blog's profile
(.montaigne/profile.yml): run it from anywhere inside the blog's repository.

Usage:
  uv run roadmap.py show       # entries grouped by status
  uv run roadmap.py calendar   # upcoming posts sorted by scheduled date
  uv run roadmap.py gaps       # published posts not yet on every enabled channel
"""

import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from montaigne_profile import load_profile_or_exit  # noqa: E402

STATUS_ORDER = ["idea", "planned", "draft", "published"]
STATUS_EMOJI = {"idea": "💡", "planned": "📅", "draft": "✏️ ", "published": "✅"}


def load(path: Path) -> list[dict]:
    if not path.exists():
        print(f"Roadmap {path} not found: it is created with the first idea.", file=sys.stderr)
        return []
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or []


def truncate(s, n):
    s = str(s) if s else ""
    return s if len(s) <= n else s[: n - 1] + "…"


def cmd_show(entries, _channels):
    grouped = {s: [] for s in STATUS_ORDER}
    for e in entries:
        grouped.setdefault(e.get("status", "idea"), []).append(e)

    for status, items in grouped.items():
        if not items:
            continue
        emoji = STATUS_EMOJI.get(status, "")
        print(f"\n{emoji} {status.upper()} ({len(items)})")
        print(f"  {'ID':<35} {'TITLE':<50} {'CAT':<22} {'SCHEDULED':<12}")
        print(f"  {'-'*35} {'-'*50} {'-'*22} {'-'*12}")
        for e in items:
            print(
                f"  {truncate(e.get('id', ''), 35):<35} "
                f"{truncate(e.get('title', ''), 50):<50} "
                f"{truncate(e.get('category', ''), 22):<22} "
                f"{str(e.get('scheduled', '') or ''):<12}"
            )


def cmd_calendar(entries, _channels):
    scheduled = [e for e in entries if e.get("scheduled") and e.get("status") != "published"]
    scheduled.sort(key=lambda e: str(e.get("scheduled", "")))
    if not scheduled:
        print("No upcoming scheduled posts.")
        return
    print(f"\n📆 CALENDAR ({len(scheduled)} posts)")
    print(f"  {'DATE':<12} {'STATUS':<10} {'TITLE':<55} {'SERIES'}")
    print(f"  {'-'*12} {'-'*10} {'-'*55} {'-'*30}")
    for e in scheduled:
        print(
            f"  {str(e.get('scheduled', '')):<12} "
            f"{e.get('status', ''):<10} "
            f"{truncate(e.get('title', ''), 55):<55} "
            f"{e.get('series', '') or ''}"
        )


def cmd_gaps(entries, channels):
    if not channels:
        print("No channel is enabled in the profile: nothing to distribute.")
        return
    published = [e for e in entries if e.get("status") == "published"]
    if not published:
        print("No published posts found.")
        return

    gaps = [
        e for e in published
        if any(not (e.get("distributed") or {}).get(ch, False) for ch in channels)
    ]
    if not gaps:
        print("✅ All published posts are on every enabled channel.")
        return

    print(f"\n🔴 DISTRIBUTION GAPS ({len(gaps)} posts)\n")
    print(f"  {'TITLE':<50} " + " ".join(f"{ch[:4]:>6}" for ch in channels))
    print(f"  {'-'*50} " + " ".join(f"{'------':>6}" for _ in channels))
    for e in gaps:
        dist = e.get("distributed") or {}
        flags = " ".join(f"{'  ✅':>6}" if dist.get(ch) else f"{'  ❌':>6}" for ch in channels)
        print(f"  {truncate(e.get('title', ''), 50):<50} {flags}")
    print("\n  Channels: " + " | ".join(channels))


COMMANDS = {"show": cmd_show, "calendar": cmd_calendar, "gaps": cmd_gaps}


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "show"
    if cmd not in COMMANDS:
        print(f"Unknown command: {cmd}. Use: {' | '.join(COMMANDS)}", file=sys.stderr)
        sys.exit(1)
    profile = load_profile_or_exit()
    COMMANDS[cmd](load(profile.roadmap_path), profile.active_channels)


if __name__ == "__main__":
    main()
