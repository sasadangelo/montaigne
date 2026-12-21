import pytest
from montaigne_profile import ProfileError, find_profile, load_profile, load_profile_or_exit


def test_profile_is_found_from_a_subfolder(blog):
    sub = blog.root / "_posts"
    assert find_profile(sub) == blog.path
    assert load_profile(sub).root == blog.root


def test_dotted_values_and_defaults(blog):
    assert blog.get("blog.url") == "https://example.com"
    assert blog.get("blog.missing", "fallback") == "fallback"
    assert blog.get("blog.url.deeper") is None
    assert blog.path_of("platform.posts_dir", "_x") == blog.root / "_posts"
    assert blog.roadmap_path == blog.root / "_data" / "roadmap.yml"
    assert blog.categories == ["DevOps", "Python"]


def test_channels_known_first_and_only_enabled_active(blog):
    blog.data["channels"]["mastodon"] = {"enabled": True}
    assert blog.channels == ["medium", "substack", "twitter", "linkedin", "mastodon"]
    assert blog.active_channels == ["medium", "twitter", "linkedin", "mastodon"]


def test_missing_profile_sends_to_the_onboarding(tmp_path):
    with pytest.raises(ProfileError, match="onboarding"):
        find_profile(tmp_path)


def test_invalid_profile(tmp_path):
    (tmp_path / ".montaigne").mkdir()
    (tmp_path / ".montaigne" / "profile.yml").write_text("- just\n- a list\n", encoding="utf-8")
    with pytest.raises(ProfileError, match="mapping"):
        load_profile(tmp_path)
    (tmp_path / ".montaigne" / "profile.yml").write_text("key: [unclosed\n", encoding="utf-8")
    with pytest.raises(ProfileError, match="not valid YAML"):
        load_profile(tmp_path)


def test_load_or_exit_exits_with_the_message(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exit_info:
        load_profile_or_exit()
    assert exit_info.value.code == 1
    assert "ERROR" in capsys.readouterr().err
