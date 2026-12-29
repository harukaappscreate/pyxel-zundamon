"""Turns text with kanji into kana with accents.

SPDX-License-Identifier: MIT

jpreprocess (pip install jpreprocess) looks up readings and accents. This file does the rest:

- readings written by hand, 春香《はるか》, come first
- the marks of Aozora Bunko (｜, ［＃…］, ／＼ and so on) are tidied away
- each kana gets its height, high or low (橋 "bridge" and 箸 "chopsticks" differ only in that)
"""

import functools
import re
from dataclasses import dataclass, replace

from . import japanese
from .labels import word_kind

INSTALL_HELP = (
    "Kanji needs jpreprocess: pip install jpreprocess\n"
    "Without it, write in kana, or add the reading like this: 春香《はるか》"
)


# -------------------- Kinds of characters --------------------

def is_kanji(char):
    return (
        "一" <= char <= "鿿" or "㐀" <= char <= "䶿" or "豈" <= char <= "﫿"
        or "\U00020000" <= char <= "\U0003ffff" or char in "々仝〆〇"
    )


def _kind(char):
    """The kind of a character, to find how far back a 《reading》 reaches."""
    if is_kanji(char) or char == "ヶ":
        return "kanji"
    if "ぁ" <= char <= "ゖ" or char in "ゝゞ":
        return "hiragana"
    if "ァ" <= char <= "ヺ" or char in "ーヽヾ":
        return "katakana"
    if char.isalnum() and ord(char) < 0x3000 or "Ａ" <= char <= "ｚ":
        return "latin"
    return None


# -------------------- Readings and the marks of Aozora Bunko --------------------

@dataclass(frozen=True)
class Ruby:
    """The characters from begin to end are read as kana."""

    begin: int
    end: int
    kana: str


_NOTE = re.compile(r"［＃[^］]*］")
_GAIJI = re.compile(r"※［＃[^］]*］(?:《([^》]*)》)?")
_RUBY = re.compile(r"《([^》\n]*)》")
_ACCENTED = re.compile(r"〔([^〕]*)〕")
_RULE = re.compile(r"^-{20,}\s*$", re.MULTILINE)
_REPEAT = re.compile(r"([ぁ-ゖァ-ヺー]{2})／(″?)＼")


def strip_aozora(text):
    """Removes the notes at the start and the record at the end of an Aozora Bunko file."""
    if "【テキスト中に現れる記号について】" in text:
        rules = list(_RULE.finditer(text))
        if len(rules) >= 2:
            text = text[:rules[0].start()] + text[rules[1].end():]
    footer = re.search(r"^底本：", text, re.MULTILINE)
    return text[:footer.start()] if footer else text


def _is_reading(kana):
    marks = japanese.LONG_MARK + japanese.WAVE_MARKS + "・"
    return bool(kana) and all(japanese.is_kana(c) or c in marks for c in kana)


def _voice(kana):
    return japanese.VOICED.get(kana[0], kana[0]) + kana[1:]


def read_marks(text):
    """Tidies readings and marks away and returns (text, list of Ruby)."""
    text = strip_aozora(text)
    # Of a kanji that is only described, the reading is used if there is one
    text = _GAIJI.sub(lambda found: found[1] or "", text)
    text = _NOTE.sub("", text)
    text = _ACCENTED.sub(r"\1", text)
    text = _REPEAT.sub(lambda found: found[1] + (_voice(found[1]) if found[2] else found[1]), text)

    plain = ""
    rubies = []
    position = 0
    for found in _RUBY.finditer(text):
        plain += text[position:found.start()]
        position = found.end()
        if not _is_reading(found[1]):
            # 《》 around something else are ordinary brackets
            plain += found[1]
            continue
        bar = plain.rfind("｜")
        floor = max(rubies[-1].end if rubies else 0, plain.rfind("\n") + 1)
        if bar >= floor:
            plain = plain[:bar] + plain[bar + 1:]
            begin = bar
        else:
            begin = len(plain)
            kind = _kind(plain[-1]) if plain else None
            while kind and begin > floor and _kind(plain[begin - 1]) == kind:
                begin -= 1
        if begin == len(plain):
            continue
        if _kind(plain[begin]) == "latin":
            # A reading over Latin letters replaces them now, or they would be read as English
            plain = plain[:begin] + found[1]
        else:
            rubies.append(Ruby(begin, len(plain), found[1]))
    return (plain + text[position:]).replace("｜", ""), rubies


def apply_rubies(text, rubies):
    """Replaces characters by their readings."""
    parts = []
    position = 0
    for ruby in rubies:
        parts += [text[position:ruby.begin], ruby.kana]
        position = ruby.end
    return "".join(parts) + text[position:]


# -------------------- Reading kanji --------------------

