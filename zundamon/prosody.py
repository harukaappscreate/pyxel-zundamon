"""How long each sound lasts, how high and how loud it is.

SPDX-License-Identifier: MIT (this file; the numbers in docs/voice/speaking.bin have their own terms)

The reading and the accents come from Pyxel Voice. A small neural net (speaking.bin) turns them into the
way ずんだもん speaks: the length of each sound, and pitch and loudness at a few points inside it.
"""

import dataclasses
import re

import numpy as np

from pyxel_voice import labels, reading

from . import words
from .numbers import unpack
from .table import FRAME_MS, HOP_MS, PER_HOP

CONSONANTS = ["", "b", "by", "ch", "d", "dy", "f", "g", "gw", "gy", "h", "hy", "j", "k", "kw", "ky", "m", "my", "n",
              "ny", "p", "py", "r", "ry", "s", "sh", "t", "ts", "ty", "v", "w", "y", "z"]
VOWELS = ["a", "i", "u", "e", "o", "N", "I", "U", "cl", "pau"]
WHISPERED = ("I", "U", "cl")
# Places where the net gives pitch and loudness: in the consonant (0) or the vowel (1), and how far into it
POINTS = ((0, 0.0), (0, 0.5), (1, 0.0), (1, 0.25), (1, 0.5), (1, 0.75), (1, 1.0))
# What the outputs of the net are counted from, and in which steps
CONSONANT_MS, VOWEL_MS, PITCH, LOUDNESS = (62, 10), (92, 15), (5.88, 0.1), (-22, 6)
SHORTEST_MS = {"consonant": 15, "vowel": 30, "pause": 150}
SENTENCE_PAUSE_MS = 490      # between two sentences
HOLD_MS = 190                # 〜 holds a sound for two beats of at least this length
WAVE_RATE, WAVE_DEPTH = 5.5, 0.035
QUESTION_MS = 150            # a question ends with a short rise
EDGE = 9 * PER_HOP           # frames of silence at both ends
LOWEST, HIGHEST = np.log([130, 900])   # Hz that the waves can follow
# A long sentence is made in parts, so that it begins to sound early: after so many beats at a pause,
# after so many between two phrases, after so many anywhere
PART = (15, 60, 120)

NAME, STAND_IN = "ずんだもん", "レストラン"


def know_the_name(reader):
    """Teaches a reader the word ずんだもん, which its dictionary lacks: は before it would become a part of 弾んだ.

    While it reads, レストラン stands in. It has as many letters, as many beats and the same accent.
    """
    def read(text):
        found = re.findall(f"{NAME}|{STAND_IN}", text)
        if NAME not in found:
            return reader(text)
        order = iter(found)
        result = []
        for word in reader(text.replace(NAME, STAND_IN)):
            if word.surface == STAND_IN and next(order, None) == NAME:
                word = dataclasses.replace(word, surface=NAME, pron="ズンダモン", kind=(18, None, None))
            result.append(word)
        return result
    return read


@dataclasses.dataclass
class Beat:
    """One mora, a pause, or the rise at the end of a question."""

    consonant: str
    vowel: str
    waver: bool = False
    known: tuple = (0, 0, 0, 0, 0, 0)   # high, last before the fall, first and last of its phrase, asks, is an edge
    starts_phrase: bool = False
    rises: bool = False


def sentences(text, reader, unread=None):
    """Yields the beats of each sentence."""
    plain, rubies = reading.read_marks(words.english(text))
    units = reading.to_units(plain, rubies, know_the_name(words.corrected(reader)), False)
    for groups, _ in labels.breath_groups(units, unread):
        row = []
        for number, group in enumerate(groups):
            if number:
                row.append(Beat("", "pau"))
            for index, phrase in enumerate(group):
                morae = [mora for word in phrase.words for mora in word.morae]
                heights = list(phrase.heights)
                falls = [place for place, pair in enumerate(zip(heights, heights[1:]), 1) if pair[0] and not pair[1]]
                accent = falls[0] if falls else len(morae)
                asks = bool(phrase.question) and index == len(group) - 1
                for place, mora in enumerate(morae):
                    consonant = mora.sounds[0] if len(mora.sounds) > 1 else ""
                    last = place == len(morae) - 1
                    high = place < accent and (place > 0 or accent == 1)
                    known = (high, place == accent - 1, place == 0, last, asks and last, 0)
                    row.append(Beat(consonant, mora.sounds[-1], mora.waver, known, place == 0))
                if asks and morae:
                    row.append(Beat("", morae[-1].sounds[-1], known=(1, 0, 0, 0, 1, 1), rises=True))
        if row:
            yield row


