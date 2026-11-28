"""Generate the noise loops in src/sounds/. Needs numpy; Anki never runs this.

    python3 tools/make_sounds.py

Every loop wraps around exactly, so there is no click where it repeats.
"""

import os
import wave

import numpy as np

RATE = 22050
HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "..", "src", "sounds")
rng = np.random.default_rng(7)


def db(value):
    return 10 ** (value / 20)


def write(name, signal):
    assert np.abs(signal).max() <= 1, name
    path = os.path.join(OUT_DIR, name + ".wav")
    with wave.open(path, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes((signal * 32767).astype("<i2").tobytes())
    print(path)


def noise(slope, rms_db, seconds=30):
    """slope is the amplitude falloff: 0 white, 0.5 pink, 1 brown."""
    n = seconds * RATE
    freqs = np.fft.rfftfreq(n, 1 / RATE)
    shape = np.zeros_like(freqs)
    audible = freqs >= 20
    shape[audible] = freqs[audible] ** -slope
    spectrum = rng.standard_normal(len(freqs)) + 1j * rng.standard_normal(len(freqs))
    signal = np.fft.irfft(spectrum * shape, n)
    signal *= db(rms_db) / np.sqrt(np.mean(signal**2))
    return np.clip(signal, -0.98, 0.98)


if __name__ == "__main__":
    os.makedirs(OUT_DIR, exist_ok=True)
    write("brown", noise(1.0, -17))
    write("pink", noise(0.5, -20))
    write("white", noise(0.0, -25))