@dataclass(frozen=True)
class Word:
    """One word.

    pron: the sound in katakana. A kana before ’ is said with breath only
    accent: the voice falls after this kana. 0: it does not fall
    chained: said in one go with the word before
    kind: numbers for the kind of the word (labels.word_kind)
    """

    surface: str
    pos: str
    pron: str
    accent: int
    size: int
    chained: bool
    kind: tuple = (None, None, None)


@functools.lru_cache(maxsize=1)
def jpreprocess_reader():
    """Uses jpreprocess for Python. Returns a function from a string to a list of Word."""
    try:
        import jpreprocess
    except ImportError as error:
        raise RuntimeError(INSTALL_HELP) from error
    # jpreprocess fetches the dictionary from its author's site the first time
    engine = jpreprocess.jpreprocess()

    def read(text):
        return [
            Word(w["string"], w["pos"], w["pron"], w["acc"], w["mora_size"], w["chain_flag"] == 1, word_kind(
                ",".join(w[name] for name in ("pos", "pos_group1", "pos_group2", "pos_group3")), w["ctype"], w["cform"]))
            for w in engine.run_frontend(text)
        ]

    return read


def words_from_csv(lines):
    """Reads the lines, one for each word, that the browser part (folder kanji) returns."""
    words = []
    for line in lines.splitlines():
        row = line.split(",")
        accent, _, size = row[10].partition("/")
        kind = word_kind(",".join(row[1:5]), row[5], row[6])
        words.append(Word(row[0], row[1], row[9], int(accent), int(size or 0), row[12] == "1", kind))
    return words


# -------------------- From sentences to kana and accents --------------------

_TIME = re.compile(r"(?<![\d:：])(\d{1,2})[:：](\d{2})(?![\d:：])")
_SENTENCES = re.compile(r"[^。！？!?\n]*[。！？!?\n]*")
# The 〜 in 10時〜12時
_FROM = re.compile(r"(?<=[\d一-鿿])[〜～](?=[\d])")
# A word put in place of the English before it
_STAND_IN = "林檎"
_JOINED = ("助詞", "助動詞")


def _clock(found):
    hour, minute = found.groups()
    return f"{hour}時" + (f"{int(minute)}分" if int(minute) else "")


def to_units(text, rubies, reader, after_english=False):
    """Turns a Japanese text into japanese.Unit.

    after_english: English comes right before it (は in Pyxelは)
    """
    units = []
    for found in _SENTENCES.finditer(text):
        sentence = found[0]
        if not sentence.strip():
            units += [japanese.Unit(char) for char in japanese.normalize(sentence)]
            continue
        inside = [
            replace(ruby, begin=ruby.begin - found.start(), end=ruby.end - found.start())
            for ruby in rubies if found.start() <= ruby.begin and ruby.end <= found.end()
        ]
        units += _read_sentence(sentence, inside, reader, after_english)
        after_english = False
    return units


def _tidy(text, rubies):
    """Tidies numbers and so on. The length changes, so a reading remembers its characters."""
    marks = [(text[ruby.begin:ruby.end], text[:ruby.begin].count(text[ruby.begin:ruby.end]), ruby.kana)
             for ruby in rubies]
    text = text.translate(_WIDE_DIGITS)
    text = _TIME.sub(_clock, text)
    text = _FROM.sub("から", text)
    return text, marks


_WIDE_DIGITS = str.maketrans("０１２３４５６７８９", "0123456789")


def _read_sentence(text, rubies, reader, after_english):
    text, marks = _tidy(text, rubies)
    stand_in = _STAND_IN if after_english and _joins(text) else ""

    def analyse(sentence):
        # 〜 hides where words end, so it is taken out and put back later
        plain, waves = _take_waves(stand_in + sentence)
        return _join_after_quotes(_fix_nani(reader(plain))), waves

    words, waves = analyse(text)
    words = _use_rubies(words, marks, reader)
    if words is None:
        # If a reading ends inside a word, write it as kana and read again
        for base, nth, kana in reversed(marks):
            text = _replace_nth(text, base, nth, kana)
        words, waves = analyse(text)
    units = _with_tones(_put_waves(words, waves))
    if stand_in:
        # Drop the three kana of the stand-in (りんご)
        del units[:3]
    return units


def _take_waves(text):
    """Returns the text without 〜, and where they were."""
    plain = ""
    places = []
    for char in text:
        if char in japanese.WAVE_MARKS:
            places.append(len(plain))
        else:
            plain += char
    return plain, places


def _put_waves(words, places):
    """Puts the 〜 back, now into the sounds."""
    words = list(words)
    # From the end, so that the other places do not move
    for place in reversed(places):
        end = 0
        for index, word in enumerate(words):
            begin, end = end, end + len(word.surface)
            if begin < place <= end:
                at = len(word.pron)
                if place < end and all(japanese.is_kana(c) or c == "ー" for c in word.surface):
                    # Inside a word: count as many kana in the sound
                    left = place - begin
                    at = 0
                    while left or word.pron[at:at + 1] == "’":
                        left -= word.pron[at] != "’"
                        at += 1
                words[index] = replace(word, pron=word.pron[:at] + "〜" + word.pron[at:])
                break
    return words


