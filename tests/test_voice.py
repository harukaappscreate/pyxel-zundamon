"""From a text to MML, with the solver as a library of this computer."""

import re

import numpy as np
import pytest
from conftest import ROOT

import zundamon
from pyxel_voice import japanese, labels
from pyxel_voice.sound import make_sounds
from zundamon import burst, mml, prosody, table

TEXT = "今日は、いっしょに遊ぶのだ？"


def rows(text, reader, unread=None):
    return list(prosody.sentences(text, reader, unread))


def test_question_and_pause(reader, voice):
    row, = rows(TEXT, reader)
    assert [beat.vowel for beat in row].count("pau") == 1
    assert row[-1].rises and row[-1].vowel == "a"
    (sounds, pitch, loudness), = prosody.plan(row, voice.speaking)
    assert len(pitch) == len(loudness) == sum(inside + after for *_, inside, after in sounds)
    assert (np.exp(pitch) > 129).all() and (np.exp(pitch) < 901).all()
    end = len(pitch) - prosody.EDGE
    assert pitch[end - 4:end].mean() > pitch[end - 60:end - 30].mean(), "the end of a question goes up"


def test_accent(reader, voice):
    """箸 begins high, 橋 begins low."""
    def first(text):
        row, = rows(text, reader)
        (sounds, pitch, _), = prosody.plan(row, voice.speaking)
        begin = sounds[0][3] + sounds[1][2]
        return pitch[begin:begin + sounds[1][3]].mean()
    assert first("箸を持つ") > first("橋を渡る") + 0.05


def test_speed_and_intonation(reader, voice):
    row, = rows(TEXT, reader)
    normal, fast, flat = (next(iter(prosody.plan(row, voice.speaking, **style)))[1]
                          for style in ({}, {"speed": 1.5}, {"intonation": 0.0}))
    assert 0.6 < len(fast) / len(normal) < 0.8
    assert np.ptp(flat) < 1e-9


def test_long_sentences_are_cut(reader, voice):
    row, = rows("ずんだもちを食べて、お茶を飲んで、本を読んで、歌を歌って、みんなで公園へ行って、それから帰るのだ", reader)
    parts = list(prosody.plan(row, voice.speaking))
    assert len(parts) > 1
    spoken = sum(vowel != "pau" for sounds, *_ in parts for _, vowel, *_ in sounds)
    assert spoken == sum(beat.vowel != "pau" for beat in row)


def test_every_sound_is_in_the_table(voice):
    sounds = {(labels.CONSONANT.get(kana, ""), mora.vowel) for kana, mora in japanese.KANA.items() if mora.vowel}
    for level in range(len(table.LEVELS)):
        for left in ("pau", "a", "i", "u", "e", "o", "N", "cl", "dev"):
            for consonant, vowel in sounds:
                assert len(voice.table.unit(level, (left, consonant, vowel))) == 6


@pytest.mark.parametrize("channels", [1, 2, 3, 4])
def test_mml(reader, voice, solver, channels):
    unread = []
    style = zundamon.Style(channels=channels)
    pieces = zundamon.build_mml(TEXT, voice, solver, reader, style, unread)
    assert len(pieces) == channels and not unread
    assert all(piece.startswith(mml.HEADER) for piece in pieces)
    assert pieces == zundamon.build_mml(TEXT, voice, solver, reader, style), "the same text gives the same MML"
    assert len({round(sound.total_sec(), 5) for sound in make_sounds(pieces)}) == 1, "all channels are equally long"
    # Every wave is followed by the tiny note, so that the next one starts at its beginning
    for piece in pieces:
        assert piece.count("@1@0") <= piece.count(mml.TINY)
        assert set(re.findall(r"@\d+", piece)) == {"@0", "@1"}, "only the triangle wave (@1 starts it from its beginning)"


def test_four_channels_are_the_usual(reader, voice, solver):
    four = zundamon.build_mml("ずんだもんなのだ", voice, solver, reader)
    assert len(four) == 4
    assert four == zundamon.build_mml("ずんだもんなのだ", voice, solver, reader, zundamon.Style(channels=4))
    one, = zundamon.build_mml("ずんだもんなのだ", voice, solver, reader, zundamon.Style(channels=1))
    assert len(one) < sum(map(len, four)) / 3
    # The settings do not mix, whichever was used before
    assert four == zundamon.build_mml("ずんだもんなのだ", voice, solver, reader)
    for wrong in (0, 5, 1.5, "2"):
        with pytest.raises(ValueError, match="channels"):
            zundamon.Style(channels=wrong)


