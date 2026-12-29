"""Turns kana into the MML of four triangle waves.

SPDX-License-Identifier: MIT
Copyright (c) 2026 yusei-games   (plain_voice.py of mml-voice)
Copyright (c) 2026 haruka_apps   (what is listed under "Added")

Based on plain_voice.py of mml-voice by yusei-games (https://github.com/yusei-games/mml-voice).
The table of mouth shapes, the consonants and the way to write them as MML are from there.

Added:
- ー (hold), 〜 (hold longer and waver), っ (a stopped beat)
- sounds with small letters, such as ファ ティ ウィ ヴ シェ
- ? (the end goes up), !…・「」, the repeat marks ゝ ゞ, half-width kana
- writing into Tracks, so that the end of the voice joins the next words
"""

import math
import random
import unicodedata
from dataclasses import dataclass, replace

from .sound import (
    BASE_NOTE, CHANNELS, TICKS_PER_MS, cents as _cents, length as _length, midi_to_freq,
    to_ticks as _ticks,
)

# -------------------- The colours of the mouth --------------------

# Frequencies of formants 1 to 4 (Hz)
VOWELS = {
    "a": (800.0, 1200.0, 2500.0, 3500.0),
    "i": (250.0, 2500.0, 3200.0, 3800.0),
    "u": (350.0, 1300.0, 2300.0, 3400.0),
    "e": (500.0, 1900.0, 2550.0, 3500.0),
    "o": (480.0, 850.0, 2500.0, 3400.0),
}
BANDWIDTHS = (80.0, 100.0, 150.0, 200.0)

# Length of the vocal tract: larger means higher colours. Chosen by how well speech recognition did.
TRACT_SCALE = 1.12
# Above this frequency (Hz) the sound is lifted, against a dull voice
BRIGHT_FREQ = 1500.0


def blend(a, b, weight):
    """A mouth shape between two others. The mean is logarithmic, as the ear hears it."""
    return tuple(x * (y / x) ** weight for x, y in zip(a, b))


def response(freq, formants):
    """How strongly the mouth lets freq through (a complex number)."""
    s = 1j * freq
    result = 1 + (freq / BRIGHT_FREQ) ** 2 + 0j
    for center, width in zip(formants, BANDWIDTHS):
        pole = complex(-width / 2, center * TRACT_SCALE)
        result *= abs(pole) ** 2 / ((s - pole) * (s - pole.conjugate()))
    return result


# -------------------- From kana to mouth shapes and breath over time --------------------

@dataclass(frozen=True)
class Mouth:
    """The shape of the mouth while there is voice.

    dark: how dull a closed mouth sounds, as the frequency (Hz) where high tones get weaker. 0: not dull
    noise: breath on top of the voice, as (centre, width, strength)
    """

    formants: tuple
    dark: int = 0
    noise: tuple = ()


@dataclass(frozen=True)
class Edge:
    """A stretch pulled towards the sound next to it. At the border it is as near to mouth as depth says."""

    mouth: Mouth
    ms: float
    depth: float = 1.0
    volume: float = 1.0


@dataclass(frozen=True)
class Segment:
    """One stretch of sound. With mouth it is voice, with noise only it is breath, with neither silence."""

    ms: int
    mouth: Mouth | None = None
    noise: tuple = ()
    volume: float = 1.0
    enter: Edge | None = None
    leave: Edge | None = None
    attack: int = 0
    release: int = 0


@dataclass(frozen=True)
class Mora:
    """The sound of one kana. palatal is for sounds such as きゃ.

    longer: how many beats ー and the like add
    whisper: said with breath only, as す in です
    waver: held with 〜, so the pitch wavers
    double: how many っ stand before it
    stop: っ follows at the end (あっ), so the voice stops at once
    """

    consonant: str
    vowel: str
    palatal: bool = False
    longer: int = 0
    waver: bool = False
    double: int = 0
    stop: bool = False
    whisper: bool = False


