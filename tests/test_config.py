import pytest

from benbird.config import ConfigError, load_config, parse_config


def test_ntu_cool_only():
    config = parse_config({"ntu_cool_url": "https://cool/x.ics"})
    assert config.assignment_source == "ntu_cool"
    assert config.ics_urls == ("https://cool/x.ics",)


def test_agent_calendar_replaces_ntu_cool_and_extras_always_count():
    config = parse_config({
        "ntu_cool_url": "https://cool/x.ics",
        "agent_calendar_url": "https://g/duet.ics",
        "extra_calendar_urls": ["https://g/me.ics", "https://g/duet.ics"],
    })
    assert config.assignment_source == "agent"
    assert config.ics_urls == ("https://g/duet.ics", "https://g/me.ics")


def test_legacy_list_still_works():
    assert parse_config({"ics_urls": ["https://old/a.ics"]}).ics_urls == ("https://old/a.ics",)


def test_bad_values_and_empty_config(tmp_path):
    with pytest.raises(ConfigError):
        parse_config({"ntu_cool_url": 3})
    with pytest.raises(ConfigError):
        load_config(tmp_path)  # creates the template
    with pytest.raises(ConfigError):
        load_config(tmp_path)  # template has no URL yet
    assert "ntu_cool_url" in (tmp_path / "config.toml").read_text(encoding="utf-8")