class Speaking:
    """The net: layers that look at the neighbours of each beat, further and further away."""

    def __init__(self, data):
        _, self._part = unpack(data)

    def _weights(self, name):
        return self._part[name] * self._part[f"{name}_size"]

    def __call__(self, row):
        edge = Beat("", "pau", known=(0, 0, 0, 0, 0, 1))
        table = np.zeros((len(row) + 2, len(CONSONANTS) + len(VOWELS) + 6))
        for line, beat in zip(table, [edge, *row, edge]):
            line[CONSONANTS.index(beat.consonant)] = 1
            line[len(CONSONANTS) + VOWELS.index(beat.vowel)] = 1
            line[-6:] = beat.known
        state = table @ self._weights("in")
        count = len(state)
        for layer, distance in enumerate(self._part["distances"]):
            near = self._weights(f"near{layer}")
            change = np.zeros((count, near.shape[2])) + self._part[f"base{layer}"]
            for place, weights in enumerate(near):
                shift = (place - len(near) // 2) * int(distance)
                begin, end = max(0, -shift), min(count, count - shift)
                if begin < end:
                    change[begin:end] += state[begin + shift:end + shift] @ weights
            state = state + np.maximum(change, 0) @ self._weights(f"back{layer}")
        return (state @ self._weights("out") + self._part["base"])[1:-1]


def _frames(ms):
    return max(2, PER_HOP * round(ms / HOP_MS))


def _scaled(value, scale):
    return scale[0] + scale[1] * value


def _parts(row):
    """Cuts a long sentence, at a pause if possible, else between phrases. Yields (first, last + 1)."""
    begin = spoken = 0
    for index, beat in enumerate(row):
        after_pause = index and row[index - 1].vowel == "pau"
        limit = PART[0 if after_pause else 1 if beat.starts_phrase else 2]
        if beat.vowel != "pau" and not beat.rises and spoken >= limit:
            yield begin, index - 1 if after_pause else index
            begin, spoken = index, 0
        spoken += beat.vowel != "pau"
    yield begin, len(row)


def _curve(places, values, count):
    """A line through the points. Where one sound ends and the next begins, the middle of the two is taken."""
    if not len(places):
        return np.full(count, PITCH[0])
    where, number = np.unique(places, return_inverse=True)
    middle = np.bincount(number, values) / np.bincount(number)
    return np.interp(np.arange(count), where, middle)


def plan(row, speaking, speed=1.0, semitones=0.0, intonation=1.0):
    """Yields (sounds, pitch in log Hz for each frame, loudness in dB for each frame) for each part of a sentence."""
    known = speaking(row)
    parts = list(_parts(row))
    for number, (first, last) in enumerate(parts):
        sounds = [("", "pau", 0, EDGE)]
        time = EDGE
        pitches, levels, waves = [], [], []
        for beat, values in zip(row[first:last], known[first:last]):
            if beat.vowel == "pau":
                pause = max(_scaled(values[1], VOWEL_MS), SHORTEST_MS["pause"])
                sounds.append(("", "pau", 0, _frames(pause / speed)))
                time += sounds[-1][3]
                continue
            inside = after = 0
            if beat.consonant:
                inside = _frames(max(_scaled(values[0], CONSONANT_MS), SHORTEST_MS["consonant"]) / speed)
            after = max(_scaled(values[1], VOWEL_MS), SHORTEST_MS["vowel"], HOLD_MS if beat.waver else 0)
            after = _frames((QUESTION_MS if beat.rises else after) / speed)
            sounds.append((beat.consonant, beat.vowel, inside, after))
            for point, (part, share) in enumerate(POINTS):
                if part or inside:
                    place = time + (inside + share * after if part else share * inside)
                    if beat.vowel not in WHISPERED:
                        pitches.append((place, _scaled(values[2] + values[3 + point], PITCH)))
                    levels.append((place, _scaled(values[3 + len(POINTS) + point], LOUDNESS)))
            if beat.waver:
                waves.append((time, time + inside + after))
            time += inside + after
        # What follows this part: nothing at the very end, else a pause
        rest = EDGE
        if number < len(parts) - 1:
            between = known[last, 1] if row[last].vowel == "pau" else 0
            rest = _frames(max(_scaled(between, VOWEL_MS), SHORTEST_MS["pause"]) / speed) - EDGE
        sounds.append(("", "pau", 0, max(rest, 2)))
        time += sounds[-1][3]
        pitch = _curve(*np.array(pitches or [(0, PITCH[0])]).T, time)
        pitch = PITCH[0] + (pitch - PITCH[0]) * intonation + semitones / 12 * np.log(2)
        for begin, end in waves:
            seconds = np.arange(end - begin) * FRAME_MS / 1000
            pitch[begin:end] += WAVE_DEPTH * np.sin(2 * np.pi * WAVE_RATE * seconds)
        yield sounds, np.clip(pitch, LOWEST, HIGHEST), _curve(*np.array(levels or [(0, LOUDNESS[0])]).T, time)
