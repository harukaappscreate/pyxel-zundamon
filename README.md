# Pyxel Zundamon (unofficial)

**Type Japanese, and [Pyxel](https://github.com/kitao/pyxel) speaks it, imitating the voice of Zundamon (ずんだもん).** ([日本語](README.ja.md))

### ▶ [Listen in the browser](https://harukaappscreate.github.io/pyxel-zundamon/)

[![Speak is pressed on the page, and the robot on the Pyxel screen moves its mouth, first with four channels, then with one](images/demo.gif)](https://harukaappscreate.github.io/pyxel-zundamon/)

*A GIF has no sound. You can hear the voice on the page.*

Voice: **VOICEVOX:ずんだもん**

It uses only a built-in sound of Pyxel, the triangle wave. There are no recordings and no extra tones in it. The result is four pieces of MML that play on
channels 0 to 3 at the same time.

**For a game**, choose three, two or one channel instead. Then there are as many pieces of MML, and the other channels are free for music and sounds. Fewer channels sound a
little different, so listen and take the one you like.

> An **unofficial** work by one person, not affiliated with the rights holders of Zundamon, with VOICEVOX, Pyxel or their makers. No warranty.
> If the rights holders ask for it, this work will be taken down.

## Where it began

- **[mml-voice](https://github.com/yusei-games/mml-voice)** by yusei-games showed that MML alone can speak Japanese. Making a voice of layered triangle waves comes from
  there, too. [THIRD_PARTY.md](THIRD_PARTY.md) says which lines are still the original ones.
- The readings and accents of kanji use parts of [Pyxel Voice](https://github.com/harukaappscreate/pyxel-voice) and
  [jpreprocess](https://github.com/jpreprocess/jpreprocess).
- The voice that is imitated is Zundamon (normal) of [VOICEVOX](https://voicevox.hiroshiba.jp/).

## Before you use it

- The numbers of the voice (`docs/voice/`) are **not under the MIT License**. Follow the
  [guideline for the voice of Zundamon](https://zunko.jp/con_ongen_kiyaku.html) (Japanese).
- It must not be used for politics or religion, for attacking or supporting a person or a group, for content meant to mislead, for selling "get rich" information, for
  anything against public order and morals, for adult entertainment, or by or for organized crime.
- When you publish sound or MML made with it, write "VOICEVOX:ずんだもん".
- Anyone you allow to use it must keep to the same rules, too (terms of VOICEVOX and of its
  [voice models](https://github.com/VOICEVOX/voicevox_vvm/blob/main/TERMS.txt)).
- None of these rules says whether numbers measured from such speech may be passed on. It is neither allowed nor forbidden there.

## How to write

| What you write | What happens |
|---|---|
| ー | one beat longer |
| 〜 | long, with a wavering voice |
| ？ | the end goes up |
| 市場《いちば》 | is read as in 《》 |
| game over, GitHub | common English words are read as in Japanese, others are spelled letter by letter |

## How it works

1. **Reading:** the dictionary turns the text into kana and accents (`pyxel_voice/`, `zundamon/words.py`).
2. **The way of speaking:** a small table of about 190,000 numbers gives the length of each sound, and how its pitch and loudness move (`zundamon/prosody.py`).
3. **The colour of the voice:** for each "sound before, consonant, vowel", what was measured is taken from a table and joined (`zundamon/table.py`).
4. **Triangle waves:** for each period of the voice (about 1/400 of a second), the triangle waves closest to it are chosen, one for each channel. With a single channel,
   the periods take turns: one is closer to the low part of the voice, the next to the high part. The waves start again at the beginning of each period
   (`solver/solver.c`, WebAssembly in a browser).
5. **Bursts:** the beginnings of t, k and p are replaced by rows of short sounds that resemble the original voice (`zundamon/burst.py`).
6. **MML:** all of it is written in a form that Pyxel plays as it is (`zundamon/mml.py`).

What you type is sent nowhere. Only if you open the link to MML Studio does the finished MML go to kitao.dev.

### Something about Pyxel

When a new note comes, Pyxel first finishes the step of the wave that is under way (1/32 of a wave). So the waves would start a little late, differently in each period,
and that is heard as noise. Therefore there is a note between them that is too high and too short to hear (`Y10500C192`).

A burst, as at the beginning of と (to), lasts only 10 to 20 milliseconds. Made of waves whose pitches tremble a little, it sounds like a chord, and the voice seems to
begin twice, like an echo. Rows of short sounds of 0.4 to 2 milliseconds, fitted to the shape of the original, come closer to it.

## Run it

```
python -m http.server -d docs     # open http://localhost:8000/
```

## Work on it

```
pip install -r requirements-dev.txt
python solver/build.py                     # after a change of solver.c (needs clang and wasm-ld)
python web/build.py                        # after a change of the Python programs or the numbers
python -m pytest tests
cd tests/page && npm install && npm test   # tests of the page (Node.js 22.15 or newer)
```

| Folder | What is in it |
|---|---|
| `docs/` | the page |
| `docs/voice/` | the numbers of the voice, which have rules of their own |
| `zundamon/` | the Python programs that make the voice |
| `solver/` | the program that chooses the triangle waves (C) |
| `pyxel_voice/` | the part that reads Japanese (from Pyxel Voice 0.2.0) |
| `web/`, `tools/`, `tests/` | tools that make files, and tests |

[CHECKED.md](CHECKED.md) says what was checked and what not.

## How AI was used

haruka_apps had the idea, chose the voice and listened. An AI (Claude) wrote the programs and did the measuring. Another one (Claude) checked it all and added the
English page and notes. One to four channels to choose from
was an idea of haruka_apps, too: an AI tried out many ways, haruka_apps listened and chose, and Claude checked the result and put it in.

## License

The program is [MIT](LICENSE). `docs/voice/` and `docs/kanji/` are not: see [THIRD_PARTY.md](THIRD_PARTY.md).
