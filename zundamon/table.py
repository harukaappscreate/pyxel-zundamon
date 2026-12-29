"""The table of sounds, and joining its sounds into a sentence.

SPDX-License-Identifier: MIT (this file; the table itself, docs/voice/sounds.bin, has its own terms)

The table holds no sound waves. For every sound in its neighbourhood ("a, then k, then i") it holds
numbers that were measured every 5.3 ms: the colour of the voice, the colour of the breath, and
whether there is voice. Every sound was measured at three pitches.
"""

import numpy as np

from .numbers import unpack

HOP_MS = 256 / 24            # one frame of VOICEVOX
PER_HOP = 2                  # frames of the table in it
FRAME_MS = HOP_MS / PER_HOP
COLOUR, BREATH = 56, 24      # numbers for one frame
LEVELS = np.array([5.55, 5.85, 6.15])   # pitches of the recordings (log Hz)
SILENT = -14.0
# Where two halves of a vowel are joined: how much the middle is preferred, and how long the change takes
JOIN_MIDDLE, JOIN_WIDTH = 1.0, 0.6
# The loudness is bent towards the one that is wanted by so many dB at most, over about so many frames
BEND_MOST, SLOW = 6, 15


def _erb(hz):
    return 21.4 * np.log10(1 + np.asarray(hz, float) * 0.00437)


def _widths(count):
    """The colour is known at so many places, evenly spaced for the ear (0 Hz, then 90 to 10500 Hz). Weights
    for adding up its power, as a share of the 24,000 samples in a second"""
    places = np.concatenate([[0], (10 ** (np.linspace(_erb(90), _erb(10500), count - 1) / 21.4) - 1) / 0.00437])
    return np.gradient(places) * 2 / 24000


WIDTHS = {count: _widths(count) for count in (COLOUR, BREATH)}


def _side(vowel):
    """What a vowel is for its right neighbour. "dev": a vowel that is only whispered"""
    return "dev" if vowel in ("I", "U") else vowel


class Table:
    def __init__(self, data):
        head, self._part = unpack(data)
        self._voiced = np.unpackbits(self._part["voiced"]).astype(bool)
        self._units = [{tuple(key.split(",")): value for key, value in units.items()} for units in head["units"]]
        self._kept = {}
        self._ends = [{side: (middle, *self._read(at, count)) for side, (middle, at, count) in ends.items()}
                      for ends in head["ends"]]

    def _read(self, at, count):
        """The frames from at on: colour, breath, voiced."""
        rows = slice(at, at + count)
        result = []
        for name in "hn":
            weight = self._part[f"coef_{name}"][:, rows].T * self._part[f"size_{name}"]
            result.append((weight @ self._part[f"base_{name}"] + self._part[f"mean_{name}"]).astype(np.float32))
        return *result, self._voiced[rows]

    def unit(self, level, key):
        """(frames of the vowel before, of the consonant, of the vowel, colour, breath, voiced)"""
        left, consonant, vowel = key
        start = "pau" if left in ("cl", "dev") else left
        # A neighbourhood that was not recorded borrows from one that is close. Rare sounds have one pitch only
        for near in (key, (start, consonant, vowel), ("a", consonant, vowel), ("a", consonant, vowel.lower())):
            for number in (level, 1):
                found = self._units[number].get(near)
                if found:
                    if (number, near) not in self._kept:
                        before, inside, after, at = found
                        self._kept[number, near] = (before, inside, after, *self._read(at, before + inside + after))
                    return self._kept[number, near]
        raise KeyError(key)

    def end(self, level, vowel):
        return self._ends[level][_side(vowel)]


def _between(rows, places):
    places = np.clip(places, 0, len(rows) - 1)
    low = np.minimum(places.astype(int), max(len(rows) - 2, 0))
    share = (places - low)[:, None].astype(np.float32)
    return rows[low] * (1 - share) + rows[np.minimum(low + 1, len(rows) - 1)] * share


def _nearest(rows, places):
    return rows[np.clip(np.round(places).astype(int), 0, len(rows) - 1)]


def _change(first, second, place):
    """How much of second to take at each place (0 to 1) of a vowel. The two meet where they are most alike."""
    far = ((np.maximum(first, -9) - np.maximum(second, -9)) ** 2).mean(1)
    far = np.convolve(np.pad(far, 2, "edge"), np.ones(5) / 5, "valid") + JOIN_MIDDLE * (place - 0.5) ** 2
    far[(place < 0.2) | (place > 0.8)] = np.inf
    share = np.clip((place - place[int(far.argmin())]) / JOIN_WIDTH + 0.5, 0, 1)
    return (share * share * (3 - 2 * share))[:, None].astype(np.float32)


