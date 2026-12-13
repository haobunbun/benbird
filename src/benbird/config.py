"""User settings live in ~/.benbird/config.toml, outside the repo, because feed URLs are secrets."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

from benbird.store import DEFAULT_DIR

CONFIG_NAME = "config.toml"
STAGES = ("auto", "chick", "juvenile", "adult")

TEMPLATE = """\
# 這些網址等同鑰匙，不要分享。

# 1. NTU COOL：行事曆頁右側最下面的「行事曆摘要」網址（免費，大家都能用）。
ntu_cool_url = ""

# 2. 如果你有付費的 Claude Duet 或 Meta Muse，並請它把作業整理到一本專用的 Google 日曆，
#    把那本日曆的「私人網址（iCal 格式）」貼在這裡。
#    有填這一項時，作業改由它提供，上面的 NTU COOL 網址會被略過，避免同一份作業出現兩次。
agent_calendar_url = ""

# 3. 你自己的待辦：其他 Google 日曆的「私人網址（iCal 格式）」，可以放很多條。
#    事件標題寫成「[分類] 事情」會分好類，例如「[社團] 交企劃書」。
extra_calendar_urls = [
]

# 成長階段：auto 會照安裝天數長大（每 30 天一階段）；想預覽可改成 chick、juvenile、adult。
stage = "auto"
"""


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    ntu_cool_url: str = ""
    agent_calendar_url: str = ""
    extra_calendar_urls: tuple[str, ...] = ()
    stage: str = "auto"

    @property
    def assignment_source(self) -> str:
        """Which feed supplies coursework: the paid agent's calendar wins over NTU COOL."""
        if self.agent_calendar_url:
            return "agent"
        return "ntu_cool" if self.ntu_cool_url else "none"

    @property
    def ics_urls(self) -> tuple[str, ...]:
        primary = self.agent_calendar_url or self.ntu_cool_url
        ordered = [u for u in (primary, *self.extra_calendar_urls) if u]
        return tuple(dict.fromkeys(ordered))  # drop repeats, keep order


def _text(raw: dict, key: str) -> str:
    value = raw.get(key, "")
    if not isinstance(value, str):
        raise ConfigError(f"{key} 必須是一段文字")
    return value.strip()


def _texts(raw: dict, key: str) -> tuple[str, ...]:
    value = raw.get(key, [])
    if not isinstance(value, list) or not all(isinstance(u, str) for u in value):
        raise ConfigError(f"{key} 必須是字串清單")
    return tuple(u.strip() for u in value if u.strip())


def read_stage(raw: dict) -> str:
    stage = raw.get("stage", "auto")
    if stage not in STAGES:
        raise ConfigError(f"stage 必須是 {', '.join(STAGES)} 其中之一")
    return stage


def parse_config(raw: dict) -> Config:
    # `ics_urls` is the old single list; treat its entries as extra calendars.
    extras = (*_texts(raw, "extra_calendar_urls"), *_texts(raw, "ics_urls"))
    return Config(
        ntu_cool_url=_text(raw, "ntu_cool_url"),
        agent_calendar_url=_text(raw, "agent_calendar_url"),
        extra_calendar_urls=extras,
        stage=read_stage(raw),
    )


def load_config(directory: Path = DEFAULT_DIR) -> Config:
    path = directory / CONFIG_NAME
    if not path.exists():
        directory.mkdir(parents=True, exist_ok=True)
        path.write_text(TEMPLATE, encoding="utf-8")
        raise ConfigError(f"已建立設定檔，請打開它貼上行事曆網址：{path}")
    try:
        config = parse_config(tomllib.loads(path.read_text(encoding="utf-8")))
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"設定檔格式錯誤（{path}）：{exc}") from exc
    if not config.ics_urls:
        raise ConfigError(f"還沒有貼上行事曆網址：{path}")
    return config


def load_stage_override(directory: Path = DEFAULT_DIR) -> str:
    """Readable even before any calendar URL is set."""
    try:
        return read_stage(tomllib.loads((directory / CONFIG_NAME).read_text(encoding="utf-8")))
    except (OSError, tomllib.TOMLDecodeError, ConfigError):
        return "auto"