def _build_kana():
    rows = {
        "": "あいうえお", "k": "かきくけこ", "g": "がぎぐげご",
        "s": "さ_すせそ", "z": "ざ_ずぜぞ", "t": "た__てと", "d": "だ__でど",
        "n": "なにぬねの", "h": "は__へほ", "b": "ばびぶべぼ", "p": "ぱぴぷぺぽ",
        "m": "まみむめも", "r": "らりるれろ", "w": "わ____", "y": "や_ゆ_よ",
    }
    table = {}
    for consonant, row in rows.items():
        for kana, vowel in zip(row, "aiueo"):
            table[kana] = Mora(consonant, vowel)
    del table["_"]
    table |= {
        "し": Mora("sh", "i"), "じ": Mora("j", "i"), "ぢ": Mora("j", "i"),
        "ち": Mora("ch", "i"), "つ": Mora("ts", "u"), "づ": Mora("z", "u"),
        "ひ": Mora("hy", "i"), "ふ": Mora("f", "u"), "を": Mora("", "o"),
        "ん": Mora("N", ""),
    }
    for kana in "きぎしじちにひびぴみり":
        for small, vowel in zip("ゃゅょ", "auo"):
            consonant = table[kana].consonant
            # し, ち and じ have the consonant of きゃ-sounds already, so no y-movement is added
            palatal = consonant not in ("sh", "ch", "j")
            table[kana + small] = Mora(consonant, vowel, palatal)

    # From here on: sounds with small letters and others (added to mml-voice)
    pairs = {
        "ふ": ("f", "ぁぃぇぉ", "aieo"), "ゔ": ("v", "ぁぃぇぉ", "aieo"),
        "つ": ("ts", "ぁぃぇぉ", "aieo"), "う": ("w", "ぃぇぉ", "ieo"),
        "て": ("t", "ぃ", "i"), "と": ("t", "ぅ", "u"),
        "で": ("d", "ぃ", "i"), "ど": ("d", "ぅ", "u"),
        "す": ("s", "ぃ", "i"), "ず": ("z", "ぃ", "i"),
        "し": ("sh", "ぇ", "e"), "ち": ("ch", "ぇ", "e"), "じ": ("j", "ぇ", "e"),
        "い": ("y", "ぇ", "e"),
        "く": ("kw", "ぁぃぇぉゎ", "aieoa"), "ぐ": ("gw", "ぁぃぇぉゎ", "aieoa"),
    }
    for kana, (consonant, smalls, vowels) in pairs.items():
        for small, vowel in zip(smalls, vowels):
            table[kana + small] = Mora(consonant, vowel)
    for kana in "きぎにひびぴみり":
        table[kana + "ぇ"] = Mora(table[kana].consonant, "e", True)
    table |= {
        "ゔ": Mora("v", "u"), "ふゅ": Mora("f", "u", True), "ゔゅ": Mora("v", "u", True),
        "てゅ": Mora("t", "u", True), "でゅ": Mora("d", "u", True),
        "ゐ": Mora("", "i"), "ゑ": Mora("", "e"), "ゎ": Mora("w", "a"),
        "ゕ": Mora("k", "a"), "ゖ": Mora("k", "a"),
    }
    # A small letter that has no partner is read like the large one
    for small, large in zip("ぁぃぅぇぉゃゅょ", "あいうえおやゆよ"):
        table[small] = table[large]
    return table


KANA = _build_kana()

VOWEL_MOUTHS = {name: Mouth(formants) for name, formants in VOWELS.items()}
Y_MOUTH = Mouth((290.0, 2150.0, 2900.0, 3500.0))
W_MOUTH = Mouth((320.0, 750.0, 2200.0, 3300.0))
VOICE_BAR = Mouth((220.0, 1000.0, 2200.0, 3300.0), dark=300)
NASAL_M = Mouth((270.0, 1000.0, 2200.0, 3300.0), dark=900)
NASAL_N = Mouth((270.0, 1450.0, 2400.0, 3300.0), dark=900)

S_NOISE = ((6200, 1800, 1.0), (8000, 2000, 0.8))
SH_NOISE = ((3400, 700, 0.7), (5200, 1500, 1.0), (6500, 1500, 0.5))
HY_NOISE = ((2700, 500, 1.0), (3500, 600, 0.7))
F_NOISE = ((900, 900, 1.0), (2200, 1500, 0.35), (4500, 3000, 0.25))
P_BURST = ((700, 700, 1.0), (1700, 1200, 0.4))
T_BURST = ((4000, 1500, 1.0), (6000, 2500, 0.8))

# か-row: pitch of the burst, and the mouth just after it (formants 2 and 3). It depends on the vowel.
VELAR = {
    "a": (1500, 1750.0, 2050.0),
    "i": (2700, 2500.0, 3100.0),
    "u": (1300, 1650.0, 2100.0),
    "e": (2250, 2250.0, 2700.0),
    "o": (1050, 1300.0, 2050.0),
}

# Stops: (silence before ms, burst ms, burst strength, breath ms, breath strength)
PLOSIVE_SHAPES = {
    "p": (75, 8, 0.2, 6, 0.1),
    "t": (65, 8, 0.3, 8, 0.12),
    "k": (60, 18, 0.35, 14, 0.12),
}

