"""Placeholder sounds synthesised with the standard library, returned as WAV bytes."""
from __future__ import annotations

import io
import math
import struct
import wave

RATE = 22050
PEAK = 0.55


def _tone(f_start: float, f_end: float, seconds: float, harmonic: float = 0.3, tremolo: float = 0.0) -> list[float]:
    count = int(RATE * seconds)
    samples, phase = [], 0.0
    for i in range(count):
        t = i / count
        phase += 2 * math.pi * (f_start + (f_end - f_start) * t) / RATE
        envelope = math.sin(math.pi * t) ** 2
        if tremolo:
            envelope *= 1 - tremolo * (0.5 + 0.5 * math.sin(2 * math.pi * 28 * i / RATE))
        samples.append(envelope * (math.sin(phase) + harmonic * math.sin(2 * phase)) / (1 + harmonic))
    return samples


def _silence(seconds: float) -> list[float]:
    return [0.0] * int(RATE * seconds)


def chick_call() -> list[float]:
    peep = _tone(2300, 3000, 0.09, harmonic=0.15)
    return peep + _silence(0.07) + peep + _silence(0.07) + peep


def juvenile_call() -> list[float]:
    croak = _tone(540, 450, 0.22, harmonic=0.5, tremolo=0.6)
    return croak + _silence(0.3) + croak


def adult_call() -> list[float]:
    hoot = _tone(370, 310, 0.3)  # the night heron's low, spaced "whoop"
    return hoot + _silence(0.45) + hoot


def bell_toll() -> list[float]:
    partials = ((1.0, 1.0, 1.6), (2.0, 0.6, 2.2), (2.76, 0.45, 3.0), (4.07, 0.25, 4.5), (5.4, 0.15, 6.0))
    base, seconds = 196.0, 2.6
    total = sum(weight for _, weight, _ in partials)
    out = []
    for i in range(int(RATE * seconds)):
        t = i / RATE
        attack = min(t / 0.004, 1.0)
        value = sum(w * math.exp(-d * t) * math.sin(2 * math.pi * base * r * t) for r, w, d in partials)
        out.append(attack * value / total)
    return out


def to_wav(samples: list[float]) -> bytes:
    loudest = max((abs(s) for s in samples), default=0.0) or 1.0
    frames = b"".join(struct.pack("<h", int(s / loudest * PEAK * 32767)) for s in samples)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(frames)
    return buffer.getvalue()


SOUNDS = {"chick": chick_call, "juvenile": juvenile_call, "adult": adult_call, "bell": bell_toll}
