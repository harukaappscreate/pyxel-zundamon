"""From a text to MML, with the solver as a library of this computer."""

import numpy as np
import pytest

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


def test_mml(reader, voice, solver):
    unread = []
    pieces = zundamon.build_mml(TEXT, voice, solver, reader, unread=unread)
    assert len(pieces) == 4 and not unread
    assert all(piece.startswith(mml.HEADER) for piece in pieces)
    assert pieces == zundamon.build_mml(TEXT, voice, solver, reader), "the same text gives the same MML"
    # Every wave is followed by the tiny note, so that the next one starts at its beginning
    for piece in pieces:
        assert piece.count("@1@0") <= piece.count(mml.TINY)


def test_pyxel_accepts_the_mml(reader, voice, solver, tmp_path):
    pytest.importorskip("pyxel")
    from pyxel_voice.sound import save_wav

    pieces = zundamon.build_mml("こんにちは", voice, solver, reader)
    save_wav(pieces, str(tmp_path / "voice.wav"))
    assert (tmp_path / "voice.wav").stat().st_size > 10_000


def test_nothing_to_speak(reader, voice, solver):
    with pytest.raises(ValueError, match="nothing to speak"):
        zundamon.build_mml("★♪", voice, solver, reader)


def test_clicks_are_copies(reader, voice, solver):
    """The t of とおい is made of short notes, and all four channels stay equally long."""
    row, = rows("遠い星", reader)
    (sounds, pitch, loudness), = prosody.plan(row, voice.speaking)
    colour, breath, voiced = table.sentence(voice.table, sounds, pitch, loudness)
    waves = solver(colour, breath, voiced, np.exp(pitch).astype(np.float32), table.FRAME_MS)
    clicks = burst.place(voice.bursts, sounds, table.FRAME_MS * mml.TICKS_PER_MS, *waves)
    ticks = waves[0]
    starts = np.cumsum([0, *ticks])
    end = (sounds[0][3] + sounds[1][2]) * table.FRAME_MS * mml.TICKS_PER_MS
    first, (after, notes) = min(clicks.items())
    assert starts[first] < end < starts[after] + 6 * mml.TICKS_PER_MS
    assert all(sum(count for count, _, _ in wave) == sum(ticks[first:after]) for wave in notes)
    assert max(count for wave in notes for count, _, level in wave if level) < 4 * mml.TICKS_PER_MS
    for volume in (1.0, 0.3, 0.01):
        sounds_made = make_sounds(mml.write(*waves, volume, clicks=clicks))
        assert len({round(sound.total_sec(), 5) for sound in sounds_made}) == 1
