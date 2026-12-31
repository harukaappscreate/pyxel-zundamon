"""Speaks any Japanese text with one to four triangle waves of Pyxel, in a voice made after VOICEVOX:ずんだもん.

SPDX-License-Identifier: MIT (the table of sounds in docs/voice/ has its own terms)
"""

from .speak import Style, Voice, build_mml, build_pieces

__all__ = ["Style", "Voice", "build_mml", "build_pieces"]
