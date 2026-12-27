---
name: blog
description: Montaigne's entry point — lists the blog commands and the post pipeline, and routes a request such as "/montaigne:blog social my-post" to the right skill (onboarding, advisor, idea, planner, research, writer, illustrator, review, refresh, calendar, kpi, medium-importer, medium-mirror, social, video, style).
disable-model-invocation: true
argument-hint: "[onboarding|advisor|idea|planner|research|write|illustrate|review|refresh|calendar|kpi|medium-importer|medium-mirror|social|video|style] [topic or slug]"
---

# Montaigne — a blog engine

Montaigne runs a blog's whole lifecycle, from the idea to the posts that promote it. Its skills
are generic; each blog's settings and style live in the blog's repository, in `.montaigne/`.

## First time on a blog

Run `/montaigne:onboarding` in the blog's repository. It writes `.montaigne/profile.yml` and the
style guide; every other skill needs them.

## Commands

| Command | What it does |
| --- | --- |
| `/montaigne:onboarding` | Set up the blog, or change its settings |
| `/montaigne:advisor` | Strategic review, content gaps, direction, channel strategy; blog audit; overlapping posts |
| `/montaigne:idea <topic>` | Evaluate an idea: approve, reject or transform |
| `/montaigne:planner <topic>` | Plan an approved idea: outline, front matter, series |
| `/montaigne:research <topic> [links, notes]` | Your links and notes, references, data and competitor gaps |
| `/montaigne:writer <topic>` | Write the draft in the blog's style |
| `/montaigne:illustrator <slug>` | Draw the hero image and diagrams (SVG) |
| `/montaigne:review <slug>` | Check the draft, fix it, publish it |
| `/montaigne:refresh <slug>` | Update a published post: facts, versions, links, excerpt |
| `/montaigne:calendar` | The editorial calendar and distribution status |
| `/montaigne:kpi` | Monthly KPIs from Google Analytics and Search Console |
| `/montaigne:medium-importer` | Import an article from Medium |
| `/montaigne:medium-mirror <slug>` | Mirror a published post on Medium |
| `/montaigne:social <slug>` | Promote a post on the enabled channels |
| `/montaigne:video <slug> [slug…]` | Turn posts into a long video and a short, ready to upload |
| `/montaigne:style` | Apply, explain or update the style guide |

The skills also start on their own when a request matches them ("evaluate this idea",
"write the post", "what is not distributed yet?").

## The pipeline of a new post

```
idea → planner → research → writer → illustrator → review → publish → medium-mirror → social
```

| Step | Skill | Result |
| --- | --- | --- |
| 1. Evaluate the idea | idea | approve / reject / transform; roadmap entry |
| 2. Plan | planner | outline, front matter, series placement; `planned` |
| 3. Research | research | `<research.dir>/<slug>/` with your seed, 5 reference articles and `notes.md` |
| 4. Write | writer | `<drafts_dir>/<slug>.md`; `draft` |
| 5. Illustrate | illustrator | `<slug>-hero.svg` and diagrams in `<images_dir>` |
| 6. Review | review | fix list and score; fixes applied |
| 7. Publish | review | the post in `<posts_dir>`; `published`; commit, push, deploy |
| 8. Mirror on Medium | medium-mirror | only when Medium mirroring is on in the profile |
| 9. Promote | social | one post per enabled channel, ready to publish |
| 10. Video (optional) | video | a script to approve, then a long video for YouTube and a vertical short |

## After publishing

| Task | Skill | Result |
| --- | --- | --- |
| Monthly numbers | kpi | `<kpi.dir>/YYYY-MM.md`: visits, sources, search, decaying posts, opportunities |
| Audit the blog | advisor | every post scored and checked; broken links, duplicates, orphan and stale posts |
| Overlapping posts | advisor | pairs that compete in search: merge, set apart or link |
| Refresh a post | refresh | aged facts, versions and links updated; the modified date for real changes |

## Routing

1. Read the first word of the arguments.
2. Without one, show the commands table and ask what the user needs.
3. Otherwise start the matching skill with the rest of the arguments:

| Word | Skill |
| --- | --- |
| `onboarding`, `setup`, `init` | onboarding |
| `advisor`, `strategy`, `audit`, `overlap` | advisor |
| `idea` | idea |
| `planner`, `plan` | planner |
| `research` | research |
| `write`, `writer` | writer |
| `illustrate`, `illustrator` | illustrator |
| `review`, `reviewer`, `publish` | review |
| `refresh`, `update` | refresh |
| `calendar`, `roadmap` | calendar |
| `kpi`, `analytics`, `stats` | kpi |
| `medium-importer`, `import` | medium-importer |
| `medium-mirror`, `mirror` | medium-mirror |
| `social` | social |
| `video`, `youtube`, `short` | video |
| `style` | style |

If `.montaigne/profile.yml` is missing in the current project, start with the onboarding
whatever the command was, and say why.