# Strength of the nasal sounds (な- and ま-row)
NASAL_VOLUME = 0.6
LABIALS = ("p", "b", "m", "f", "v")
VELARS = ("k", "g")
PLOSIVES = ("p", "t", "k")
FRICATIVES = ("s", "sh", "hy", "f", "h")

# The mouth where the move from consonant to vowel begins.
# Formant 2 takes a share of the vowel: base + vowel * ratio.
# (formant 1, base, ratio, formant 3, formant 4)
LOCI = {
    "labial": (280.0, 400.0, 0.5, 2150.0, 3300.0),
    "alveolar": (280.0, 1200.0, 0.3, 2700.0, 3500.0),
    "palatal": (280.0, 1400.0, 0.3, 2750.0, 3500.0),
    "r": (380.0, 1100.0, 0.35, 1950.0, 3200.0),
}
PLACES = (
    dict.fromkeys(("p", "b", "m", "f", "v"), "labial")
    | dict.fromkeys(("s", "z", "t", "ts", "d", "n", "N"), "alveolar")
    | dict.fromkeys(("sh", "ch", "j", "hy"), "palatal")
    | {"r": "r"}
)
# Time of the move from consonant to vowel (ms)
ENTER_MS = {"y": 85, "w": 75, "kw": 75, "gw": 75, "r": 35}
DEFAULT_ENTER_MS = 70


def _breath(mouth):
    """Noise coloured by the mouth, like a whisper."""
    f1, f2, f3, f4 = (round(f * TRACT_SCALE) for f in mouth.formants)
    return ((f1, 250, 0.4), (f2, 250, 1.0), (f3, 300, 0.7), (f4, 400, 0.5))


def _locus(consonant, vowel, palatal):
    """The mouth at the moment a consonant turns into a vowel. None if nothing moves."""
    if palatal or consonant == "y":
        return Y_MOUTH
    if consonant in ("w", "kw", "gw"):
        return W_MOUTH
    f4 = VOWELS[vowel][3]
    if consonant in VELARS:
        _, f2, f3 = VELAR[vowel]
        return Mouth((280.0, f2, f3, f4))
    if consonant not in PLACES:
        return None
    f1, base, ratio, f3, f4 = LOCI[PLACES[consonant]]
    return Mouth((f1, base + VOWELS[vowel][1] * ratio, f3, f4))


def _enter_ms(consonant, palatal):
    return ENTER_MS["y"] if palatal else ENTER_MS.get(consonant, DEFAULT_ENTER_MS)


def _burst_noise(consonant, vowel):
    if consonant in ("p", "b"):
        return P_BURST
    if consonant in VELARS:
        center = round(VELAR[vowel][0] * TRACT_SCALE)
        return ((center, 300, 1.0), (center * 2, 1200, 0.15))
    return T_BURST


def _consonant_segments(mora, initial):
    """The consonant. initial: is it the first sound of a breath?"""
    c = mora.consonant
    # The consonants of きゃ-sounds use the mouth of the い-column
    vowel = "i" if mora.palatal else mora.vowel
    if c in ("kw", "gw"):
        # くぁ begins with く and round lips
        c, vowel = c[0], "u"
    if c in PLOSIVES:
        closure, burst_ms, burst, breath_ms, breath = PLOSIVE_SHAPES[c]
        # During the breath the mouth goes half of the way to the vowel
        target = Y_MOUTH if mora.palatal else VOWEL_MOUTHS[vowel]
        locus = _locus(c, vowel, mora.palatal)
        mouth = Mouth(blend(locus.formants, target.formants, 0.5))
        parts = [
            Segment(closure),
            Segment(burst_ms, noise=_burst_noise(c, vowel), volume=burst),
            Segment(breath_ms, noise=_breath(mouth), volume=breath),
        ]
    elif c in ("ts", "ch"):
        noise, volume = (S_NOISE, 0.25) if c == "ts" else (SH_NOISE, 0.4)
        parts = [
            Segment(55),
            Segment(10, noise=T_BURST, volume=0.3),
            Segment(50, noise=noise, volume=volume, release=20),
        ]
    elif c in ("b", "d", "g"):
        parts = [
            Segment(48, VOICE_BAR, volume=0.4, attack=15 if initial else 0),
            Segment(7, noise=_burst_noise(c, vowel), volume=0.25),
        ]
    elif c in ("s", "sh", "hy", "f", "h"):
        noise, ms, volume = {
            "s": (S_NOISE, 100, 0.2),
            "sh": (SH_NOISE, 100, 0.4),
            "hy": (HY_NOISE, 80, 0.18),
            "f": (F_NOISE, 80, 0.14),
            "h": (_breath(VOWEL_MOUTHS[vowel]), 70, 0.18),
        }[c]
        parts = [Segment(ms, noise=noise, volume=volume, attack=25, release=20)]
    elif c in ("z", "j"):
        mouth = replace(VOICE_BAR, noise=S_NOISE if c == "z" else SH_NOISE)
        parts = [Segment(70, mouth, volume=0.5, attack=20)]
    elif c == "v":
        parts = [Segment(60, replace(VOICE_BAR, noise=F_NOISE), volume=0.55, attack=15)]
    elif c in ("n", "m"):
        mouth = NASAL_N if c == "n" else NASAL_M
        parts = [Segment(70, mouth, volume=NASAL_VOLUME, attack=20 if initial else 0)]
    elif c == "r":
        mouth = _locus(c, vowel, False)
        parts = [Segment(24, replace(mouth, dark=1200), volume=0.35)]
    elif c in ("y", "w"):
        mouth = _locus(c, vowel, False)
        parts = [Segment(40, mouth, volume=0.75, attack=20 if initial else 0)]
    else:
        parts = []
    return parts


