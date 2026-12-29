"""Describes every sound of a Japanese sentence for an HTS voice ("full-context labels").

SPDX-License-Identifier: MIT

A label looks like this (the o in 今日は):

    ky^o-o+w=a/A:0+2+2/B:xx-xx_xx/C:02_xx+xx/D:24+xx_xx/E:... /K:1+2-12

It holds the neighbours of the sound, the accent, the kind of the word and the place in the
sentence. The form is the one of Open JTalk and jpreprocess, which the voice Mei was made with.
"""

from dataclasses import dataclass, field

from . import japanese

# The consonant of each kana, as the voice calls it. The vowel comes from japanese.KANA
_CONSONANTS = {
    "k": "かきくけこゕゖ", "g": "がぎぐげご", "s": "さすせそ すぃ", "z": "ざずぜぞづ ずぃ", "t": "たてと てぃ とぅ",
    "d": "だでど でぃ どぅ", "n": "なにぬねの", "h": "はへほひ", "b": "ばびぶべぼ", "p": "ぱぴぷぺぽ", "m": "まみむめも",
    "r": "らりるれろ", "w": "わゎ うぃ うぇ うぉ", "y": "やゆよゃゅょ いぇ", "sh": "し しゃ しゅ しょ しぇ",
    "j": "じぢ じゃ じゅ じょ じぇ", "ch": "ち ちゃ ちゅ ちょ ちぇ", "ts": "つ つぁ つぃ つぇ つぉ", "f": "ふ ふぁ ふぃ ふぇ ふぉ",
    "ky": "きゃ きゅ きょ きぇ", "gy": "ぎゃ ぎゅ ぎょ ぎぇ", "ny": "にゃ にゅ にょ にぇ", "hy": "ひゃ ひゅ ひょ ひぇ ふゅ",
    "by": "びゃ びゅ びょ びぇ ゔゅ", "py": "ぴゃ ぴゅ ぴょ ぴぇ", "my": "みゃ みゅ みょ みぇ", "ry": "りゃ りゅ りょ りぇ",
    "v": "ゔ ゔぁ ゔぃ ゔぇ ゔぉ", "kw": "くゎ くぁ くぃ くぇ くぉ", "gw": "ぐゎ ぐぁ ぐぃ ぐぇ ぐぉ", "ty": "てゅ", "dy": "でゅ",
}


def _table():
    table = {}
    for consonant, kana in _CONSONANTS.items():
        for part in kana.split():
            pairs = [part] if part in japanese.KANA else list(part)
            table.update(dict.fromkeys(pairs, consonant))
    return table


CONSONANT = _table()

# The kinds of words, as numbers of the voice. The first line that fits counts
_POS = (
    ("感動詞", 9), ("名詞,形容動詞語幹", 19), ("名詞,接尾", 15), ("形容詞,接尾", 15), ("動詞,接尾", 15), ("形容詞", 1),
    ("助詞,格助詞", 13), ("助詞,係助詞", 24), ("助詞,終助詞", 14), ("助詞,接続助詞", 12), ("助詞,副助詞,", 11),
    ("助詞", 23), ("助動詞", 10), ("接続詞", 8), ("接頭詞", 16), ("名詞,代名詞", 4), ("動詞,非自立", 17), ("動詞", 20),
    ("副詞", 6), ("名詞,サ変接続", 3), ("名詞,固有名詞", 18), ("名詞,数", 5), ("名詞,非自立", 22), ("名詞", 2),
    ("連体詞", 7), ("フィラー", 25),
)
_CTYPE = (
    ("カ変", 5), ("サ変", 4), ("ラ変", 6), ("一段", 3), ("形容詞", 7), ("五段", 1), ("四段", 6), ("特殊", 7),
    ("下二", 6), ("上二", 6), ("不変化", 6), ("文語", 6),
)
_CFORM = (
    ("ガル接続", 6), ("仮定", 4), ("音便基本形", 2), ("基本形", 2), ("現代基本形", 2), ("文語基本形", 2), ("未然", 0),
    ("命令", 5), ("体言接続", 3), ("連用", 1),
)


