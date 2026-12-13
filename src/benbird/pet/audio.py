"""Sound output: only through headphones unless the user says otherwise."""
from __future__ import annotations

import sys
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaDevices, QMediaPlayer, QSoundEffect

from benbird.pet.synth import SOUNDS, to_wav
from benbird.store import DEFAULT_DIR

SOUND_DIR = DEFAULT_DIR / "sounds"  # drop bird.wav etc. here to replace the placeholders
MODES = ("headphones", "always", "off")
MODE_LABELS = {"headphones": "只在耳機播放", "always": "一律播放", "off": "靜音"}
VOLUME = 0.6
CUSTOM_BELL_MAX_SECONDS = 30  # a whole song is too long for a reminder
BELL_FILE_FILTER = "聲音檔 (*.mp3 *.wav *.m4a *.aac *.ogg *.flac)"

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
    def __init__(self, mode: str, bell_file: str = "") -> None:
        super().__init__()
        self.mode = mode if mode in MODES else "headphones"
        self.bell_file = bell_file
        self._effects: dict[str, QSoundEffect] = {}
        self._player: QMediaPlayer | None = None
        self._cutoff = QTimer(self, singleShot=True)
        self._cutoff.timeout.connect(self._stop_player)

    def play_bell(self) -> bool:
        """One bell stroke, or the user's own file (started once, not restarted on every strike)."""
        if not self.bell_file or not Path(self.bell_file).is_file():
            return self.play("bell")
        if self.mode == "off" or not should_play(self.mode, on_headphones()):
            return False
        if self._player is None:
            self._player = QMediaPlayer(self)
            output = QAudioOutput(self)
            output.setVolume(VOLUME)
            self._player.setAudioOutput(output)
            self._player.errorOccurred.connect(
                lambda _error, text: print(f"無法播放自選鐘聲：{text}", file=sys.stderr)
            )
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            return True
        self._player.setSource(QUrl.fromLocalFile(self.bell_file))
        self._player.play()
        self._cutoff.start(CUSTOM_BELL_MAX_SECONDS * 1000)
        return True

    def _stop_player(self) -> None:
        self._cutoff.stop()
        if self._player is not None:
            self._player.stop()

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
        self._stop_player()
