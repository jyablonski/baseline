"""Settings from the environment. Empty values fall back to the defaults, so a
copied `.env.example` with blank lines behaves like unset."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DEFAULT_HOST = "forever.warcraftlogs.com"
DEFAULT_PUBLIC_URL = "https://wow.jyablonski.dev"
DEFAULT_TIMEZONE = "America/New_York"


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Settings:
    client_id: str
    # repr=False: a logged or raised Settings must never show these.
    client_secret: str = field(repr=False)
    guild_id: int
    out_dir: Path
    host: str = DEFAULT_HOST
    settle_minutes: int = 60
    public_url: str = DEFAULT_PUBLIC_URL
    discord_webhook_url: str = field(default="", repr=False)
    timezone: ZoneInfo = field(default_factory=lambda: ZoneInfo(DEFAULT_TIMEZONE))

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> Settings:
        def get(name: str, default: str = "") -> str:
            return (env.get(name) or "").strip() or default

        missing = [
            n
            for n in ("WCL_CLIENT_ID", "WCL_CLIENT_SECRET", "WCL_GUILD_ID", "WOW_OUT_DIR")
            if not get(n)
        ]
        if missing:
            raise ConfigError(f"missing required settings: {', '.join(missing)}")
        try:
            guild_id = int(get("WCL_GUILD_ID"))
            settle = int(get("WOW_SETTLE_MINUTES", "60"))
        except ValueError as exc:
            raise ConfigError(
                f"WCL_GUILD_ID and WOW_SETTLE_MINUTES must be integers: {exc}"
            ) from None
        tz_name = get("WOW_TIMEZONE", DEFAULT_TIMEZONE)
        try:
            tz = ZoneInfo(tz_name)
        except ZoneInfoNotFoundError, ValueError:
            raise ConfigError(f"unknown WOW_TIMEZONE: {tz_name}") from None
        return cls(
            client_id=get("WCL_CLIENT_ID"),
            client_secret=get("WCL_CLIENT_SECRET"),
            guild_id=guild_id,
            out_dir=Path(get("WOW_OUT_DIR")),
            host=get("WCL_HOST", DEFAULT_HOST),
            settle_minutes=settle,
            public_url=get("WOW_PUBLIC_URL", DEFAULT_PUBLIC_URL).rstrip("/"),
            discord_webhook_url=get("DISCORD_WEBHOOK_URL"),
            timezone=tz,
        )
