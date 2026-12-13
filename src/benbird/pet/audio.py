"""Sound output: only through headphones unless the user says otherwise."""
from __future__ import annotations

import sys
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QUrl
from PySide6.QtMultimedia import QMediaDevices, QSoundEffect

from benbird.pet.synth import SOUNDS, to_wav
from benbird.store import DEFAULT_DIR

SOUND_DIR = DEFAULT_DIR / "sounds"  # drop bird.wav etc. here to replace the placeholders
MODES = ("headphones", "always", "off")
MODE_LABELS = {"headphones": "只在耳機播放", "always": "一律播放", "off": "靜音"}
VOLUME = 0.6

_FORM_FACTOR_KEY = ("{1DA5D803-D492-4EDD-8C23-E0C0FFEE7F0E}", 0)
_HEADPHONE_FORM_FACTORS = {3, 5}  # Headphones, Headset
_NAME_HINTS = ("headphone", "headset", "earphone", "earbud", "airpods", "buds", "耳機", "耳麥")


def looks_like_headphones(form_factor: int | None, name: str) -> bool:
    if form_factor in _HEADPHONE_FORM_FACTORS:
        return True
    lowered = name.lower()
    return any(hint in lowered for hint in _NAME_HINTS)


def should_play(mode: str, on_headphones: bool) -> bool:
    return mode == "always" or (mode == "headphones" and on_headphones)


def _windows_form_factor() -> int | None:
    if sys.platform != "win32":
        return None
    try:
        import comtypes
        from pycaw.constants import CLSID_MMDeviceEnumerator
        from pycaw.pycaw import EDataFlow, ERole, IMMDeviceEnumerator

        enumerator = comtypes.CoCreateInstance(
            CLSID_MMDeviceEnumerator, IMMDeviceEnumerator, comtypes.CLSCTX_INPROC_SERVER
        )
        device = enumerator.GetDefaultAudioEndpoint(EDataFlow.eRender.value, ERole.eMultimedia.value)
        store = device.OpenPropertyStore(0)
        for index in range(store.GetCount()):
            key = store.GetAt(index)
            if (str(key.fmtid).upper(), key.pid) == _FORM_FACTOR_KEY:
                return int(store.GetValue(key).GetValue())
    except Exception as exc:  # any COM failure just means "unknown device type"
        print(f"讀不到輸出裝置類型：{type(exc).__name__}", file=sys.stderr)
    return None


def on_headphones() -> bool:
    """Checked at play time, so plugging headphones in or out takes effect immediately."""
    name = QMediaDevices.defaultAudioOutput().description()
    return looks_like_headphones(_windows_form_factor(), name)


def _sound_file(name: str) -> Path:
    custom = SOUND_DIR / f"{name}.wav"
    if custom.exists():
        return custom
    generated = SOUND_DIR / "generated" / f"{name}.wav"
    if not generated.exists():
        generated.parent.mkdir(parents=True, exist_ok=True)
        partial = generated.with_suffix(".tmp")
        partial.write_bytes(to_wav(SOUNDS[name]()))
        partial.replace(generated)  # never leave a half-written file to be played
    return generated


def prepare_sounds() -> None:
    """Synthesising the bell takes a few seconds, so do it off the UI thread at startup."""
    def work() -> None:
        for name in SOUNDS:
            try:
                _sound_file(name)
            except OSError as exc:
                print(f"無法準備聲音 {name}：{exc}", file=sys.stderr)

    threading.Thread(target=work, daemon=True).start()


class SoundPlayer(QObject):
    def __init__(self, mode: str) -> None:
        super().__init__()
        self.mode = mode if mode in MODES else "headphones"
        self._effects: dict[str, QSoundEffect] = {}

    def play(self, name: str, loops: int = 1) -> bool:
        """Returns whether a sound was actually started."""
        if self.mode == "off" or not should_play(self.mode, on_headphones()):
            return False
        try:
            effect = self._effects.get(name)
            if effect is None:
                effect = QSoundEffect(self)
                effect.setSource(QUrl.fromLocalFile(str(_sound_file(name))))
                effect.setVolume(VOLUME)
                self._effects[name] = effect
            effect.setLoopCount(loops)
            effect.play()
            return True
        except OSError as exc:
            print(f"無法播放聲音：{exc}", file=sys.stderr)
            return False

    def warm_up(self) -> None:
        """The first device check loads COM wrappers and is slow; pay that cost at startup."""
        if self.mode != "off":
            on_headphones()

    def stop(self) -> None:
        for effect in self._effects.values():
            effect.stop()
