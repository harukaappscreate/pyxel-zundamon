"""Builds the part that finds the waves.

Usage: python solver/build.py            (needs clang with wasm-ld, and numpy)
- docs/solver.wasm: solver.c for the browser
- docs/waves.bin: what a breath sound of Pyxel looks like to the ear, and other fixed numbers
The tests use solver.c as a library of this computer instead (native() below, needs cc).

SPDX-License-Identifier: MIT
"""

import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from zundamon import mml  # noqa: E402  (its fades and breath sounds must be the same here)

BANDS = 42                   # bands of the ear, as in solver.c
STEP = 7                     # clocks between two points of a modelled wave
GAINS_DB = (-14, -10, -7, -4.5, -2.5, -1, 0, 1, 2.5, 4, 6)
TRIANGLE = np.array([*range(8, 16), *range(15, 7, -1), *range(7, -1, -1), *range(8)]) / 7.5 - 1


def erb(freq):
    return 21.4 * np.log10(1 + np.asarray(freq, float) * 0.00437)


FIRST_BAND, BAND_STEP = float(erb(180)), 0.7


def _ear(freq):
    """How strongly the ear hears a pitch (A-weighting)."""
    f2 = np.maximum(np.asarray(freq, float), 20) ** 2
    a = 12194**2 * f2**2 / ((f2 + 20.6**2) * np.sqrt((f2 + 107.7**2) * (f2 + 737.9**2)) * (f2 + 12194**2))
    return a**2 * 1.585


def _rolloff(freq):
    """What Pyxel's output loses at high tones (measured)."""
    loss = np.interp(freq, [0, 2100, 4500, 6900, 8100, 8700, 9300, 11000], [0, -0.8, -2, -3.4, -4.2, -5.4, -6.5, -12])
    return 10 ** (loss / 20)


def divisors():
    """Clocks for each of the 32 steps of a wave: the pitches Pyxel can make, thinned out among the low ones."""
    values = np.unique(np.round(mml.CLOCK / 32 / np.geomspace(180, 9400, 110)).astype(int))
    return values[values >= 6]


def _breath():
    """The bands of the ear that each breath sound fills."""
    rng = np.random.default_rng(0)
    rate, size = mml.CLOCK / STEP, 1 << 14
    freqs = np.arange(size // 2 + 1) * rate / size
    keep = (freqs > 60) & (freqs < 11_000)
    centres = FIRST_BAND + BAND_STEP * np.arange(BANDS)
    bands = np.exp(-0.5 * ((erb(freqs[keep]) - centres[:, None]) / 0.5) ** 2) * _ear(freqs[keep])
    window = np.hanning(size)
    keys, rows = [], []
    multiples = [round(mml.CLOCK / 400 / 32 / k) for k in range(1, 13)]
    for number, spread in enumerate(mml.SPREADS):
        for divisor in np.unique(np.concatenate([divisors(), multiples])):
            if divisor > 140:
                continue
            steps = np.maximum(np.round(divisor / (1 + spread * rng.uniform(-1, 1, 160))), 4)
            wave = TRIANGLE[np.cumsum(np.repeat(STEP / steps, mml.HISS * mml.TICK // STEP)).astype(int) % 32]
            parts = np.lib.stride_tricks.sliding_window_view(wave, size)[::size // 2] * window
            power = (np.abs(np.fft.rfft(parts, axis=1)) ** 2).mean(0) * 2 / size**2 / (window**2).mean()
            rows.append(bands @ (power[keep] * _rolloff(freqs[keep]) ** 2))
            keys.append((divisor, -1 - number))
    return np.array(keys), np.array(rows)


def tables():
    """(whole numbers, numbers, breath sounds) in the order that setup() in solver.c reads them."""
    keys, rows = _breath()
    low = divisors()
    whole = np.array([len(keys), *keys.ravel(), len(low), *low], "<i4")
    numbers = [FIRST_BAND, BAND_STEP, len(GAINS_DB), *(10 ** (gain / 20) for gain in GAINS_DB)]
    for shape in mml.SHAPES[1:]:
        numbers += [len(shape)] + [value for time, level in shape for value in (time, level / 127)]
    return whole, np.array(numbers, "<f4"), rows.astype("<f4")


def native(folder):
    """solver.c as a function for this computer, with the same arguments as solver.js."""
    import ctypes

    path = Path(folder) / "solver.so"
    subprocess.check_call(["cc", "-O3", "-ffast-math", "-shared", "-fPIC", "-w", str(HERE / "solver.c"), "-o", str(path)])
    library = ctypes.CDLL(str(path))

    def view(name, kind, shape):
        get = getattr(library, name)
        get.restype = ctypes.POINTER(kind)
        return np.ctypeslib.as_array(get(), shape)

    whole, numbers, rows = tables()
    view("noise_in", ctypes.c_float, rows.shape)[:] = rows
    view("ints_in", ctypes.c_int, whole.shape)[:] = whole
    view("floats_in", ctypes.c_float, numbers.shape)[:] = numbers
    library.setup()
    library.sentence.argtypes = [ctypes.c_int, ctypes.c_float]

    def solve(colour, breath, voiced, pitch, frame_ms, channels):
        library.set_preset(channels)
        for name, rows in (("colour_in", colour), ("breath_in", breath), ("voiced_in", voiced), ("pitch_in", pitch)):
            view(name, ctypes.c_float, rows.shape)[:] = rows
        count = library.sentence(len(colour), frame_ms)
        return (view("ticks_out", ctypes.c_int, (count,)).tolist(), view("keys_out", ctypes.c_int, (count, 8)).tolist(),
                view("volumes_out", ctypes.c_float, (count, 4)).tolist())

    return solve


def main():
    subprocess.check_call([
        "clang", "--target=wasm32", "-O3", "-ffast-math", "-msimd128", "-mbulk-memory", "-nostdlib", "-fvisibility=hidden",
        "-w", "-Wl,--no-entry", "-Wl,--strip-all", "-Wl,-z,stack-size=1048576",
        str(HERE / "solver.c"), "-o", str(ROOT / "docs" / "solver.wasm")])
    whole, numbers, rows = tables()
    sizes = np.array([whole.size, numbers.size, rows.size], "<i4")
    (ROOT / "docs" / "waves.bin").write_bytes(b"".join(part.tobytes() for part in (sizes, whole, numbers, rows)))
    print("docs/solver.wasm and docs/waves.bin are up to date")


if __name__ == "__main__":
    main()
