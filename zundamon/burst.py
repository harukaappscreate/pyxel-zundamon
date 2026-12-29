"""The click of t, k, p, ch and ts, as short notes that copy a real one.

SPDX-License-Identifier: MIT (this file; the notes themselves, docs/voice/bursts.bin, have their own terms)

The solver makes breath from four waves that tremble around the same pitch. For s, sh and h that is fine, but a click
lasts only 5 to 40 ms, and there it sounds like a chord: a second start of the sound, an echo. So the click is not
left to the solver. Each kind of click has a copy made of notes of 0.4 to 2 ms, and the voice waits until it is over.
"""

import json
from dataclasses import dataclass

import numpy as np

from . import mml

BEFORE_MS = 2                # a copy begins this long before its click
HUSH_MS = 7                  # so long before the copy there is silence: the solver begins a click too early
SHORTEST_MS = 6              # a shorter click lies inside the voice already
LONGEST_MS = 40              # of a longer sound only the beginning is copied, the solver goes on
LOUDER, SOFTER = 2.5, 0.25   # how far the strength of a copy may be changed
EDGE = 0.06                  # a click begins where its power is this share of the strongest


@dataclass(frozen=True)
class Copy:
    """All in ticks. length: how long the solver's own click was in the same recording, click and voice: where the real
    one begins and where the voice does, both from the beginning of the solver's. strength: that of the solver's
    waves: for each channel [(ticks, cents, volume)]"""

    length: int
    click: int
    voice: int
    strength: float
    waves: tuple


class Bursts:
    """bursts.bin: the length of a list, the list, and the notes (ticks, cents, volume)."""

    def __init__(self, data):
        size = int.from_bytes(data[:4], "little")
        notes = np.frombuffer(data, "<i2", offset=4 + size).reshape(-1, 3).tolist()
        self.copies = {}
        for consonant, vowel, span, click, voice, strength, starts in json.loads(data[4:4 + size]):
            waves = tuple(notes[begin:end] for begin, end in zip(starts, starts[1:]))
            self.copies.setdefault((consonant, vowel), []).append(Copy(span, click, voice, strength, waves))

    def find(self, consonant, vowel, span):
        """The copy whose length is nearest, if one is near enough."""
        copies = self.copies.get((consonant, vowel))
        if not copies:
            return None
        copy = min(copies, key=lambda each: abs(each.length - span))
        near = max(6 * mml.TICKS_PER_MS, 0.35 * span)
        return copy if abs(copy.length - span) <= near else None


def click(starts, ticks, keys, volumes, first, last):
    """The click that the solver made between two moments: (first period, first period of the voice, strength), or None.

    Without a voice after it, or when it is long, it ends after LONGEST_MS.
    """
    inside = [i for i in range(len(ticks)) if first <= starts[i] < last]
    power = {i: sum(volumes[i][c] ** 2 for c in range(4) if keys[i][2 * c + 1] < 0) for i in inside}
    most = max(power.values(), default=0)
    if not most:
        return None
    one = next(i for i in inside if power[i] >= EDGE * most)
    two = one
    limit = starts[one] + LONGEST_MS * mml.TICKS_PER_MS
    while two < len(ticks) and starts[two] < limit and not any(0 <= kind != mml.QUIET for kind in keys[two][1::2]):
        two += 1
    return one, two, sum(power.get(i, 0) * ticks[i] for i in range(one, two))


def place(bursts, sounds, frame_ticks, ticks, keys, volumes):
    """Where copies replace what the solver made: {first period: (first period after it, four lists of notes)}.

    sounds: (consonant, vowel, frames of the consonant, frames of the vowel)
    """
    starts = np.concatenate([[0], np.cumsum(ticks)]).tolist()
    ms = mml.TICKS_PER_MS
    found = {}
    time = 0
    for consonant, vowel, inside, after in sounds:
        first, end = time * frame_ticks, (time + inside) * frame_ticks
        time += inside + after
        if not inside or (consonant, vowel) not in bursts.copies:
            continue
        made = click(starts, ticks, keys, volumes, first + 8 * ms, end + 12 * ms)
        if made is None or starts[made[1]] - starts[made[0]] < SHORTEST_MS * ms:
            continue
        one, two, strength = made
        copy = bursts.find(consonant, vowel, starts[two] - starts[one])
        if copy is None:
            continue
        begin = max(starts[one] + copy.click - BEFORE_MS * ms, first)
        stop = starts[one] + copy.voice - 1.5 * ms
        while two < len(ticks) and starts[two] < stop:
            two += 1
        while one and starts[one - 1] >= max(begin - HUSH_MS * ms, first) and all(
                kind < 0 or kind == mml.QUIET for kind in keys[one - 1][1::2]):
            one -= 1
        if two >= len(ticks) or starts[one] > begin:
            begin = starts[one]
        gain = min(max((strength / copy.strength) ** 0.5, SOFTER), LOUDER)
        room, wait = starts[two] - starts[one], round(begin - starts[one])
        found[one] = (two, [_fit(wave, wait, room, gain) for wave in copy.waves])
    return found


def _fit(wave, wait, room, gain):
    notes, used = [(wait, 0, 0.0)] if wait else [], wait
    for count, cents, volume in wave:
        count = min(count, room - used)
        if count <= 0:
            break
        notes.append((count, cents, volume * gain))
        used += count
    if used < room:
        notes.append((room - used, 0, 0.0))
    return notes