def test_fades(voice, solver):
    """solver.c and mml.py have to mean the same by the number of a fade, and the short ones are for high waves."""
    source = (ROOT / "solver" / "solver.c").read_text(encoding="utf-8")
    assert int(re.search(r"#define SHAPES (\d+)", source)[1]) == len(mml.SHAPES)
    count = 200
    pitch = np.linspace(200, 500, count, dtype=np.float32)
    colour = np.full((count, table.COLOUR), -3, np.float32)
    colour[:, 30:] = -4
    breath = np.full((count, table.BREATH), -9, np.float32)
    for channels in range(5):
        _, keys, volumes = solver(colour, breath, np.ones(count, np.float32), pitch, table.FRAME_MS, channels)
        waves = [(key[2 * c], key[2 * c + 1], c) for key in keys for c in range(4) if key[2 * c + 1] != mml.QUIET]
        assert waves and max(c for _, _, c in waves) < (channels or 4)
        assert max(kind for _, kind, _ in waves) < (len(mml.SHAPES) if channels else 8)
        assert all(mml.CLOCK / 32 / divisor >= 1800 for divisor, kind, _ in waves if kind >= 8)


def test_pyxel_accepts_the_mml(reader, voice, solver, tmp_path):
    pytest.importorskip("pyxel")
    from pyxel_voice.sound import save_wav

    pieces = zundamon.build_mml("こんにちは", voice, solver, reader)
    save_wav(pieces, str(tmp_path / "voice.wav"))
    assert (tmp_path / "voice.wav").stat().st_size > 10_000


def test_nothing_to_speak(reader, voice, solver):
    with pytest.raises(ValueError, match="nothing to speak"):
        zundamon.build_mml("★♪", voice, solver, reader)


@pytest.mark.parametrize("channels", [1, 2, 3, 4])
def test_clicks_are_copies(reader, voice, solver, channels):
    """The t of とおい is made of short notes that end where the voice begins, and all channels stay equally long."""
    row, = rows("遠い星", reader)
    (sounds, pitch, loudness), = prosody.plan(row, voice.speaking)
    colour, breath, voiced = table.sentence(voice.table, sounds, pitch, loudness)
    waves = solver(colour, breath, voiced, np.exp(pitch).astype(np.float32), table.FRAME_MS, channels)
    clicks = burst.place(voice.bursts, sounds, table.FRAME_MS * mml.TICKS_PER_MS, *waves, channels=channels)
    ticks = waves[0]
    starts = np.cumsum([0, *ticks])
    end = (sounds[0][3] + sounds[1][2]) * table.FRAME_MS * mml.TICKS_PER_MS
    first, (after, notes) = min(clicks.items())
    assert starts[first] < end < starts[after] + 6 * mml.TICKS_PER_MS
    assert all(sum(count for count, _, _ in wave) == sum(ticks[first:after]) for wave in notes)
    assert max(count for wave in notes for count, _, level in wave if level) < 4 * mml.TICKS_PER_MS
    assert any(wave[-1][2] for wave in notes), "no silence before the voice"
    for volume in (1.0, 0.3, 0.01):
        sounds_made = make_sounds(mml.write(*waves, volume, clicks=clicks, channels=channels))
        assert len({round(sound.total_sec(), 5) for sound in sounds_made}) == 1


def test_a_copy_whose_voice_follows_soon(voice):
    """Not the one of t+o whose voice begins 20 ms after the click: that one sounded like an echo."""
    ms = mml.TICKS_PER_MS
    copy, usual = voice.bursts.find("t", "o", 12 * ms)
    assert (usual.voice - usual.click) / ms > 19 and (copy.voice - copy.click) / ms < 8
    assert voice.bursts.find("t", "o", 60 * ms) == (None, None)
    assert voice.bursts.find("m", "a", 12 * ms) == (None, None)


def test_one_channel_has_the_whole_click(voice):
    """One wave stands for all four, so it is the strongest one, and as strong as they are together."""
    def power(wave):
        return sum(count * volume ** 2 for count, _, volume in wave)

    for copies in voice.bursts.copies.values():
        for copy in copies:
            waves = burst._fit(copy.waves, 1500, 0.5)
            alone = burst._alone(waves)
            assert len(alone) == 4 and all(wave == alone[0] for wave in alone)
            assert sum(count for count, _, _ in alone[0]) == 1500
            assert max(map(power, waves)) < power(alone[0]) <= sum(map(power, waves)) * 1.0001
            assert power(alone[0]) > 0.9 * sum(map(power, waves))
            assert max(volume for _, _, volume in alone[0]) <= 127
    assert burst._alone([[(9, 0, 0.0)]] * 4) == [[(9, 0, 0.0)]] * 4


def test_fitted_notes(voice):
    """However much room there is, every channel fills it exactly."""
    for copies in voice.bursts.copies.values():
        for copy in copies:
            for room in (1, 7, 300, 640, 1500, 4000):
                waves = burst._fit(copy.waves, room, 0.5)
                assert [sum(count for count, _, _ in wave) for wave in waves] == [room] * 4
                assert all(count > 0 for wave in waves for count, _, _ in wave)
                assert any(wave[-1][2] for wave in waves)
