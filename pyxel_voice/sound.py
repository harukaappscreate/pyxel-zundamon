"""The parts of the MML, and writing a WAV. Used by English and Japanese.

SPDX-License-Identifier: MIT
How the sound is made (four triangle waves, @1@0 to start the wave from its beginning, Y for the
pitch) and save_wav come from mml-voice (Copyright (c) 2026 yusei-games, MIT).
"""

import array
import math
import os
import tempfile
import wave

CHANNELS = 4

# The clock inside Pyxel's sound engine
CLOCK_RATE = 1_789_773
WHOLE_TICKS = 192
# One tick is about 0.03 ms, fine enough for the periods of a voice
TEMPO = 40_000
CLOCKS_PER_TICK = round(CLOCK_RATE * 60 / (TEMPO * 48))
TICKS_PER_MS = CLOCK_RATE / 1000 / CLOCKS_PER_TICK
# A tempo exactly ten times slower, used only for long silences
SLOW_TEMPO = 3_995
SLOW_RATIO = 10

# The MML always says C in O3. Y (cents) sets the real pitch
BASE_NOTE = 48
HEADER = f"T{TEMPO}Q100O3L6"
# As long as L6: the number after C can be left out
SHORT_TICKS = WHOLE_TICKS // 6

_SIZES = (192, 96, 64, 48, 32, 24, 16, 12, 8, 6, 4, 3, 2, 1)


def midi_to_freq(note):
    return 440.0 * 2 ** ((note - 69) / 12)


_BASE_FREQ = midi_to_freq(BASE_NOTE)


def cents(freq):
    return round(1200 * math.log2(freq / _BASE_FREQ))


def to_ticks(ms):
    return max(1, round(ms * TICKS_PER_MS))


def _short_lengths():
    """The lengths that need at most a dot and one "&". Example: 144 -> "2." """
    single = {}
    for size in _SIZES:
        single[size] = str(WHOLE_TICKS // size)
        if size % 2 == 0:
            single.setdefault(size + size // 2, f"{WHOLE_TICKS // size}.")
    table = dict(single)
    for a, first in single.items():
        for b, second in single.items():
            text = f"{first}&{second}"
            if len(text) < len(table.get(a + b, text + "x")):
                table[a + b] = text
    return table


_SHORT = _short_lengths()


def length(ticks):
    """Turns ticks into an MML length. Example: 25 -> "8&192" """
    if ticks in _SHORT:
        return _SHORT[ticks]
    parts = []
    while ticks not in _SHORT:
        size = next(size for size in _SIZES if size <= ticks)
        parts.append(str(WHOLE_TICKS // size))
        ticks -= size
        if ticks == 0:
            return "&".join(parts)
    return "&".join(parts + [_SHORT[ticks]])


def easy_period(ticks):
    """Moves the length of one period of the voice to one that is short to write (at most 2 ticks, 0.06 ms)."""
    ticks = round(ticks)
    for offset in (0, 1, -1, 2, -2):
        if ticks + offset in _SHORT:
            return ticks + offset
    return ticks


class Tracks:
    """Collects the MML of four channels and keeps them equally long."""

    def __init__(self):
        self._parts = [[HEADER] for _ in range(CHANNELS)]
        self._rests = [0] * CHANNELS

    def add(self, codes, ticks):
        """codes holds the MML of each channel. A channel with None is silent for that time."""
        for channel in range(CHANNELS):
            code = codes[channel] if channel < len(codes) else None
            if code:
                self._flush(channel)
                self._parts[channel].append(code)
            else:
                self._rests[channel] += ticks

    def control(self, channel, code):
        """Adds a command that makes no sound."""
        self._flush(channel)
        self._parts[channel].append(code)

    def rest(self, ms):
        self.add([], to_ticks(ms))

    def _flush(self, channel):
        ticks, self._rests[channel] = self._rests[channel], 0
        if not ticks:
            return
        code = ""
        if ticks >= 1000:
            slow, ticks = divmod(ticks, SLOW_RATIO)
            code = f"T{SLOW_TEMPO}R{length(slow)}T{TEMPO}"
        if ticks:
            code += f"R{length(ticks)}"
        self._parts[channel].append(code)

    def finish(self):
        """Returns the MML so far and begins the next part."""
        for channel in range(CHANNELS):
            self._flush(channel)
        mml = ["".join(parts) for parts in self._parts]
        self._parts = [[HEADER] for _ in range(CHANNELS)]
        return mml


def join_mml(pieces):
    """Joins the parts into four pieces of MML that play without a break."""
    return [
        HEADER + "".join(piece[channel].removeprefix(HEADER) for piece in pieces)
        for channel in range(CHANNELS)
    ]


def make_sounds(tracks):
    import pyxel

    sounds = []
    for code in tracks:
        sound = pyxel.Sound()
        sound.mml(code)
        sounds.append(sound)
    return sounds


def save_wav(tracks, path):
    """Lets Pyxel play the four pieces, mixes them into a WAV and returns the length in seconds."""
    sounds = make_sounds(tracks)
    seconds = max(sound.total_sec() for sound in sounds)
    mixed = None
    with tempfile.TemporaryDirectory() as folder:
        part = os.path.join(folder, "part.wav")
        for sound in sounds:
            sound.save(part, seconds)
            with wave.open(part) as f:
                params = f.getparams()
                data = array.array("h", f.readframes(f.getnframes()))
            mixed = data if mixed is None else [a + b for a, b in zip(mixed, data)]
    mixed = array.array("h", (max(-32768, min(32767, v)) for v in mixed))
    with wave.open(os.path.abspath(path), "wb") as f:
        f.setparams(params)
        f.writeframes(mixed.tobytes())
    return seconds
