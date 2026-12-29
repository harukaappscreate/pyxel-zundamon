# What was checked, and what not yet

December 29, 2026. The voice is measured from VOICEVOX:ずんだもん (normal), Pyxel is 3.0.8.

## Checked

| What | How | Result |
|---|---|---|
| Three sentences of the present version, by ear | haruka_apps listened to all of 「遠い星から、小さなロボットがやってきました」「今日は天気がいいから、公園でおにぎりを食べるのだ」「冷たい氷を、コップに入れて持ってきたのだ」, made with the code of the page | Good |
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
| Safari, Firefox, real phones and tablets, Windows and macOS | Only Chromium on Linux was there |
| Is a phone fast enough, and does it have enough memory? | not tried |
