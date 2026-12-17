# The roadmap

The roadmap is the blog's editorial calendar: one YAML list at `platform.roadmap`
(default `_data/roadmap.yml`), one entry per idea, draft or published post.

```yaml
- id: unique-kebab-case-id      # required, unique, the stable key: never change it
  title: "Post Title"           # required
  status: idea                  # idea | planned | draft | published
  category: "Category Name"     # one of the profile's categories
  series: series-id             # optional, same value as the post's series key
  scheduled: YYYY-MM-DD         # optional, planned publication date
  slug: post-slug               # optional until draft; required when published
  notes: >                      # optional, free text
    ...
  distributed:                  # one flag per channel listed in the profile
    medium: false
    substack: false
    twitter: false
```

Status values:

- `idea`: a raw idea, not yet planned
- `planned`: approved, with an outline or a date
- `draft`: the post file exists in the drafts folder
- `published`: the post file exists in the posts folder and is live

Distribution flags:

- Every entry has a flag for **every channel listed in the profile's `channels`**,
  enabled or not, so a channel can be enabled later without editing old entries.
  A new entry gets them all, set to `false`.
- A flag becomes `true` only when the user confirms the post is on that channel.
- Only channels with `enabled: true` count as missing (`roadmap.py gaps`).

Rules:

- Read the file before every change, and change it with small, targeted edits:
  never rewrite the whole file, so comments and formatting survive.
- Dates are ISO 8601 (`YYYY-MM-DD`).
- `category` values come only from the profile's `categories`.
