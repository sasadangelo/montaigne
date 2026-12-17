---
name: calendar
description: Use when the user wants to manage the blog's editorial calendar — add ideas, change a post's status, schedule or reschedule posts, view the pipeline, see what is published but not yet on every channel, or mark a post as distributed.
---

# Calendar — the blog's editorial calendar

The roadmap tracks every idea, draft and published post of the blog in one YAML file. This
skill reads and changes it.

## Step 0 — Load the blog profile

Follow `${CLAUDE_PLUGIN_ROOT}/references/profile.md`. Then read the roadmap's data model in
`${CLAUDE_PLUGIN_ROOT}/references/roadmap.md`: entry fields, status values, distribution flags,
and the editing rules.

The script below reads the profile itself: run it from anywhere in the blog's repository.

```shell
uv run ${CLAUDE_PLUGIN_ROOT}/skills/calendar/scripts/roadmap.py show       # by status
uv run ${CLAUDE_PLUGIN_ROOT}/skills/calendar/scripts/roadmap.py calendar   # upcoming, by date
uv run ${CLAUDE_PLUGIN_ROOT}/skills/calendar/scripts/roadmap.py gaps       # not yet on every enabled channel
```

## Operations

### 1. View the roadmap

When the user asks for the roadmap, pipeline, backlog or calendar: run `roadmap.py show` and
present the result as a table grouped by status.

### 2. Add an idea

1. Ask for what is missing: title, category, series, scheduled date.
2. Make a kebab-case `id` from the title, and check that it is not already used.
3. Append the entry at the end of the roadmap, with `status: idea` and a `distributed` flag set
   to `false` for every channel listed in the profile.
4. Show the new entry.

### 3. Change status

When the user promotes or demotes an entry (idea → planned → draft → published):

1. Change its `status:`.
2. When it becomes `published`, make sure `slug:` is set.
3. Confirm the change.

### 4. Schedule or reschedule

1. Change `scheduled:` on the entry.
2. Run `roadmap.py calendar` to show the updated calendar.

### 5. Mark as distributed

When the user says a post is on a channel:

1. Set that channel's flag to `true` in the entry's `distributed:`.
2. Show which enabled channels are still missing for that post.

### 6. Show distribution gaps

When the user asks what is published but not yet distributed: run `roadmap.py gaps` and show a
table of post × enabled channel, ✅ for done, ❌ for missing. Disabled channels are not gaps.

### 7. Remove an entry

1. Confirm the id and title with the user.
2. Remove the entry's block.

## Rules

- Follow the editing rules in `references/roadmap.md`: read before editing, targeted edits only,
  never change an `id`, ISO dates, categories from the profile only.
- Every entry keeps a flag for every channel listed in the profile.
