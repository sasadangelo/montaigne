"""The smaller tools: the social helpers, the calendar, the idea check, the Medium importer."""

import sys
import evaluate
import import_medium
import pytest
import roadmap
import substack_draft
import tweet_intent

# ------------------------------------------------------------------------------------------- social


@pytest.mark.parametrize(
    "text, length",
    [
        ("hello", 5),
        ("Read it → https://example.com/a-very-long-path/that-goes-on/", 8 + 2 + 1 + 23),
        ("🚀", 2),
        ("👍🏽", 2),  # the skin tone modifier does not count
    ],
)
def test_tweet_length_as_x_counts_it(text, length):
    assert tweet_intent.weighted_length(text) == length


def test_tweet_too_long_opens_nothing(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["tweet_intent.py", "--open"])
    monkeypatch.setattr(sys, "stdin", _Stdin("x" * 281))
    opened = []
    monkeypatch.setattr(tweet_intent.webbrowser, "open", opened.append)
    with pytest.raises(SystemExit) as exit_info:
        tweet_intent.main()
    assert exit_info.value.code == 1 and not opened
    assert "TOO LONG" in capsys.readouterr().out


def test_substack_intro_to_html():
    title, subtitle, body = substack_draft.parse(
        "**Title:** Keep your data\n**Subtitle:** Volumes, simply.\n\nWhy I wrote it, with a "
        "[link](https://example.com/a/).\n\n→ **one**\n→ *two*\n\nRead the full article here: [x](https://example.com/a/)"
    )
    assert (title, subtitle) == ("Keep your data", "Volumes, simply.")
    html = substack_draft.body_html(body)
    assert '<a href="https://example.com/a/">link</a>' in html
    assert "<ul><li><p><strong>one</strong></p></li><li><p><em>two</em></p></li></ul>" in html
    assert substack_draft.editor_url("https://jane.substack.com/").endswith("/publish/post?type=newsletter")


class _Stdin:
    def __init__(self, text: str) -> None:
        self.text = text

    def read(self) -> str:
        return self.text


# ----------------------------------------------------------------------------------------- calendar


def test_calendar_gaps(blog, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["roadmap.py", "gaps"])
    roadmap.main()
    out = capsys.readouterr().out
    assert "DISTRIBUTION GAPS (1 posts)" in out and "Docker volumes" in out


def test_calendar_show(blog, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["roadmap.py", "show"])
    roadmap.main()
    assert "Kubernetes persistent volumes" in capsys.readouterr().out


# ---------------------------------------------------------------------------------------------- idea


def test_idea_overlap_with_the_roadmap(blog, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["evaluate.py", "Docker", "volumes", "for", "Postgres"])
    evaluate.main()
    out = capsys.readouterr().out
    assert "Docker volumes" in out and "Docker Compose volumes" in out
    assert "Type hints" not in out


def test_idea_without_overlap(blog, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["evaluate.py", "sourdough", "bread", "baking"])
    evaluate.main()
    assert "No similar posts" in capsys.readouterr().out


# ----------------------------------------------------------------------------------- medium importer


def test_medium_html_becomes_jekyll_markdown(tmp_path):
    html = (
        "<h3>First section</h3><p>Text with <strong>bold</strong> and a "
        '<a href="https://medium.com/@jane/other-post-123">Medium link</a>.</p>'
        "<pre>print('hi')</pre><h4>Sub</h4><ul><li>one</li><li>two</li></ul>"
        "<hr><p>Originally published somewhere</p>"
    )
    markdown, images = import_medium.convert_medium_html(
        html, "A title", "a-title", "2024-01-02", "DevOps", None, "An excerpt", None, tmp_path, set()
    )
    assert markdown.startswith('---\nlayout: post\ntitle: "A title"')
    assert "## First section" in markdown and "### Sub" in markdown
    assert "**bold**" in markdown and "- one" in markdown
    assert "Originally published" not in markdown
    assert images == []


def test_slugify():
    assert import_medium.slugify("  Docker: volumes & you! ") == "docker-volumes-you"


def test_tagged_links(blog, monkeypatch, capsys):
    import utm
    from montaigne_posts import tagged_url

    assert (
        tagged_url("https://example.com/a/?ref=x&utm_source=old#part", "substack", "a")
        == "https://example.com/a/?ref=x&utm_source=substack&utm_medium=email&utm_campaign=a#part"
    )
    monkeypatch.setattr(sys, "argv", ["utm.py", "docker-volumes"])
    utm.main()
    assert capsys.readouterr().out.splitlines() == [
        "medium: https://example.com/docker-volumes/?utm_source=medium&utm_medium=referral&utm_campaign=docker-volumes",
        "twitter: https://example.com/docker-volumes/?utm_source=twitter&utm_medium=social&utm_campaign=docker-volumes",
        "linkedin: https://example.com/docker-volumes/?utm_source=linkedin&utm_medium=social"
        "&utm_campaign=docker-volumes",
    ]