def word_kind(pos, ctype, cform):
    """The three numbers for a word. pos: "名詞,一般,*,*", ctype: "五段・ラ行", cform: "連用形" """
    def look(table, text):
        return next((number for start, number in table if (text + ",").startswith(start)), None)
    return look(_POS, pos), look(_CTYPE, ctype), look(_CFORM, cform)


@dataclass
class _Mora:
    sounds: tuple
    waver: bool = False


@dataclass
class _Word:
    kind: tuple
    morae: list = field(default_factory=list)


@dataclass
class _Phrase:
    """Words said with one accent. fall: the voice falls after this mora, 0: it does not."""

    words: list = field(default_factory=list)
    heights: list = field(default_factory=list)
    question: bool = False

    @property
    def size(self):
        return sum(len(word.morae) for word in self.words)

    @property
    def fall(self):
        """The accent, in the way of the labels: without a fall it is the last mora."""
        for index, (high, after) in enumerate(zip(self.heights, self.heights[1:])):
            if high and not after:
                return index + 1
        return self.size


def _vowel(mora):
    return mora.sounds[-1]


def breath_groups(units, unread=None):
    """Sorts Units into sentences, breath groups, phrases with one accent, words and morae.

    Returns a list of (breath groups of a sentence, pause after it in ms).
    """
    sentences, groups, phrases = [], [], []
    before = word = None

    def end_group(question=False):
        nonlocal phrases, before
        if phrases:
            phrases[-1].question = question
            groups.append(phrases)
        phrases, before = [], None

    for unit in units:
        kana = unit.text
        known = unit.high is not None
        phrase = phrases[-1] if phrases else None
        last = phrase.words[-1].morae[-1] if phrase else None
        if kana in japanese.PAUSES:
            pause = japanese.PAUSES[kana]
            end_group(kana == "?")
            if groups and pause >= japanese.SENTENCE_MS:
                sentences.append((groups, pause))
                groups = []
            continue
        longer = kana == japanese.LONG_MARK or kana in "ぁぃぅぇぉ" and last and (
            _vowel(last).lower() == japanese.KANA[kana].vowel)
        wave = kana == japanese.WAVE_MARKS[0]
        if longer or wave:
            # Where there is nothing to hold, at the start for example, nothing happens
            morae = [_Mora((_vowel(last),), wave)] * (japanese.WAVE_MORAE if wave else 1) if last else []
        elif kana == japanese.SMALL_TSU:
            morae = [_Mora(("cl",))]
        elif kana == "ん":
            morae = [_Mora(("N",))]
        elif kana in japanese.KANA:
            vowel = japanese.KANA[kana].vowel
            consonant = CONSONANT.get(kana)
            vowel = vowel.upper() if unit.whisper else vowel
            morae = [_Mora((consonant, vowel) if consonant else (vowel,))]
        else:
            if kana.isalnum() and unread is not None:
                unread.append(kana)
            continue
        if not morae:
            continue
        joins = phrase and (longer or wave or (unit.group == before if known else before is None))
        if not joins:
            phrase = _Phrase()
            phrases.append(phrase)
        if not phrase.words or not (longer or wave) and unit.word != word:
            phrase.words.append(_Word(unit.kind))
            word = unit.word
        phrase.words[-1].morae += morae
        # Without a known accent the voice stays up from the second mora on
        high = unit.high if known else phrase.size > 1
        phrase.heights += [high] * len(morae)
        before = unit.group if known else None
    end_group()
    if groups:
        sentences.append((groups, 0))
    return sentences


def _clamp(value, top):
    return max(-top, min(top, value)) if value < 0 else min(top, value)


def _of_word(word):
    return ["xx" if number is None else f"{number:02}" if place == 0 else str(number)
            for place, number in enumerate(word.kind)] if word else ["xx"] * 3


def _of_phrase(phrase):
    return f"{_clamp(phrase.size, 49)}_{_clamp(phrase.fall, 49)}"


def _around(items, index):
    return items[index - 1] if index else None, items[index + 1] if index + 1 < len(items) else None


