import logging
from pathlib import Path

import pytest

import main
from config import ConfigError, Settings
from wcl import Throttled

ENV = {
    "WCL_CLIENT_ID": "cid",
    "WCL_CLIENT_SECRET": "csecret",
    "WCL_GUILD_ID": "842527",
    "WOW_OUT_DIR": "/out",
}


class TestSettings:
    def test_defaults_and_blank_values(self):
        s = Settings.from_env(
            {**ENV, "WCL_HOST": "", "WOW_SETTLE_MINUTES": " ", "DISCORD_WEBHOOK_URL": ""}
        )
        assert s.host == "forever.warcraftlogs.com"
        assert s.settle_minutes == 60
        assert s.public_url == "https://wow.jyablonski.dev"
        assert s.discord_webhook_url == ""
        assert s.out_dir == Path("/out")
        assert str(s.timezone) == "America/New_York"

    def test_overrides(self):
        s = Settings.from_env(
            {
                **ENV,
                "WOW_PUBLIC_URL": "https://x.example/",
                "WOW_SETTLE_MINUTES": "15",
                "WOW_TIMEZONE": "UTC",
            }
        )
        assert (s.public_url, s.settle_minutes, str(s.timezone)) == ("https://x.example", 15, "UTC")

    def test_secrets_not_in_repr(self):
        s = Settings.from_env({**ENV, "DISCORD_WEBHOOK_URL": "https://discord/hook-secret"})
        assert "csecret" not in repr(s) and "hook-secret" not in repr(s)

    @pytest.mark.parametrize(
        ("env", "match"),
        [
            ({k: v for k, v in ENV.items() if k != "WCL_GUILD_ID"}, "WCL_GUILD_ID"),
            ({**ENV, "WCL_GUILD_ID": "abc"}, "integers"),
            ({**ENV, "WOW_TIMEZONE": "Mars/Base"}, "WOW_TIMEZONE"),
        ],
    )
    def test_invalid(self, env, match):
        with pytest.raises(ConfigError, match=match):
            Settings.from_env(env)


@pytest.fixture
def env(monkeypatch, tmp_path):
    for k, v in {**ENV, "WOW_OUT_DIR": str(tmp_path)}.items():
        monkeypatch.setenv(k, v)


def test_run_success(env, monkeypatch):
    monkeypatch.setattr(main, "run", lambda settings, client: 2)
    assert main.main(["run"]) == 0


def test_throttle_exits_zero(env, monkeypatch, caplog):
    def throttled(settings, client):
        raise Throttled(900)

    monkeypatch.setattr(main, "run", throttled)
    caplog.set_level(logging.INFO)
    assert main.main(["run"]) == 0
    assert "no database points remaining" in caplog.text
    assert "points reset around" in caplog.text


def test_throttle_without_reset_time(env, monkeypatch):
    def throttled(settings, client):
        raise Throttled()

    monkeypatch.setattr(main, "run", throttled)
    assert main.main(["run"]) == 0


def test_real_errors_exit_nonzero(env, monkeypatch, caplog):
    def broken(settings, client):
        raise RuntimeError("boom")

    monkeypatch.setattr(main, "run", broken)
    assert main.main(["run"]) == 1
    assert "csecret" not in caplog.text


def test_missing_config_exits_two(monkeypatch):
    for k in ENV:
        monkeypatch.delenv(k, raising=False)
    assert main.main(["run"]) == 2


def test_command_required():
    with pytest.raises(SystemExit):
        main.main([])


def test_report_code_from_url_or_code():
    assert (
        main.report_code("https://forever.warcraftlogs.com/reports/JmwWqKxHgTYLPfv3#fight=3")
        == "JmwWqKxHgTYLPfv3"
    )
    assert main.report_code("J3jPhtfr6Y8vxRDN") == "J3jPhtfr6Y8vxRDN"


def test_build_command(env, monkeypatch):
    seen = []
    monkeypatch.setattr(main, "build_one", lambda settings, client, code: seen.append(code) or True)
    assert main.main(["build", "https://forever.warcraftlogs.com/reports/ABC123"]) == 0
    assert seen == ["ABC123"]


def test_build_command_no_boss_pulls_exits_one(env, monkeypatch):
    monkeypatch.setattr(main, "build_one", lambda settings, client, code: False)
    assert main.main(["build", "ABC123"]) == 1
