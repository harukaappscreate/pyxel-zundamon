"""Readings that the dictionary gets wrong, and English words."""

import pytest

from pyxel_voice import reading
from zundamon import prosody, words


@pytest.fixture(scope="module")
def say(reader):
    read = prosody.know_the_name(words.corrected(reader))

    def result(text):
        plain, rubies = reading.read_marks(words.english(text))
        return "".join(unit.text for unit in reading.to_units(plain, rubies, read, False)).translate(
            {number: number - 0x60 for number in range(ord("ァ"), ord("ヶ") + 1)})
    return result


@pytest.mark.parametrize("text, sound", [
    ("ぼくはずんだもんなのだ", "ぼくわずんだもんなのだ"),
    ("明後日また来るのだ", "あさってまたくるのだ"),
    ("カレーが辛い", "かれーがからい"),
    ("仕事が辛くなった", "しごとがつらくなった"),
    ("市場で野菜を買う", "いちばでやさいをかう"),
    ("株式市場が下がった", "かぶしきしじょーがさがった"),
    ("宝物を見つけた", "たからものをみつけた"),
])
def test_japanese(say, text, sound):
    assert say(text) == sound


@pytest.mark.parametrize("text, kana", [
    ("GitHubとPython", "ギットハブとパイソン"),
    ("game over", "ゲームオーバー"),
    ("NOと言う", "NOと言う"),
    ("AIとUSB", "AIとUSB"),
    ("gamepad", "gamepad"),
])
def test_english(text, kana):
    assert words.english(text) == kana