def make_labels(groups):
    """Returns the labels of one sentence, and the _Mora of each (None for silence)."""
    size = [sum(phrase.size for phrase in group) for group in groups]
    phrases = [(number, phrase) for number, group in enumerate(groups) for phrase in group]
    words = [(number, word) for number, (_, phrase) in enumerate(phrases) for word in phrase.words]
    whole = f"/K:{_clamp(len(groups), 19)}+{_clamp(len(phrases), 49)}-{_clamp(sum(size), 199)}"
    sounds = []

    def group_text(number):
        if not 0 <= number < len(groups):
            return "xx_xx"
        return f"{_clamp(len(groups[number]), 49)}_{_clamp(size[number], 99)}"

    def neighbour(phrase, pause):
        """A phrase next to this one. The last number is 0 if there is a pause between them, else 1."""
        if phrase is None:
            return "xx_xx{}xx_xx", "xx"
        return _of_phrase(phrase) + "{}" + f"{int(phrase.question)}_xx", "xx" if pause is None else str(int(not pause))

    def silence(name, number):
        """A pause before the group with this number."""
        left = next((p for n, p in reversed(phrases) if n < number), None)
        right = next((p for n, p in phrases if n >= number), None)
        b = _of_word(left.words[-1] if left else None)
        d = _of_word(right.words[0] if right else None)
        if len(words) == 1:
            b = d = ["xx"] * 3
        e, _ = neighbour(left, None)
        g, _ = neighbour(right, None)
        sounds.append((name, None, (
            f"/A:xx+xx+xx/B:{b[0]}-{b[1]}_{b[2]}/C:xx_xx+xx/D:{d[0]}+{d[1]}_{d[2]}/E:{e.format('!')}-xx"
            f"/F:xx_xx#xx_xx@xx_xx|xx_xx/G:{g.format('%')}_xx/H:{group_text(number - 1)}"
            f"/I:xx-xx@xx+xx&xx-xx|xx+xx/J:{group_text(number)}{whole}")))

    silence("sil", 0)
    phrase_number = word_number = done = 0
    for number, group in enumerate(groups):
        if number:
            silence("pau", number)
        inside = 0
        for place, phrase in enumerate(group):
            left, right = _around(phrases, phrase_number + place)
            e, before = neighbour(left and left[1], left and left[0] != number)
            g, after = neighbour(right and right[1], right and right[0] != number)
            f = (f"{_of_phrase(phrase)}#{int(phrase.question)}_xx@{_clamp(place + 1, 49)}_"
                 f"{_clamp(len(group) - place, 49)}|{_clamp(inside + 1, 99)}_{_clamp(size[number] - inside, 99)}")
            count = 0
            for word in phrase.words:
                b, d = (_of_word(near and near[1]) for near in _around(words, word_number))
                c = _of_word(word)
                for mora in word.morae:
                    count += 1
                    text = (
                        f"/A:{_clamp(count - phrase.fall, 49)}+{_clamp(count, 49)}+{_clamp(phrase.size - count + 1, 49)}"
                        f"/B:{b[0]}-{b[1]}_{b[2]}/C:{c[0]}_{c[1]}+{c[2]}/D:{d[0]}+{d[1]}_{d[2]}"
                        f"/E:{e.format('!')}-{before}/F:{f}/G:{g.format('%')}_{after}"
                        f"/H:{group_text(number - 1)}/I:{_clamp(len(group), 49)}-{_clamp(size[number], 99)}"
                        f"@{_clamp(number + 1, 19)}+{_clamp(len(groups) - number, 19)}"
                        f"&{_clamp(phrase_number + 1, 49)}-{_clamp(len(phrases) - phrase_number, 49)}"
                        f"|{_clamp(done + 1, 199)}+{_clamp(sum(size) - done, 199)}/J:{group_text(number + 1)}{whole}")
                    sounds += [(sound, mora, text) for sound in mora.sounds]
                word_number += 1
            inside += phrase.size
        phrase_number += len(group)
        done += size[number]
    silence("sil", len(groups))

    names = ["xx", "xx", *(name for name, _, _ in sounds), "xx", "xx"]
    return [
        "{}^{}-{}+{}={}".format(*names[index:index + 5]) + text for index, (_, _, text) in enumerate(sounds)
    ], [mora for _, mora, _ in sounds]
