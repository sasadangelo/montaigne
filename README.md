<p align="center"><img src=".claude-plugin/icon.png" width="200" alt="Montaigne, the AI blog engine: Michel de Montaigne with a quill and a glowing book"></p>

# Montaigne

**A blog engine for Claude Code.** Montaigne runs your blog's whole lifecycle with you: it
evaluates ideas, plans posts, researches them, writes drafts in *your* style, draws the
diagrams, reviews and publishes, keeps the editorial calendar, and prepares the posts that
promote each article on X, Substack, LinkedIn, Instagram, Facebook and Medium.

> Michel de Montaigne invented the essay in 1580: writing in the first person to make sense of
> what you know. A blog is the same idea, four centuries later.

## What it does

| Stage | Skill | You get |
| --- | --- | --- |
| Set up | `onboarding` | Your blog's profile and style guide, read from your posts |
| Strategy | `advisor` | Content gaps, priorities, channel strategy |
| Idea | `idea` | A scored verdict: approve, transform or reject, with duplicate check |
| Plan | `planner` | Outline, front matter, series placement |
| Research | `research` | 5 reference articles, sourced data, competitor gaps |
| Write | `writer` | A complete draft in your voice and format |
| Illustrate | `illustrator` | Hero image and diagrams as hand-drawn SVG |
| Review | `review` | A prioritised fix list, a quality score, then publication |
| Calendar | `calendar` | The roadmap: what is planned, drafted, published, distributed |
| Promote | `social` | One post per enabled channel, opened ready to publish |
| Medium | `medium-mirror`, `medium-importer` | Mirror posts on Medium, import articles from it |

Nothing is published behind your back: every post is prepared for a paste and a click by you.

## Requirements

- [Claude Code](https://claude.com/claude-code)
- A **Jekyll** blog in a Git repository (other platforms are planned)
- [`uv`](https://docs.astral.sh/uv/) to run the helper scripts (it installs their Python
  dependencies by itself)
- macOS for the Substack helper (it copies formatted text to the clipboard); the other helpers
  work on macOS, Linux and Windows

## Install

```shell
claude plugin marketplace add sasadangelo/montaigne
claude plugin install montaigne@montaigne
```

Add `--scope project` to the install, run from your blog's repository, to enable it for that
repository only and share the setting with your collaborators.

## Get started

In your blog's repository:

```text
/montaigne:onboarding
```

The onboarding reads your `_config.yml` and your posts, asks you to confirm what it found
(title, author, categories, channels), and writes `.montaigne/profile.yml` and your style guide
`.montaigne/style.md`. Then:

```text
/montaigne:idea a post about <topic>
```

and follow the pipeline: `idea → planner → research → writer → illustrator → review → social`.
`/montaigne:blog` lists every command.

## Documentation

- [User guide](docs/guide.md): setup, the profile, the style guide, the pipeline, the channels
- [The post pipeline](docs/pipeline.md): each step in detail, and what every skill reads and writes
- [Development](docs/development.md): how the plugin works, developing it, adding a platform or
  a channel

## License

[MIT](LICENSE) © Salvatore D'Angelo
