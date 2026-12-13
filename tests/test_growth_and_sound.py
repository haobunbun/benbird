import wave
from datetime import date
from io import BytesIO

import pytest

from benbird.pet.growth import Stage, days_together, resolve_stage, stage_for
from benbird.pet.state import PetState, load_state, save_state
from benbird.pet.synth import PEAK, RATE, SOUNDS, to_wav

START = date(2026, 12, 13)


@pytest.mark.parametrize(
    ("today", "stage"),
    [(date(2026, 12, 13), Stage.CHICK), (date(2027, 1, 11), Stage.CHICK), (date(2027, 1, 12), Stage.JUVENILE),
     (date(2027, 2, 10), Stage.JUVENILE), (date(2027, 2, 11), Stage.ADULT), (date(2026, 12, 1), Stage.CHICK)],
)
def test_stage_for(today, stage):
    assert stage_for(START, today) is stage


def test_days_and_override():
    assert days_together(START, START) == 1
    assert days_together(START, date(2026, 12, 20)) == 8
    assert resolve_stage("adult", START, START) is Stage.ADULT
    assert resolve_stage("auto", START, START) is Stage.CHICK


def test_state_roundtrip_and_first_run(tmp_path):
    assert load_state(START, tmp_path) == PetState(first_seen=START)
    state = PetState(first_seen=START, sound_mode="always", bell_file="C:/music/song.mp3", shown={"a": 2}, done=("x", "y"))
    save_state(state, tmp_path)
    assert load_state(date(2027, 3, 1), tmp_path) == state


@pytest.mark.parametrize("name", sorted(SOUNDS))
def test_sounds_are_valid_wav(name):
    data = to_wav(SOUNDS[name]())
    with wave.open(BytesIO(data)) as wav:
        assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (1, 2, RATE)
        frames = wav.readframes(wav.getnframes())
    assert 0.2 * RATE * 2 < len(frames) < 4 * RATE * 2
    peak = max(abs(int.from_bytes(frames[i:i + 2], "little", signed=True)) for i in range(0, len(frames), 2))
    assert peak <= PEAK * 32767 + 1