def _join(table, levels, sounds):
    """Colour, breath and voiced of a sentence. levels: which of the three recordings each sound comes from"""
    total = sum(inside + after for _, _, inside, after in sounds)
    colour = np.full((total, COLOUR), SILENT, np.float32)
    breath = np.full((total, BREATH), SILENT, np.float32)
    voiced = np.zeros(total)
    places = np.cumsum([0] + [inside + after for _, _, inside, after in sounds])
    for index, (consonant, vowel, inside, after) in enumerate(sounds):
        if vowel == "pau":
            continue
        begin = int(places[index])
        left = _side(sounds[index - 1][1]) if index else "pau"
        before, length, _, *unit = table.unit(levels[index], (left, consonant, vowel))
        if inside:
            where = before + (np.arange(inside) + 0.5) * length / inside - 0.5
            colour[begin:begin + inside] = _between(unit[0], where)
            breath[begin:begin + inside] = _between(unit[1], where)
            voiced[begin:begin + inside] = _nearest(unit[2], where)
        if left == "pau" and begin:
            # A sound begins a little before its time
            lead = min(before, begin, 4 * PER_HOP)
            here, there = slice(begin - lead, begin), slice(before - lead, before)
            colour[here] = np.logaddexp(colour[here], unit[0][there])
            breath[here] = np.logaddexp(breath[here], unit[1][there])
            voiced[here] = np.maximum(voiced[here], unit[2][there])

        # The vowel starts as in this unit and ends as in the next one
        start = begin + inside
        time = np.arange(after) + 0.5
        first = before + length + np.minimum(time, max(len(unit[0]) - before - length - 3,
                                                       (len(unit[0]) - before - length) * 0.6)) - 0.5
        following = sounds[index + 1] if index + 1 < len(sounds) else None
        if following is None or following[1] == "pau":
            middle, *next_unit = table.end(levels[index], vowel)
            if following is not None:
                # It rings on into the silence
                count = min(len(next_unit[0]) - middle, following[3])
                here, there = slice(start + after, start + after + count), slice(middle, middle + count)
                colour[here] = np.logaddexp(colour[here], next_unit[0][there])
                breath[here] = np.logaddexp(breath[here], next_unit[1][there])
                voiced[here] = next_unit[2][there]
        else:
            middle, _, _, *next_unit = table.unit(levels[index + 1], (_side(vowel), following[0], following[1]))
        second = middle - np.minimum(after - time, max(middle - 1, 1)) - 0.5
        one, two = _between(unit[0], first), _between(next_unit[0], second)
        share = _change(one, two, time / after)
        here = slice(start, start + after)
        colour[here] = one * (1 - share) + two * share
        breath[here] = _between(unit[1], first) * (1 - share) + _between(next_unit[1], second) * share
        voiced[here] = np.where(share[:, 0] < 0.5, _nearest(unit[2], first), _nearest(next_unit[2], second))
    return colour, breath, voiced > 0.5


def _soft(values, width):
    bell = np.hanning(width + 2)[1:-1]
    return np.convolve(np.pad(values, width // 2, "edge"), bell / bell.sum(), "valid")


def _bend(colour, breath, voiced, loudness):
    """How much louder each frame has to be (log), so that the loudness follows the one that is wanted, slowly."""
    power = (np.exp(2 * colour) * voiced[:, None]) @ WIDTHS[COLOUR] + np.exp(2 * breath) @ WIDTHS[BREATH]
    has = 10 * np.log10(_soft(power, 5) + 1e-9)
    counts = (loudness > loudness.max() - 38) & (has > has.max() - 40)
    share = _soft(counts.astype(float), SLOW)
    bend = _soft(np.where(counts, loudness - has, 0), SLOW) / np.maximum(share, 1e-3)
    return np.clip(np.where(share > 0.05, bend, 0), -BEND_MOST, BEND_MOST) * np.log(10) / 20


def sentence(table, sounds, pitch, loudness):
    """What the voice does in each frame: colour, breath, voiced.

    sounds: (consonant, vowel, frames of the consonant, frames of the vowel), silence is ("", "pau", 0, frames)
    pitch: log Hz for each frame. Each sound comes from the recording whose pitch is nearest. A mix of two
    recordings would blur the resonances of the voice
    loudness: dB for each frame
    """
    places = np.cumsum([0] + [inside + after for _, _, inside, after in sounds])
    levels = [int(np.abs(LEVELS - pitch[begin:max(end, begin + 1)].mean()).argmin())
              for begin, end in zip(places, places[1:])]
    colour, breath, voiced = _join(table, levels, sounds)
    bend = _bend(colour, breath, voiced, loudness)[:, None].astype(np.float32)
    return colour + bend, breath + bend, voiced
