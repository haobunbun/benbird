"""User settings live in ~/.benbird/config.toml, outside the repo, because feed URLs are secrets."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

from benbird.store import DEFAULT_DIR

CONFIG_NAME = "config.toml"
STAGES = ("auto", "chick", "juvenile", "adult")

TEMPLATE = """\
# 貼上行事曆的私人 iCal 網址（Google 日曆「NTU COOL 作業」或 NTU COOL 的行事曆訂閱）。
# 這些網址等同鑰匙，不要分享。
ics_urls = [
  # "https://calendar.google.com/calendar/ical/.../basic.ics",
]

# 成長階段：auto 會照安裝天數長大（每 30 天一階段）；想預覽可改成 chick、juvenile、adult。
stage = "auto"
"""


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    ics_urls: tuple[str, ...]
    stage: str = "auto"


def load_config(directory: Path = DEFAULT_DIR) -> Config:
    path = directory / CONFIG_NAME
    if not path.exists():
        directory.mkdir(parents=True, exist_ok=True)
        path.write_text(TEMPLATE, encoding="utf-8")
        raise ConfigError(f"已建立設定檔，請打開它貼上行事曆網址：{path}")
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"設定檔格式錯誤（{path}）：{exc}") from exc
    urls = raw.get("ics_urls", [])
    if not isinstance(urls, list) or not all(isinstance(u, str) for u in urls):
        raise ConfigError("ics_urls 必須是字串清單")
    if not urls:
        raise ConfigError(f"還沒有貼上行事曆網址：{path}")
    return Config(ics_urls=tuple(urls), stage=read_stage(raw))


def read_stage(raw: dict) -> str:
    stage = raw.get("stage", "auto")
    if stage not in STAGES:
        raise ConfigError(f"stage 必須是 {', '.join(STAGES)} 其中之一")
    return stage


def load_stage_override(directory: Path = DEFAULT_DIR) -> str:
    """Readable even before any calendar URL is set."""
    try:
        return read_stage(tomllib.loads((directory / CONFIG_NAME).read_text(encoding="utf-8")))
    except (OSError, tomllib.TOMLDecodeError, ConfigError):
        return "auto"
