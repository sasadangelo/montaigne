<img src="docs/assets/hero.svg" width="100%" alt="Montaigne, the AI blog engine for Claude Code: you type /montaigne:idea with a topic and the idea is approved; the pipeline lights up stage by stage as the post is planned, researched, written line by line with a quill, illustrated with a hand-drawn picture, reviewed with a score that climbs to 92 out of 100, and promoted with a post ready for X, Substack, LinkedIn and Medium.">

<h1 align="center">Montaigne 🪶</h1>

<p align="center">
  <b>Your AI blog engine, inside <a href="https://code.claude.com">Claude Code</a>.</b><br>
  From the idea to the posts that promote it, written in <i>your</i> voice.
</p>

<p align="center">
  <a href="#see-it-in-action">Demo</a> ·
  <a href="#install">Install</a> ·
  <a href="#get-started">Get started</a> ·
  <a href="#commands">Commands</a> ·
  <a href="#how-a-post-is-made">How a post is made</a> ·
  <a href="#faq">FAQ</a> ·
  <a href="docs/roadmap.md">Roadmap</a> ·
  <a href="https://sasadangelo.github.io/montaigne/">Site</a>
</p>

<p align="center">
  <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/version-0.1.5-1b2a52?style=flat-square" alt="Version 0.1.5"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-b8892a?style=flat-square" alt="MIT license"></a>
  <a href="https://code.claude.com/docs/en/plugins"><img src="https://img.shields.io/badge/Claude%20Code-plugin-D97757?style=flat-square" alt="Claude Code plugin"></a>
  <a href="docs/development.md#6-scripts"><img src="https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+"></a>
  <a href="https://jekyllrb.com"><img src="https://img.shields.io/badge/platform-Jekyll-CC0000?style=flat-square&logo=jekyll&logoColor=white" alt="Platform: Jekyll"></a>
  <a href="docs/guide.md#7-promoting-a-post"><img src="https://img.shields.io/badge/channels-Medium%20%C2%B7%20Substack%20%C2%B7%20X%20%C2%B7%20more-000000?style=flat-square" alt="Channels: Medium, Substack, X and more"></a>
</p>

**Montaigne is a blog-engine plugin for Claude Code.** It runs your blog's whole lifecycle with
you: it evaluates ideas, plans posts, researches them, writes drafts in your style, draws the
diagrams, reviews and publishes, keeps the editorial calendar, and prepares the posts that
promote each article on X, Substack, LinkedIn, Instagram, Facebook and Medium.

What you get:

- **Posts in your voice.** Montaigne reads the posts you already wrote and turns them into a style
  guide that every step follows: your tone, your structure, your way of closing.
- **Ideas with a verdict.** Each idea is scored, checked against the posts you already have, and
  approved, transformed or rejected before you spend a minute on it.
- **Research that starts from you.** Your angle, links and notes come first; then reference
  articles, sourced data and what competing posts leave out.
- **A review that measures.** Scripts measure readability, links and lengths; every cited claim
  is checked against its source; the built page gets an on-page SEO check (title, description,
  canonical, one H1, broken links, social tags, structured data). Then a prioritised fix list
  with line numbers and a score out of 100.
- **A blog that does not age.** A monthly report from Google Analytics and Search Console, from
  the first search impression to the newsletter sign-up, the speed of every page, an audit of
  every post (broken links, duplicates, orphan, stale and overlapping posts, heavy pages), and a
  refresh that updates an old post's facts and links in your voice.
- **An editorial calendar that knows the state of every post**, from idea to published, and on
  which channels each one is still missing.
- **Promotion ready for a click.** One post per channel, written for that channel, opened in your
  browser with your own accounts. Nothing is published behind your back.

> Michel de Montaigne invented the essay in 1580: writing in the first person to make sense of
> what you know. A blog is the same idea, four centuries later.

## See it in action

Type `/montaigne:blog` to see every command:

![Montaigne /montaigne:blog demo: the commands of the blog engine listed in Claude Code](docs/assets/demo-commands.gif)

Evaluate an idea: Montaigne checks it against the blog's posts and roadmap, scores it, and
explains the verdict:

![Montaigne /montaigne:idea demo: an idea for a post on an AI running coach checked for duplicates and scored on fit, uniqueness, reader value, authority and series potential](docs/assets/demo-idea.gif)

Look at the editorial calendar: the posts by status, the series, and what comes next:

![Montaigne /montaigne:calendar demo: the blog's roadmap shown by status, with the series and the planned posts](docs/assets/demo-calendar.gif)

## Install

<img src="docs/assets/install.svg" width="100%" alt="Installing Montaigne in Claude Code: you type claude plugin marketplace add sasadangelo/montaigne, then claude plugin install montaigne@montaigne; the plugin's seventeen skills appear one by one, with the researcher agent and two Jekyll plugins, and the first command is /montaigne:onboarding.">

You need [Claude Code](https://claude.com/claude-code), a **Jekyll** blog in a Git repository
(other platforms are planned), and [`uv`](https://docs.astral.sh/uv/) to run the helper scripts:
it installs their Python dependencies by itself.

```shell
claude plugin marketplace add sasadangelo/montaigne
claude plugin install montaigne@montaigne
```

Add `--scope project` to the install, run from your blog's repository, to enable it for that
repository only and share the setting with your collaborators.

## Get started

<img src="docs/assets/onboarding.svg" width="100%" alt="Montaigne's onboarding: you type /montaigne:onboarding; Montaigne reads your posts one by one, learns your voice, audience, structure, code languages, categories and channels, and writes the blog's profile, .montaigne/profile.yml, and its style guide, .montaigne/style.md.">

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

## Commands

Seventeen commands in five groups. Open one to see what is inside; `/montaigne:blog` lists them
all, and the skills also start on their own when a request matches them ("evaluate this idea",
"what is not distributed yet?").

<details>
<summary><b>Set up</b> (3 commands)</summary>
<br>

- <code>/montaigne:onboarding</code>: Set up the blog, or change its settings
- <code>/montaigne:style</code>: Apply, explain or update the style guide
- <code>/montaigne:blog [command] [topic or slug]</code>: List the commands, or route a request to the right one

</details>

<details>
<summary><b>Plan</b> (4 commands)</summary>
<br>

- <code>/montaigne:advisor</code>: Strategic review, content gaps, direction, channel strategy; the blog audit (every post scored and checked, broken links, duplicates, orphan, stale and overlapping posts, the weight of every page)
- <code>/montaigne:idea &lt;topic&gt;</code>: Evaluate an idea: approve, transform or reject, with a duplicate check
- <code>/montaigne:planner &lt;topic&gt;</code>: Plan an approved idea: outline, front matter, series placement
- <code>/montaigne:calendar</code>: The editorial calendar and what has been shared on each channel

</details>

<details>
<summary><b>Write</b> (4 commands)</summary>
<br>

- <code>/montaigne:research &lt;topic&gt; [links, notes]</code>: Your links and notes, reference articles, data and competitor gaps
- <code>/montaigne:writer &lt;topic&gt;</code>: Write the draft in the blog's style
- <code>/montaigne:illustrator &lt;slug&gt;</code>: Draw the hero image and the diagrams as hand-drawn SVG
- <code>/montaigne:review &lt;slug&gt;</code>: Check the draft, score it, fix it and publish it

</details>

<details>
<summary><b>Promote</b> (4 commands)</summary>
<br>

- <code>/montaigne:social &lt;slug&gt;</code>: One post per enabled channel, opened ready to publish
- <code>/montaigne:medium-mirror &lt;slug&gt;</code>: Mirror a published post on Medium
- <code>/montaigne:medium-importer</code>: Import an article you published on Medium
- <code>/montaigne:video &lt;slug&gt; [slug…]</code>: Turn one or more posts into videos: a script you approve, a natural voice (free, or Amazon Polly), animated scenes, a long version for YouTube and a vertical short for Shorts, Reels, X and LinkedIn, ready to upload

</details>

<details>
<summary><b>Grow</b> (2 commands)</summary>
<br>

- <code>/montaigne:kpi</code>: Monthly KPIs from Google Analytics and Search Console: the traffic and search funnels, sources down to the page that sent each reader, tagged promotion links, newsletter sign-ups, decaying posts, opportunities; PageSpeed and Core Web Vitals; a dashboard
- <code>/montaigne:refresh &lt;slug&gt;</code>: Update a published post: aged facts and versions, links, internal links, excerpt

</details>

## How a post is made

| Step | Command | You get | Roadmap |
| --- | --- | --- | --- |
| 1. Idea | `idea` | A scored verdict: approve, transform or reject | `idea` |
| 2. Plan | `planner` | Outline, front matter, series placement, hero brief | `planned` |
| 3. Research | `research` | Your seed, 5 reference articles, sourced data, competitor gaps | |
| 4. Write | `writer` | A complete draft in your voice and format, linked to your related posts | `draft` |
| 5. Illustrate | `illustrator` | Hero image and diagrams as hand-drawn SVG | |
| 6. Review | `review` | Measured checks, a fact check, an on-page SEO check, a prioritised fix list and a quality score; the fixes you approve | |
| 7. Publish | `review` | The post moved to your posts folder, the series index updated, links from older posts | `published` |
| 8. Promote | `social`, `medium-mirror`, `video` | One post per channel, ready for a click; a long video and a short | `distributed` |

<details>
<summary><b>See a review</b>: the scorecard the review returns</summary>

```markdown
## Review: "Docker Volumes in Practice"
Origin: written for the blog

### 🟡 IMPORTANT (degrades quality)
1. [line ~84] code block without a language tag → add `yaml`

### 🔵 MINOR (polish)
1. [line ~132] alt text "diagram" → describe what the diagram shows

### 📊 Quality score
| Category              | Score | Max |
|-----------------------|-------|-----|
| Content Quality       | 28    | 30  |
| SEO Optimization      | 22    | 25  |
| E-E-A-T Signals       | 14    | 15  |
| Technical Elements    | 14    | 15  |
| AI Citation Readiness | 14    | 15  |
| **Total**             | **92**| 100 |

**Rating:** Exceptional
92/100 — 0 critical, 1 important, 1 minor. Needs minor fixes.
```

Example scores. The review applies the fixes you approve, then publishes the post.

</details>

The whole pipeline, with what every step reads and writes, is in
[the post pipeline](docs/pipeline.md).

## The calendar

<img src="docs/assets/calendar.svg" width="100%" alt="Montaigne's calendar: a board with four columns, idea, planned, draft and published; a post on Docker volumes moves from idea to published, then its distribution flags light up for X, LinkedIn, Medium and Substack, and the gaps of an older post are filled.">

Every idea, draft and published post is one entry in your blog's roadmap (`_data/roadmap.yml`),
with its status, its series, its date and a flag for every channel. The calendar shows where
each post is, and on which channels a published post is still missing, so nothing written is
left unpromoted.

## FAQ

<details>
<summary><b>Is it free?</b></summary>
<br>

Yes. Montaigne is MIT licensed and runs on your Claude Code plan. It needs no API keys and no
paid service.

</details>

<details>
<summary><b>Does it publish anything on its own?</b></summary>
<br>

No. The draft becomes a post only when you approve the review, and pushing it live is your
commit. On the channels, Montaigne writes each post and opens the page to publish it, with the
text ready to paste: the click is yours.

</details>

<details>
<summary><b>Will the posts sound like me?</b></summary>
<br>

That is the point of the onboarding. It learns your voice, structure and habits from the posts
you already wrote, and writes them down in a style guide you can read and change. The writer
follows it, and the review checks every draft against it.

</details>

<details>
<summary><b>Does it make up facts?</b></summary>
<br>

It is built not to. The research starts from your own links and notes and keeps the source of
every figure, and the writer cites them. The review fetches every source the post cites and
checks that the claim is there: each one is verified, paraphrased, not found or unsourced, and a
claim its source does not support blocks publication. You should still read what you publish.

</details>

<details>
<summary><b>Which blogs does it work with?</b></summary>
<br>

Jekyll blogs in a Git repository today, including those on GitHub Pages. The skills are generic;
what is specific to a platform lives in one guide per platform, so others can be added.

</details>

<details>
<summary><b>How is it different from asking Claude to write a post?</b></summary>
<br>

A prompt gives you one draft. Montaigne keeps your blog's profile, style guide and roadmap in
your repository, so every step knows your blog: which ideas you already covered, which series a
post belongs to, how you write, and where each post still has to be shared.

</details>

<details>
<summary><b>Does my content leave my computer?</b></summary>
<br>

Montaigne runs inside Claude Code, so your drafts are sent to Claude, as anything else you work
on there. The research reads public web pages. Your profile, style guide, roadmap and drafts are
files in your blog's repository, and posting on the channels happens in your browser, with your
own accounts.

</details>

<details>
<summary><b>What is coming next?</b></summary>
<br>

The approved phases are done: the scripts are tested on every push, and the KPIs follow the reader
from the first search impression to the newsletter sign-up, with the speed of every page. Translated
posts linked with `hreflang` wait for a decision. See the [roadmap](docs/roadmap.md).

</details>

## Documentation

Also on the [Montaigne site](https://sasadangelo.github.io/montaigne/).

- [User guide](docs/guide.md): setup, the profile, the style guide, the pipeline, the channels
- [The post pipeline](docs/pipeline.md): each step in detail, and what every skill reads and writes
- [Development](docs/development.md): how the plugin works, developing it, adding a platform or
  a channel
- [Roadmap](docs/roadmap.md): what comes next
- [Changelog](CHANGELOG.md)

## License

[MIT](LICENSE) © Salvatore D'Angelo
