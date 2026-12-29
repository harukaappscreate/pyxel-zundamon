# Works of others, and their licences

Looked up on December 29, 2026. No lawyer has seen this.

## What is in this repository

| Work | Where | Licence |
|---|---|---|
| [mml-voice](https://github.com/yusei-games/mml-voice) by yusei-games | the basis of `pyxel_voice/japanese.py` and `pyxel_voice/sound.py` | MIT. The copyright notice is in [LICENSE](LICENSE) |
| the part of [Pyxel Voice](https://github.com/harukaappscreate/pyxel-voice) 0.2.0 by haruka_apps that reads Japanese | `pyxel_voice/`, also in `docs/pyxel_voice.zip` | MIT |
| numbers measured from the voice **VOICEVOX:ずんだもん** | `docs/voice/` | **Not MIT.** Read [docs/voice/LICENSE.txt](docs/voice/LICENSE.txt) |
| [jpreprocess](https://github.com/jpreprocess/jpreprocess) 0.17.0 by the JPreprocess Team, and its parts | `docs/kanji/kanji_reader.wasm.gz` | BSD-3-Clause, MIT and others. Full texts: [docs/kanji/LICENSES.txt](docs/kanji/LICENSES.txt) |
| [naist-jdic](https://github.com/jpreprocess/naist-jdic) (NAIST Japanese Dictionary, UniDic) | the other `.gz` files in `docs/kanji/` | similar to BSD-3-Clause. Full texts: the same file |
| the beginning of 「吾輩は猫である」 (I Am a Cat) by Natsume Soseki | `docs/samples.js` | The copyright has ended (he died in 1916). From [Aozora Bunko](https://www.aozora.gr.jp/cards/000148/card789.html). Source: 「夏目漱石全集1」ちくま文庫、筑摩書房 1987年. Typed by 柴田卓治, proofread by 田尻幹二、高橋真也、しず、瀬戸さえ子、おのしげひこ、渡部峰子 |

### How many lines of mml-voice are left

Compared line by line with the present [mml-voice](https://github.com/yusei-games/mml-voice) (only lines of 15 letters or more).

- `pyxel_voice/japanese.py`: 257 of 596 lines are the same
- `pyxel_voice/sound.py`: 28 of 109 lines are the same
- the new programs in `zundamon/`, `solver/` and `docs/`: no original lines were found. Only lines that anybody would write like this are the same, such as
  `import numpy as np` or `sound.mml(code)`.

But making a voice of layered triangle waves, and starting the waves again at the beginning of each period (`@1@0`), are ways that mml-voice showed.

## What comes from its makers when the page is used (not in this repository)

| Work | Licence |
|---|---|
| [Pyxel](https://github.com/kitao/pyxel) 3.0.8 (from kitao.dev) | MIT |
| [Pyodide](https://github.com/pyodide/pyodide) 314.0.8 and numpy (from kitao.dev and jsDelivr) | MPL-2.0, BSD-3-Clause |

## Where the voice comes from

The official programs of [VOICEVOX](https://voicevox.hiroshiba.jp/) (voicevox_core 0.17.2, MIT, and the voice model 0.vvm) made speech in the voice of Zundamon (normal),
and that speech was measured. Neither the program nor the model is in here.

| Rules | What they say about this |
|---|---|
| [Guideline for the voice of Zundamon](https://zunko.jp/con_ongen_kiyaku.html) | A credit is needed, commercial use included. It lists forbidden uses |
| [Terms of VOICEVOX](https://voicevox.hiroshiba.jp/term/) and [of its voice models](https://github.com/VOICEVOX/voicevox_vvm/blob/main/TERMS.txt) | A credit is needed. Whoever lets others use the sound has to bind them to the same rules. Reverse engineering is forbidden, and so is what harms the makers or others |
| [Questions and answers of VOICEVOX](https://voicevox.hiroshiba.jp/qa/) | A credit is needed, too, if the lengths and pitches of VOICEVOX are used for another speech synthesis |

None of them says whether speech may be measured to make another speaking program, and whether that may be passed on. It is neither allowed nor forbidden there.
