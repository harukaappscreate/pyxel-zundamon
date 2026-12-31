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
SOON_MS = 14                 # copies whose voice begins so soon after the click are taken first
LATER_MS = 2                 # the voice begins at most this long after its place
LOUDER, SOFTER = 2.5, 0.25   # how far the strength of a copy may be changed
ALONE = 2.0                  # with one channel its wave stands for all four, and is made louder by this much at most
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
        """(the copy to use, the copy whose length is nearest), None where no one is near enough.

        In some copies the voice begins 20 ms after the click. There one hears both, like an echo. So one whose voice
        follows soon is taken, even if its length fits less well.
        """
        copies = self.copies.get((consonant, vowel), ())

        def nearest(some, near):
            copy = min(some, key=lambda each: abs(each.length - span), default=None)
            return copy if copy and abs(copy.length - span) <= near else None

        usual = nearest(copies, max(6 * mml.TICKS_PER_MS, 0.35 * span))
        soon = [copy for copy in copies if copy.voice - copy.click <= SOON_MS * mml.TICKS_PER_MS]
        return nearest(soon, max(8 * mml.TICKS_PER_MS, 0.5 * span)) or usual, usual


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


def place(bursts, sounds, frame_ticks, ticks, keys, volumes, channels=4):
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
        copy, usual = bursts.find(consonant, vowel, starts[two] - starts[one])
        if copy is None:
            continue
        begin = max(starts[one] + copy.click - BEFORE_MS * ms, first)
        stop = min(starts[one] + copy.voice - 1.5 * ms, starts[two] + LATER_MS * ms)
        while two < len(ticks) and starts[two] < stop:
            two += 1
        while one and starts[one - 1] >= max(begin - HUSH_MS * ms, first) and all(
                kind < 0 or kind == mml.QUIET for kind in keys[one - 1][1::2]):
            one -= 1
        gain = _gain(strength, copy)
        if usual and copy is not usual:
            # The strengths of two copies cannot be compared well. So this one may be only a little louder than the other
            gain = min(gain, max(SOFTER, _gain(strength, usual) * (_power(usual) / _power(copy)) ** 0.5 * 1.25))
        waves = _fit(copy.waves, starts[two] - starts[one], gain)
        found[one] = (two, _alone(waves) if channels == 1 else waves)
    return found


def _alone(waves):
    """For a single channel: the strongest of the four waves, as strong as all of them together (four times the same)"""
    power = [sum(count * volume ** 2 for count, _, volume in wave) for wave in waves]
    most = max(power)
    louder = min((sum(power) / (most or 1)) ** 0.5, ALONE)
    return [[(count, cents, min(127, volume * louder)) for count, cents, volume in waves[power.index(most)]]] * 4


def _gain(strength, copy):
    return min(max((strength / copy.strength) ** 0.5, SOFTER), LOUDER)


def _power(copy):
    return sum(count * volume ** 2 for wave in copy.waves for count, _, volume in wave)


def _fit(waves, room, gain):
    """The notes of each wave for this many ticks. They end where the voice begins, without a silence between them."""
    ends = [sum(count for count, _, _ in wave) for wave in waves]
    power = np.zeros(max(ends))
    for wave in waves:
        at = 0
        for count, _, volume in wave:
            power[at:at + count] += volume ** 2
            at += count
    heard = np.flatnonzero(power)
    begin, end = (int(heard[0]), int(heard[-1]) + 1) if len(heard) else (0, 0)
    if end - begin > room:   # too long: what is around the loudest moment
        end = min(end, max(begin + room, begin + int(np.argmax(power[begin:end])) + room // 2))
        begin = end - room
    fitted = []
    for wave in waves:
        notes, at = [(room - (end - begin), 0, 0.0)], 0
        for count, cents, volume in wave + [(end, 0, 0.0)]:
            inside = min(at + count, end) - max(at, begin)
            at += count
            if inside > 0:
                if not volume and not notes[-1][2]:   # one silence, not two
                    notes[-1] = (notes[-1][0] + inside, 0, 0.0)
                else:
                    notes.append((inside, cents, volume * gain))
        fitted.append([note for note in notes if note[0]])
    return fitted