def _is_voiceless(consonant):
    return consonant in (*PLOSIVES, *FRICATIVES, "kw", "ts", "ch")


def _scale(edge, limit):
    return replace(edge, ms=min(edge.ms, limit)) if edge else None


def _vowel_segment(morae, index, ms, transition_ms):
    mora = morae[index]
    before = morae[index - 1] if index > 0 else None
    after = morae[index + 1] if index + 1 < len(morae) else None

    enter = None
    attack = 0
    if mora.consonant:
        locus = _locus(mora.consonant, mora.vowel, mora.palatal)
        if locus:
            enter = Edge(locus, _enter_ms(mora.consonant, mora.palatal), volume=0.7)
        attack = 8 if _is_voiceless(mora.consonant) else 0
    elif before is None:
        attack = 30
    elif before.vowel:
        enter = Edge(VOWEL_MOUTHS[before.vowel], transition_ms / 2, 0.5)
    else:
        enter = Edge(_locus("N", mora.vowel, False), 45)

    leave = None
    release = 0
    if after is None or mora.stop:
        release = 12 if mora.stop else 60
    elif after.consonant:
        locus = _locus(after.consonant, mora.vowel, after.palatal)
        if locus:
            leave = Edge(locus, 45, 0.75, 0.8)
        release = 15 if _is_voiceless(after.consonant) else 0
    else:
        leave = Edge(VOWEL_MOUTHS[after.vowel], transition_ms / 2, 0.5)

    return Segment(
        ms, VOWEL_MOUTHS[mora.vowel],
        enter=_scale(enter, ms * 0.6), leave=_scale(leave, ms * 0.5),
        attack=attack, release=min(release, ms // 2),
    )


def build_segments(morae, mora_ms, transition_ms):
    """Turns the Morae of one breath into Segments."""
    # Fast speech shortens consonants, but less than vowels, to keep them clear
    speed = min(1.0, 0.4 + 0.6 * mora_ms / 200)
    segments = []
    for index, mora in enumerate(morae):
        if mora.consonant == "N":
            last = index + 1 == len(morae)
            labial = not last and morae[index + 1].consonant in LABIALS
            segments.append(Segment(
                round(mora_ms * (1 + mora.longer)), NASAL_M if labial else NASAL_N, volume=0.65,
                attack=0 if index else 30, release=12 if mora.stop else 60 if last else 0,
            ))
            if mora.stop:
                segments.append(Segment(STOP_MS))
            continue
        parts = _consonant_segments(mora, index == 0)
        if parts:
            # A consonant takes at most 60 % of its beat, so the tempo does not drag
            length = sum(part.ms for part in parts)
            ratio = min(speed, mora_ms * 0.6 / length)
            parts = [replace(part, ms=max(1, round(part.ms * ratio))) for part in parts]
        if mora.whisper and _is_voiceless(mora.consonant) and not mora.longer:
            parts = _whisper(mora, parts, mora_ms, index + 1 == len(morae))
            segments += _double(mora, parts, mora_ms) if mora.double and index else parts
            continue
        vowel_ms = mora_ms - sum(part.ms for part in parts) + round(mora_ms * mora.longer)
        # At the start of a breath, a stop needs no silence before it
        if index == 0 and parts and not (parts[0].mouth or parts[0].noise):
            del parts[0]
        segments += _double(mora, parts, mora_ms) if mora.double and index else parts
        segments.append(_vowel_segment(morae, index, vowel_ms, transition_ms))
        if mora.stop:
            segments.append(Segment(STOP_MS))
    return segments


def _whisper(mora, parts, mora_ms, last):
    """A vowel said with breath only, as す in です."""
    rest = mora_ms - sum(part.ms for part in parts)
    if mora.consonant in (*FRICATIVES, "ts", "ch"):
        # The breath of the consonant simply goes on
        noise = parts[-1]
        longer = replace(noise, ms=noise.ms + round(rest * 0.6), release=35)
        return [*parts[:-1], longer, Segment(mora_ms - sum(p.ms for p in parts[:-1]) - longer.ms)]
    breath = Segment(
        round(rest * 0.7), noise=_breath(VOWEL_MOUTHS[mora.vowel]), volume=0.1, release=25,
    )
    return [*parts, breath, Segment(rest - breath.ms)]


# Silence after a word that ends in っ, such as あっ
STOP_MS = 90


def _double(mora, parts, mora_ms):
    """The consonant after っ: for one beat the breath goes on, or the mouth stays closed."""
    ms = mora_ms * mora.double
    if mora.consonant in FRICATIVES:
        # っし makes the breath of し longer
        return [replace(parts[0], ms=parts[0].ms + ms), *parts[1:]]
    if parts and parts[0].mouth:
        # っど leaves a little voice in the closed mouth, then stops
        hum = round(ms * 0.4)
        return [
            Segment(hum, VOICE_BAR, volume=0.25, release=hum), Segment(ms - hum), *parts,
        ]
    return [Segment(ms), *parts]


# -------------------- Speaking, and the state at each moment --------------------

MAX_VOLUME = 127
# Steps of the mouth on its way to the next sound
BLEND_STEPS = 8
PITCH_STEP_CENTS = 10


def _state_at(segment, time):
    """(mouth, volume) at time milliseconds from the start of the segment."""
    mouth = segment.mouth
    volume = segment.volume
    rest = segment.ms - time
    for edge, distance in ((segment.enter, time), (segment.leave, rest)):
        if edge and distance < edge.ms:
            pull = 1 - math.sin(math.pi / 2 * distance / edge.ms)
            volume *= 1 - (1 - edge.volume) * pull
            weight = round(edge.depth * pull * BLEND_STEPS) / BLEND_STEPS
            if weight:
                mouth = replace(mouth, formants=blend(
                    mouth.formants, edge.mouth.formants, weight
                ))
    if segment.attack:
        volume *= min(1.0, time / segment.attack)
    if segment.release:
        volume *= min(1.0, rest / segment.release)
    return mouth, volume


# One period of the voice in slices. The volume falls from slice to slice.
SLICES = (0.25, 0.25, 0.5)
# How fast the sound of the mouth fades. 1 is natural
DECAY = 1.0
# Correction for each formant, from low to high
FORMANT_GAINS = (1.0, 2.0, 3.0, 3.0)
VOICE_PEAK = 100
# Breath is a triangle wave whose pitch jumps at random. Unlike the built-in noise (@3) it can
# have its peak anywhere, and that is what tells す from し and た from か.
HISS_STEP_MS = 1.0
HISS_GAIN = 1.6
# Share of the noise when it lies on top of the voice
MIXED_NOISE = 0.6
# How far the pitch jumps, as a share of the width of the peak
HISS_SPREAD = 0.75
# Strength of the voice behind the closed mouth (ば, だ, が, ざ)
VOICE_BAR_GAIN = 0.5


def _volume(value):
    return max(0, min(127, round(value)))


def _partials(mouth, count):
    """(pitch, strength at the start, speed of fading) for each formant."""
    partials = []
    for center, width, gain in zip(mouth.formants[:count], BANDWIDTHS, FORMANT_GAINS):
        freq = center * TRACT_SCALE
        # Height times width of a peak is its strength at the start of a period
        level = gain * width * abs(response(freq, mouth.formants)) / freq
        if mouth.dark:
            level /= 1 + (freq / mouth.dark) ** 2
        partials.append((freq, level, math.pi * width * DECAY / 1000))
    total = math.sqrt(sum(level ** 2 for _, level, _ in partials))
    return [(freq, level / total, decay) for freq, level, decay in partials]


def _pulse(freq, level, decay, ticks):
    """One period of the voice."""
    # The wave of @1 is short, so @1@0 sends the triangle wave back to its beginning
    code = [f"@1@0Y{_cents(freq)}"]
    start = 0
    share = 0.0
    for part in SLICES:
        share += part
        end = round(ticks * share)
        if end > start:
            middle = (start + end) / 2 / TICKS_PER_MS
            volume = _volume(level * math.exp(-decay * middle))
            code.append(f"V{volume}C{_length(end - start)}")
            start = end
    return "".join(code)


def _hiss(center, width, level, ticks, rng):
    """Noise around center (Hz), about as wide as width."""
    code = [f"@0V{_volume(level)}"]
    step = max(1, round(HISS_STEP_MS * TICKS_PER_MS))
    spread = width * HISS_SPREAD
    while ticks > 0:
        size = min(step, ticks)
        freq = max(100, center + rng.uniform(-spread, spread))
        code.append(f"Y{_cents(freq)}C{_length(size)}")
        ticks -= size
    return "".join(code)


def _noise_codes(peaks, level, ticks, rng):
    """The MML of each peak of a noise. Together they are as loud as level."""
    total = math.sqrt(sum(strength ** 2 for _, _, strength in peaks))
    return [
        _hiss(center, width, level * strength / total, ticks, rng)
        for center, width, strength in peaks
    ]


def _period_codes(mouth, noise, volume, ticks, rng):
    """The MML of each channel for one period. None for a silent channel."""
    codes = []
    if mouth:
        peak = VOICE_PEAK * volume
        if mouth.dark and mouth.dark <= 300:
            peak *= VOICE_BAR_GAIN
        partials = _partials(mouth, 2 if noise else CHANNELS)
        codes = [
            _pulse(freq, level * peak, decay, ticks) for freq, level, decay in partials
        ]
    if noise:
        # On top of a voice, the strongest peaks take the channels that are free
        peaks = sorted(noise, key=lambda p: -p[2])[:CHANNELS - len(codes)]
        level = 127 * HISS_GAIN * volume
        codes += _noise_codes(peaks, level * (MIXED_NOISE if mouth else 1), ticks, rng)
    return codes


# -------------------- Reading the characters --------------------

PAUSES = {
    "、": 200, "。": 400, " ": 200, "\n": 400, "…": 400, "?": 400, "!": 400,
    ":": 200, ";": 200, "―": 300, "—": 300, "–": 300,
}
# Marks that are skipped
SILENT = "・「」『』()[]【】〈〉《》\"'"
LONG_MARK = "ー"
# 〜 (U+301C), ～ (U+FF5E), 〰 (U+3030) and ~ are read alike
WAVE_MARKS = "〜～〰~∼"
SMALL_TSU = "っ"
# The sound before this mark is said with breath only (す in です)
WHISPER_MARK = "’"

# ー holds for one beat, 〜 for two
LONG_MORAE = 1
WAVE_MORAE = 2
# Speed (Hz) and depth (cents) of the wavering 〜
WAVE_RATE = 5.5
WAVE_DEPTH = 60

VOICED = dict(zip("かきくけこさしすせそたちつてとはひふへほ", "がぎぐげござじずぜぞだぢづでどばびぶべぼ"))


@dataclass(frozen=True)
class Unit:
    """One kana (きゃ, っ and ー count as one, too) or one mark.

    group, high: the accent. Units with the same group belong together, and those with high are high.
    high is None if the accent is not known
    word, kind: the number of the word, and what kind of word it is (labels.word_kind)
    """

    text: str
    whisper: bool = False
    group: int = 0
    high: bool | None = None
    word: int = 0
    kind: tuple = (None, None, None)


@dataclass(frozen=True)
class Phrase:
    """What is said in one breath. rise: the end goes up. tones: (group, high) for each kana."""

    morae: tuple
    rise: bool = False
    tones: tuple = ()


def normalize(text):
    """Turns katakana, half-width kana and full-width marks into hiragana and a few fixed marks."""
    for mark in WAVE_MARKS:
        text = text.replace(mark, WAVE_MARKS[0])
    # Half-width ﾃﾞ becomes one letter, デ, here
    text = unicodedata.normalize("NFKC", text)
    kept = []
    for char in text:
        if "ァ" <= char <= "ヶ":
            char = chr(ord(char) - 0x60)
        char = _SAME_MARKS.get(char, char)
        if char == "ゝ" and kept:
            char = kept[-1]
        elif char == "ゞ" and kept:
            char = VOICED.get(kept[-1], kept[-1])
        kept.append(char)
    return "".join(kept)


_SAME_MARKS = {"ヽ": "ゝ", "ヾ": "ゞ", "‥": "…", ",": "、", ".": "。", "，": "、", "．": "。", "\t": " ", "─": "―"}


def is_kana(char):
    """Hiragana, katakana, half-width kana or a repeat mark?"""
    return "ぁ" <= char <= "ゖ" or "ゝ" <= char <= "ゞ" or "ァ" <= char <= "ヶ" or char in "ヽヾ" or (
        "ｦ" <= char <= "ﾟ"
    )


def vowel_of(kana):
    """The vowel of a kana, or an empty string."""
    mora = KANA.get(normalize(kana))
    return mora.vowel if mora else ""


def split_units(text):
    """Cuts a string into (kana, said with breath only?)."""
    text = normalize(text)
    pieces = []
    position = 0
    while position < len(text):
        # Pairs such as きゃ come first
        size = 2 if text[position:position + 2] in KANA else 1
        piece = text[position:position + size]
        position += size
        if piece == WHISPER_MARK and pieces:
            pieces[-1] = (pieces[-1][0], True)
        else:
            pieces.append((piece, False))
    return pieces


def _is_topic(pieces, index):
    """Is this は read "wa", as in わたしは、 and こんにちは〜?"""
    if not index or pieces[index - 1] not in KANA or pieces[index - 1] == "は":
        return False
    after = index + 1
    while after < len(pieces) and pieces[after] in (LONG_MARK, WAVE_MARKS[0]):
        after += 1
    if after < len(pieces) and pieces[after] not in PAUSES:
        return False
    # In a short cry such as あは〜 it stays "ha"
    return after == index + 1 or index >= 4 and all(piece in KANA for piece in pieces[index - 4:index])


def units_as_written(text):
    """Reads kana just as they are written."""
    pieces = [piece for piece, _ in split_units(text)]
    units = []
    for index, piece in enumerate(pieces):
        if piece == "は" and _is_topic(pieces, index):
            piece = "わ"
        units.append(Unit(piece))
    return units


def parse_units(units, unread=None):
    """Turns Units into Phrases and silences (int, ms).

    unread: a list that receives the characters nobody could read
    """
    items = []
    morae = []
    tones = []
    double = 0

    def finish(rise=False):
        nonlocal morae, tones, double
        if morae and double:
            morae[-1] = replace(morae[-1], stop=True)
            del tones[-double:]
        if morae:
            known = all(high is not None for _, high in tones)
            items.append(Phrase(tuple(morae), rise, tuple(tones) if known else ()))
        morae, tones, double = [], [], 0

    for unit in units:
        kana = unit.text
        tone = (unit.group, unit.high)
        last = morae[-1] if morae else None
        if kana == LONG_MARK or kana == WAVE_MARKS[0]:
            # Where there is nothing to hold, at the start for example, nothing happens
            if last and not double:
                wave = kana != LONG_MARK
                count = WAVE_MORAE if wave else LONG_MORAE
                morae[-1] = replace(last, longer=last.longer + count, waver=last.waver or wave)
                tones += [tone] * count
        elif kana == SMALL_TSU:
            if last:
                double += 1
                tones.append(tone)
        elif kana in "ぁぃぅぇぉ" and last and not double and KANA[kana].vowel == last.vowel:
            # ねぇ and あぁ hold the sound before
            morae[-1] = replace(last, longer=last.longer + LONG_MORAE)
            tones.append(tone)
        elif kana in KANA:
            mora = KANA[kana]
            if double and not mora.consonant:
                # あっあ stops the voice in between
                morae[-1] = replace(last, stop=True)
                del tones[-double:]
                double = 0
            morae.append(replace(mora, double=double, whisper=unit.whisper))
            tones.append(tone)
            double = 0
        elif kana in PAUSES:
            finish(rise=kana == "?")
            items.append(PAUSES[kana])
        elif kana.isalnum() and unread is not None:
            unread.append(kana)
        # Other marks, such as ★ and ♪, are skipped
    finish()
    return items


# -------------------- Writing the MML --------------------

# How the pitch moves (semitones)
FALL = 2.5          # it sinks this much during one breath
HIGH = 5.0          # between high and low kana
STEP_DOWN = 0.75    # each hill after a fall is this much lower
LOWEST_HIGH = 2.0
RISE = 6.0          # up at the end of a question


def _tone_heights(tones):
    """The height of each kana (semitones)."""
    heights = []
    top = HIGH
    for index, (group, high) in enumerate(tones):
        if index and group != tones[index - 1][0]:
            before = [flag for number, flag in tones[:index] if number == tones[index - 1][0]]
            if True in before and not before[-1]:
                top = max(LOWEST_HIGH, top * STEP_DOWN)
        heights.append(top if high else 0.0)
    return heights


def _tone_points(phrase, lengths, mora_ms):
    """The pitch to aim at, as (time, semitones). Between them it moves smoothly."""
    heights = _tone_heights(phrase.tones)
    points = []
    begin = 0.0
    place = 0
    for index, (mora, ms) in enumerate(zip(phrase.morae, lengths)):
        double = mora.double if index else 0
        own = ms - (double + mora.longer) * mora_ms - (STOP_MS if mora.stop else 0)
        for size in [mora_ms] * double + [own] + [mora_ms] * mora.longer:
            points.append((begin + size * 0.5, heights[place]))
            begin += size
            place += 1
        begin += STOP_MS if mora.stop else 0
    return points


def _tone_at(points, time):
    if time <= points[0][0]:
        return points[0][1]
    for (left, low), (right, high) in zip(points, points[1:]):
        if time < right:
            share = 0.5 - 0.5 * math.cos(math.pi * (time - left) / (right - left))
            return low + (high - low) * share
    return points[-1][1]


def _pitch_at(time, total, mora_ms, note, intonation, rise, points):
    """The pitch (cents): it sinks slowly, with the accents on top, as in talking."""
    if points:
        offset = _tone_at(points, time) - HIGH / 2 - FALL * time / total
    else:
        # Without accents it goes up a little at the start and then down
        offset = 1.5 * (0.5 - 0.5 * math.cos(math.pi * min(1.0, time / mora_ms))) - 3.0 * time / total
    if rise:
        # A question goes up during the last 1.2 beats
        offset += RISE * max(0.0, 1 - (total - time) / (mora_ms * 1.2))
    value = 100 * (note - BASE_NOTE + offset * intonation)
    return round(value / PITCH_STEP_CENTS) * PITCH_STEP_CENTS


def _wavers(morae, segments_of, mora_ms):
    """The times (ms) in which 〜 wavers. segments_of holds the length of each kana."""
    spans = []
    begin = 0.0
    for mora, ms in zip(morae, segments_of):
        if mora.waver:
            spans.append((begin + mora_ms * 0.8, begin + ms))
        begin += ms
    return spans


def _waver_at(time, spans):
    for begin, end in spans:
        if begin <= time < end:
            fade = min(1.0, (time - begin) / 150)
            return WAVE_DEPTH * fade * math.sin(2 * math.pi * WAVE_RATE * (time - begin) / 1000)
    return 0.0


# A longer break than this ends a sentence
SENTENCE_MS = 400


def speak(tracks, units, *, note, intonation=1.0, mora_ms=150, volume=1.0, unread=None):
    """Adds Units to tracks and yields after each sentence. At last it returns whether it spoke."""
    items = parse_units(units, unread)
    # Even in fast speech, the mouth takes no more than one beat to move
    transition_ms = min(100, mora_ms)
    # A fixed seed: the same text always gives the same sound
    rng = random.Random(1)
    for index, item in enumerate(items):
        if isinstance(item, int):
            # No silence before the first and after the last word
            if 0 < index < len(items) - 1:
                tracks.rest(item)
                if item >= SENTENCE_MS:
                    yield
            continue
        _speak_phrase(tracks, item, note, intonation, mora_ms, transition_ms, volume, rng)
    return any(isinstance(item, Phrase) for item in items)


def _speak_phrase(tracks, phrase, note, intonation, mora_ms, transition_ms, volume, rng):
    segments = build_segments(phrase.morae, mora_ms, transition_ms)
    total = sum(segment.ms for segment in segments)
    lengths = [_mora_ms(phrase.morae, index, mora_ms) for index in range(len(phrase.morae))]
    # The first consonant is shorter, because the silence before it was left out
    lengths[0] += total - sum(lengths)
    spans = _wavers(phrase.morae, lengths, mora_ms)
    points = _tone_points(phrase, lengths, mora_ms) if phrase.tones else ()
    begin = 0
    for segment in segments:
        position = 0
        end = _ticks(segment.ms)
        while position < end:
            local = position / TICKS_PER_MS
            pitch = _pitch_at(begin + local, total, mora_ms, note, intonation, phrase.rise, points)
            pitch += round(_waver_at(begin + local, spans) / PITCH_STEP_CENTS) * PITCH_STEP_CENTS
            # Uneven periods make the voice rough, so the same pitch always gets the same length
            period = _ticks(1000 / midi_to_freq(BASE_NOTE + pitch / 100))
            ticks = min(period, end - position)
            middle = (position + ticks / 2) / TICKS_PER_MS
            mouth, loud = _state_at(segment, middle)
            noise = segment.noise or (mouth.noise if mouth else ())
            tracks.add(_period_codes(mouth, noise, loud * volume, ticks, rng), ticks)
            position += ticks
        begin += segment.ms


def _mora_ms(morae, index, mora_ms):
    """The length of one kana in ms, with ー, 〜 and っ."""
    mora = morae[index]
    ms = mora_ms + round(mora_ms * mora.longer) + (STOP_MS if mora.stop else 0)
    return ms + (mora_ms * mora.double if index else 0)
