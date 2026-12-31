"""From a text to MML.

SPDX-License-Identifier: MIT
"""

from dataclasses import dataclass

import numpy as np

from . import mml, prosody
from .burst import Bursts, place
from .table import FRAME_MS, Table, sentence


@dataclass(frozen=True)
class Style:
    """How the voice speaks. pitch: semitones, speed and intonation: 1 is normal, volume: 0 to 1
    channels: how many channels of Pyxel it uses, 1 to 4. The others stay free for the music and sounds of a game"""

    pitch: float = 0.0
    speed: float = 1.0
    intonation: float = 1.0
    volume: float = 1.0
    channels: int = 4

    def __post_init__(self):
        for name, low, high in (("pitch", -7, 7), ("speed", 0.5, 2), ("intonation", 0, 2), ("volume", 0, 1)):
            if not low <= getattr(self, name) <= high:
                raise ValueError(f"{name} has to be between {low} and {high}")
        if self.channels not in (1, 2, 3, 4):
            raise ValueError("channels has to be 1, 2, 3 or 4")


class Voice:
    """The table of sounds, the way of speaking and the clicks: sounds.bin, speaking.bin and bursts.bin in docs/voice/."""

    def __init__(self, sounds, speaking, bursts):
        self.table = Table(sounds)
        self.speaking = prosody.Speaking(speaking)
        self.bursts = Bursts(bursts)


def build_pieces(text, voice, solver, reader, style=None, unread=None):
    """Turns the text into MML part by part, so that a long text can begin at once.

    solver: finds the waves, see solver/ (WebAssembly in a browser)
    reader: a function that reads kanji, from pyxel_voice.reading
    unread: a list that receives the characters nobody could read
    """
    style = style or Style()
    between = ""
    for row in prosody.sentences(text, reader, unread):
        for sounds, pitch, loudness in prosody.plan(row, voice.speaking, style.speed, style.pitch, style.intonation):
            colour, breath, voiced = sentence(voice.table, sounds, pitch, loudness)
            waves = solver(colour, breath, voiced, np.exp(pitch).astype(np.float32), FRAME_MS, style.channels)
            clicks = place(voice.bursts, sounds, FRAME_MS * mml.TICKS_PER_MS, *waves, channels=style.channels)
            tracks = mml.write(*waves, style.volume, clicks=clicks, channels=style.channels)
            yield [code.replace(mml.HEADER, mml.HEADER + between, 1) for code in tracks]
            between = ""
        between = mml.rest(round(prosody.SENTENCE_PAUSE_MS / style.speed * mml.TICKS_PER_MS))
    if not between:
        raise ValueError("There is nothing to speak in this text.")


def build_mml(text, voice, solver, reader, style=None, unread=None):
    """Returns the MML for channel 0 and, if the style uses more, for the channels after it."""
    return mml.join(list(build_pieces(text, voice, solver, reader, style, unread)))
