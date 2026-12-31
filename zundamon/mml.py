"""Writes the waves of a sentence as MML.

SPDX-License-Identifier: MIT
How the sound is made (triangle waves, @1@0 to start the wave from its beginning, Y for the pitch)
comes from mml-voice (Copyright (c) 2026 yusei-games, MIT).
"""

import math
import random

from pyxel_voice.sound import length

CLOCK = 1_789_773
# At this tempo one tick is 28 clocks (0.016 ms), fine enough for the periods of a high voice
TEMPO = 80_000
TICK = 28
TICKS_PER_MS = CLOCK / 1000 / TICK
# Exactly ten times slower, for long silences
SLOW_TEMPO, SLOW = 8_000, 10
HEADER = f"T{TEMPO}Q100O3L6"
BASE_FREQ = 440 * 2 ** ((48 - 69) / 12)
QUIET = 99                   # the kind of a wave that is not heard

# How a wave may fade within one period of the voice: (ms, level). 0 is steady
_POINTS = (0, 0.5, 1, 2, 3.5, 6)
SHAPES = [None] + [
    [(point, 127 * math.exp(-math.pi * width * point / 1000)) for point in _POINTS]
    for width in (60, 130, 260, 500, 900)
] + [[(0, 20), (0.9, 127), (2.2, 20), (5, 0)], [(0, 0), (1.5, 127), (3.5, 10), (6, 0)]] + [
    # Shorter ones, only for waves from 1800 Hz: they make the voice clearer. solver.c counts on their places (8 to 10)
    [(point, 127 * math.exp(-math.pi * 1600 * point / 1000)) for point in (0, 0.2, 0.45, 0.9, 1.8, 3.5)],
    [(point, 127 * math.exp(-math.pi * 2600 * point / 1000)) for point in (0, 0.15, 0.3, 0.65, 1.3, 2.5)],
    [(0, 127), (0.3, 35), (0.8, 0)],
]
# A breath sound is a wave whose pitch jumps every millisecond by up to this share
SPREADS = (0.1, 0.3)
HISS = round(TICKS_PER_MS)
# A note of one tick, so high that every step of its wave lasts one clock. Nobody hears it, but Pyxel finishes the
# step that is under way before the next note begins. With this note, the next wave starts exactly at its beginning
TINY = "Y10500C192"


def _shape(slot):
    points = SHAPES[slot]
    code = [str(round(points[0][1]))]
    for (begin, _), (end, level) in zip(points, points[1:]):
        code += [str(round((end - begin) * TICKS_PER_MS)), str(round(level))]
    return f"@ENV{slot}{{{','.join(code)}}}"


def _cents(divisor):
    """Y for a wave whose 32 steps last this many clocks each."""
    return round(1200 * math.log2(CLOCK / 32 / divisor / BASE_FREQ))


def rest(ticks):
    if ticks < 2000:
        return f"R{length(ticks)}" if ticks else ""
    slow, ticks = divmod(ticks, SLOW)
    return f"T{SLOW_TEMPO}R{length(slow)}T{TEMPO}" + (f"R{length(ticks)}" if ticks else "")


def _notes(notes, volume, wave_next):
    """The notes of a copied click, see burst.py: (ticks, cents, volume 0 to 127).

    Returns the silence before the first one that sounds, the MML, the silence after the last and its volume.
    """
    code = []
    silence = before = loud = 0
    for number, (count, cents, level) in enumerate(notes):
        now = round(level * volume)
        if not now:
            silence += count
            continue
        if not code:
            before, silence = silence, 0
        code.append(rest(silence))
        if now != loud:
            code.append(f"V{now}")
        # After a silence the wave starts at its beginning, before a wave of the voice comes the tiny note
        start = "@1@0" if silence or not loud else ""
        tiny = wave_next and number == len(notes) - 1 and count > 1
        code.append(f"{start}Y{cents}C{length(count - tiny)}" + (TINY if tiny else ""))
        silence, loud = 0, now
    return before, "".join(code), silence, loud


def write(ticks, keys, volumes, volume=1.0, seed=1, clicks=None, channels=4):
    """Returns the MML of one to four channels.

    ticks: length of each period. keys: for each period and wave its divisor and its kind
    (0 and up: a shape, -1 and -2: breath). volumes: 0 to 1
    clicks: notes that replace some periods, {first period: (first period after them, four lists of notes)}
    """
    clicks = clicks or {}
    # A fixed seed: the same sentence always gives the same sound
    rng = random.Random(seed)
    tracks = []
    for channel in range(channels):
        code = [HEADER]
        silence = 0
        shape = 0
        known = set()
        loud = None
        skip = 0
        for index, (count, key, level) in enumerate(zip(ticks, keys, volumes)):
            if index < skip:
                continue
            if index in clicks:
                skip, waves = clicks[index]
                wave_next = skip < len(keys) and 0 <= keys[skip][2 * channel + 1] != QUIET
                before, text, after, last = _notes(waves[channel], volume, wave_next)
                if last:
                    code.append(rest(silence + before) + ("@ENV0" if shape else "") + text)
                    silence, shape, loud = after, 0, last
                else:
                    silence += after
                continue
            divisor, kind = key[2 * channel], key[2 * channel + 1]
            now = 0 if kind == QUIET else round(127 * level[channel] * volume)
            if not now:
                silence += count
                continue
            code.append(rest(silence))
            silence = 0
            wanted = max(kind, 0)
            if wanted != shape:
                code.append(f"@ENV{wanted}" if not wanted or wanted in known else _shape(wanted))
                known.add(wanted)
                shape = wanted
            if now != loud:
                code.append(f"V{now}")
                loud = now
            if kind >= 0:
                code.append(f"@1@0Y{_cents(divisor)}C{length(count - 1)}{TINY}")
                continue
            # Breath needs the tiny note only before a wave
            following = index + 1 < len(keys) and 0 <= keys[index + 1][2 * channel + 1] != QUIET
            count -= following
            while count > 0:
                step = HISS if count >= HISS * 1.5 else count
                jump = 1 + SPREADS[-1 - kind] * rng.uniform(-1, 1)
                code.append(f"Y{_cents(max(4, divisor / jump))}C{length(step)}")
                count -= step
            if following:
                code.append(TINY)
        # All of them stay equally long, and what follows starts without a shape
        code.append(rest(silence))
        if shape:
            code.append("@ENV0")
        tracks.append("".join(code))
    return tracks


def join(pieces):
    """Joins the parts into one piece of MML for each channel. They play without a break."""
    return [HEADER + "".join(code.removeprefix(HEADER) for code in codes) for codes in zip(*pieces, strict=True)]