def _joins(text):
    char = text.lstrip()[:1]
    return text[:1] == char and (japanese.is_kana(char) or is_kanji(char))


def _replace_nth(text, base, nth, kana):
    position = -1
    for _ in range(nth + 1):
        position = text.find(base, position + 1)
    return text if position < 0 else text[:position] + kana + text[position + len(base):]


def _fix_nani(words):
    """Reads 何 in 何の and 何でも as ナン."""
    result = list(words)
    for index, (word, after) in enumerate(zip(words, words[1:])):
        if word.surface == "何" and word.pron == "ナニ" and after.pron[:1] in tuple("トドダデナノ"):
            result[index] = replace(word, pron="ナン")
    return result


def _join_after_quotes(words):
    """Joins と in 「はい」と to the word before the bracket."""
    result = []
    for word in words:
        if (word.pos in _JOINED and not word.chained and len(result) >= 2
                and result[-1].surface in tuple(japanese.SILENT) and result[-2].pos != "記号"):
            word = replace(word, chained=True, accent=0)
        result.append(word)
    return result


def _katakana(text):
    return "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c for c in text)


def _sounding(kana):
    """Turns a reading written by hand into its sound: おう to オー, えい to エー"""
    kana = _katakana(japanese.normalize(kana))
    result = ""
    for char in kana:
        vowel = japanese.vowel_of(result[-1:]) if result else ""
        if char == "ウ" and vowel in ("o", "u") or char == "イ" and vowel == "e":
            char = "ー"
        result += char
    return result


def _size(pron):
    return sum(1 for char in pron if char not in "’ァィゥェォャュョヮ")


def _find(words, base, nth):
    """Finds the words that hold the nth base, and the characters that stick out on both sides."""
    whole = "".join(word.surface for word in words)
    begin = -1
    for _ in range(nth + 1):
        begin = whole.find(base, begin + 1)
        if begin < 0:
            return None
    end = begin + len(base)
    first = position = 0
    while position + len(words[first].surface) <= begin:
        position += len(words[first].surface)
        first += 1
    head = whole[position:begin]
    last = first
    position += len(words[first].surface)
    while position < end:
        last += 1
        position += len(words[last].surface)
    return first, last, head, whole[end:position]


def _use_rubies(words, marks, reader):
    """Uses the readings written by hand as the sound of the words. None if that is impossible."""
    words = list(words)
    for base, nth, kana in marks:
        found = _find(words, base, nth)
        if not found:
            return None
        first, last, head, tail = found
        if not all(japanese.is_kana(char) for char in head + tail):
            return None
        head, tail = _katakana(head), _katakana(tail)
        pron = head + _sounding(kana) + tail
        old = "".join(word.pron for word in words[first:last + 1]).replace("’", "")
        if old in (pron, head + _katakana(kana) + tail):
            continue
        size = _size(pron)
        accent = words[first].accent
        alone = reader(head + kana + tail)
        if len(alone) == 1 and _size(alone[0].pron) == size:
            accent, pron = alone[0].accent, alone[0].pron
        elif last > first or size != words[first].size:
            accent = 0
        words[first:last + 1] = [replace(
            words[first], surface="".join(word.surface for word in words[first:last + 1]),
            pron=pron, accent=accent, size=size,
        )]
    return words


def _with_tones(words):
    """Turns accents into high and low for each kana."""
    units = []
    group = 0
    index = 0
    while index < len(words):
        word = words[index]
        if not _speakable(word.pron):
            units += [japanese.Unit(char) for char in japanese.normalize(word.surface) if char not in japanese.KANA]
            index += 1
            continue
        last = index + 1
        while last < len(words) and words[last].chained and _speakable(words[last].pron):
            last += 1
        kana = [(text, whisper, index + number, w.kind) for number, w in enumerate(words[index:last])
                for text, whisper in japanese.split_units(w.pron)]
        accent = words[index].accent
        # From the second kana on it is high, and after the accent it is low
        count = 0
        for text, whisper, number, kind in kana:
            if not count and text in (japanese.LONG_MARK, "〜") and units and units[-1].high is not None:
                # Hold the end of the word before
                units.append(replace(units[-1], text=text, whisper=False))
                continue
            # 〜 does not count when looking for the accent
            count += text != "〜"
            high = count == 1 if accent == 1 else count > 1 and (accent == 0 or count <= accent)
            units.append(japanese.Unit(text, whisper, group, high, number, kind))
        group += 1
        index = last
    return units


def _speakable(pron):
    return any(char in japanese.KANA for char in japanese.normalize(pron)) or pron[:1] in tuple("ーッ〜")
