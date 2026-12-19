# Loading the blog profile

Every Montaigne skill starts by loading the profile of the blog it works on.

1. Find `.montaigne/profile.yml` at the root of the blog's repository (the current
   project). If it does not exist, stop and tell the user to run the onboarding first
   (`/montaigne:onboarding`): no skill guesses a blog's settings.
2. Read it. The fields are documented in `${CLAUDE_PLUGIN_ROOT}/templates/profile.yml`.
3. Read the platform guide named by `platform.name`:
   `${CLAUDE_PLUGIN_ROOT}/platforms/<platform.name>/PLATFORM.md`.
4. When the skill writes or judges post content, also read the style guide at
   `style.guide` (and `style.reference` when it exists).

What comes from the profile, never from memory or habit:

| Need | Field |
| --- | --- |
| Blog name, URL, language, audience | `blog.*` |
| Author's background and authority | `author.*` |
| Folders and files | `platform.posts_dir`, `drafts_dir`, `images_dir`, `roadmap`, `series_index` |
| Series front matter key | `platform.series_key` |
| Front matter field of the last real change | `platform.modified_key` (default `last_modified_at`) |
| Allowed categories | `categories` |
| Closing block of every post | `style.closing_block` (`<placeholders>` filled in per post) |
| Who makes the hero image | `illustrations.hero`: `svg` (the illustrator), `photo` (the author), `none` |
| Strategy document | `editorial_plan` (optional) |
| Illustration size and colours | `illustrations.*` |
| Research folder | `research.dir` |
| Google Analytics 4, Search Console, monthly figures | `kpi.*` (credentials outside the repository) |
| Channels and their settings | `channels.<name>`; only `enabled: true` ones are used |

A post's public URL is `<blog.url>` followed by `platform.permalink` resolved for the post, as
the platform guide's "Post URL" section explains (with the default `/:slug/`:
`<blog.url>/<slug>/`).

Write posts in `blog.language`. Talk to the user in the language they write in.
