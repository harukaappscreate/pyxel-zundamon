# What was checked, and what not yet

The voice is measured from VOICEVOX:ずんだもん (normal), Pyxel is 3.0.8.

## December 31, 2026: one to four channels

The first version always used four channels. Four are still what you get if you choose nothing, but now three, two or one can be chosen, so that a game has room for music and
sounds. The numbers in `docs/voice/` did not change.

| What | How | Result |
|---|---|---|
| Which way of making it? | haruka_apps listened to three sentences: the first version, the new way with four, three, two and one channel, and other ways for one channel | The present way with one channel was called the best for all three. haruka_apps decided that four are the default and that everyone can switch |
| All sounds of Japanese | haruka_apps listened to 12 texts with all 166 pairs of consonant and vowel that the table has. For each of them there were recordings with one to four channels, but only one mark | 10 are fine. In two of them something is wrong, see below |
| The same sounds with one to four channels | each was made with this version and measured | Three are almost silent (see below), the others are not. The loudest moment is 0.32 of what is possible, so nothing is cut off |
| Does this version make the sound that was listened to? | Those recordings came from a trial version. Its waves, its MML and its clicks were compared with those of this version, for one to four channels, on the same computer (16,000 to 20,000 periods of the voice each) | They are the same. After that only the clicks with one channel were changed, see below |
| Is the first version still in it? | setting 0 of `solver.c`, compared with the solver as it was first published | 20 of 20 pieces are the same bit by bit if the compiler may not round freely. As it is built here, 6 of 20 have small differences from rounding |
| How long is the MML? | 「遠い星から、小さなロボットがやってきました。」 on the page | 115,976 letters with four channels, 87,342 with three, 57,159 with two, 29,046 with one |
| The clicks of t, k and p with one channel | 23 places in 14 sentences, the loudest 4 milliseconds of the click against the vowel after it | In the trial version a click was about 6 dB softer than in the first version (-10.6 dB and -4.3 dB), because only one of its four waves was played. Now the strongest of them is played, as strong as all four: -3.8 dB. haruka_apps got three sentences of each to listen to and chose the stronger one |
| The programs | `python -m pytest tests` | All 44 tests passed |
| The page | `tests/page` (Node.js with something that stands in for a browser) | All passed. Four channels take about as long as the first version, one channel about half as long |
| **The page in a real browser** | Chrome on Linux, with Pyxel and Pyodide from local copies. The sound was measured where it leaves the page | It speaks with one, two, three and four channels. The loudest moment is 0.14 to 0.24 of what is possible, and all four are about equally loud. After Stop it is silent. The buttons and texts fit the number of channels in both languages, and the page fits widths of 320 and 390 |

### Known problems

- くぁ くぃ くぇ くぉ くゎ and ぐぁ ぐぃ ぐぇ ぐぉ ぐゎ sound like はひふへほ.
- ふぃ, すぃ and つぃ without a voice, all alone, cannot be heard in the recording. They are the three softest of all 166 pairs, also with four channels and in the first version.
  When you type them on the page, they are spoken with a voice.

Neither came with the new number of channels: the numbers they are made from are those of the first version.

## December 29, 2026: the first version

| What | How | Result |
|---|---|---|
| Three sentences of the version that was published, by ear | haruka_apps listened to all of 「遠い星から、小さなロボットがやってきました」「今日は天気がいいから、公園でおにぎりを食べるのだ」「冷たい氷を、コップに入れて持ってきたのだ」, made with the code of the page | Good |
| New sentences of the version before | haruka_apps listened | Two were fine. 「遠い星から…」 had an echo |
| Where that echo came from | the ways of making it were changed one by one, and listened to | Only the と of とおい. Probably the way the burst of t was made |
| Is the echo gone? | 「遠い星から」 alone was listened to | Nobody called the new と an echo. But that time, nobody called the old one an echo, either. So this is not certain |
| Did the bursts come closer to the original voice? | 123 places in 40 sentences that were not used for the table and 234 others were measured | On average from 12.8 dB to 11.5 dB, closer at 81% of the places. t, p, き and け were changed. ch, ts, ky, か and く stay as they were, because they got worse. The new shapes were made from sounds in some of the same sentences, so a few of the measured ones are among them |
| Did anything else get worse? | 19 sentences before and after, with a speech recognizer and other measures | 2.6% of the sounds were heard wrong, as before. Closeness of the voice .549 and .547, loudest noise -19.4 dB and -19.3 dB: almost the same |
| Speed and pitch | 116 sentences that were not used before | The pitch within vowels is 0.7 semitones off on average, the length 2.3 milliseconds |
| Readings of kanji | 500 sentences | 3 were different. In one, both readings are right. In two, the list was wrong |
| The programs | `python -m pytest tests` | All 33 tests passed |
| The page: speaking, stopping, speed and pitch, copying, saving, the link, both languages | `tests/page` (Node.js with something that stands in for a browser) | All passed |
| **The page in a real browser** | Chromium on Linux, with Pyxel 3.0.8 and Pyodide 314.0.8 from local copies (and numpy 2.6.0 instead of 2.4.6). The sound was measured where it leaves the page | It speaks. The loudest moment of three sentences is about 0.27 of what is possible, so nothing is cut off. After Stop it is silent. No errors. The page also fits widths of 320 and 390 |
| Is the MML of the page the same as that of a computer? | 4 sentences were compared | One is the same. In three, some letters differ because of rounding. Their length is the same, and their loudness differs by 0.15 dB or less on average |
| Is what you type sent anywhere? | all addresses that the page calls were looked at | No. It calls only this page, kitao.dev (Pyxel) and cdn.jsdelivr.net (Pyodide). Only if you open the link to MML Studio does the MML go to kitao.dev |
| The rules for the voice | the guideline for the voice, the terms of VOICEVOX and of its voice models, and its questions and answers | A credit is needed, and whoever lets others use the sound has to bind them to the same rules. The page and `docs/voice/LICENSE.txt` say so, and what is forbidden |
| How much of mml-voice is left | compared line by line | 285 lines in `pyxel_voice/`, none in `zundamon/` and `solver/`. See [THIRD_PARTY.md](THIRD_PARTY.md) |

## Not checked yet

| What | Why |
|---|---|
| May numbers measured from the voice be passed on? | Neither the guideline nor the terms of VOICEVOX say anything about it. It is neither allowed nor forbidden there. haruka_apps decided about publishing. The rights holders were not asked, and no lawyer has looked at it |
| Safari, Firefox, real phones and tablets, Windows and macOS | Only Chrome and Chromium on Linux were there |
| The page of December 31, by ear | Only the recordings of the trial version were listened to |
| With which number of channels the 12 texts were listened to | It was not written down |
| Is a phone fast enough, and does it have enough memory? | not tried |
