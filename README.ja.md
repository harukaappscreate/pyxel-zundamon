# Pyxel Zundamon（非公式）

**文字を入れると、[Pyxel](https://github.com/kitao/pyxel) が、ずんだもんの声をまねてしゃべります。** （[English](README.md)）

### ▶ [ブラウザで聞く](https://harukaappscreate.github.io/pyxel-zundamon/)（「日本語」ボタンがあります）

[![ページで文を選んで「しゃべる」を押すと、Pyxel の画面のロボットが口を動かす](images/demo.gif)](https://harukaappscreate.github.io/pyxel-zundamon/)

*GIF なので音は出ません。声はページで聞けます。*

声のもと：**VOICEVOX:ずんだもん**

使っているのは Pyxel の標準の音（三角波4つ）だけです。録音も、追加の音色も入っていません。できた MML は4本で、チャンネル0〜3で同時に鳴らします。

> 1人で作った**非公式**の物です。ずんだもんの公式、VOICEVOX、Pyxel、それぞれの作者とは関係ありません。無保証です。
> 権利者の方から求めがあれば、公開を止めます。

## きっかけになった作品

- yusei-games さんの **[mml-voice](https://github.com/yusei-games/mml-voice)** が、MML だけで日本語をしゃべれることを見せてくれました。三角波を重ねて声にする方法も、
  そこから来ています。もとの行がどこに残っているかは [THIRD_PARTY.md](THIRD_PARTY.md) に書きました。
- 漢字の読みと上げ下げは、[Pyxel Voice](https://github.com/harukaappscreate/pyxel-voice) の部品と
  [jpreprocess](https://github.com/jpreprocess/jpreprocess) を使っています。
- もとの声は [VOICEVOX](https://voicevox.hiroshiba.jp/) の「ずんだもん（ノーマル）」です。

## 使う前に

- 声の数字（`docs/voice/`）は **MIT ではありません**。[ずんだもんの音源利用ガイドライン](https://zunko.jp/con_ongen_kiyaku.html)に従ってください。
- 次のような使い方はできません：政治や宗教の活動、特定の人や団体への攻撃や応援、わざと誤解させる内容、情報商材、公序良俗に反する使い方、
  風俗営業、反社会的勢力による利用。
- 作った音や MML を公開するときは「VOICEVOX:ずんだもん」と書いてください。
- それをほかの人に使ってもらうときは、その人にも同じ決まりを守る約束をしてもらってください（VOICEVOX の利用規約と、[音声モデルの利用規約](https://github.com/VOICEVOX/voicevox_vvm/blob/main/TERMS.txt)）。
- 音声を測った数字を配ってよいかどうかは、規約のどこにも書かれていません。よいとも、だめとも書かれていない、ということです。

## 書き方

| 書く文字 | どうなるか |
|---|---|
| ー | 1拍のばす |
| 〜 | 声をゆらしながら、長くのばす |
| ？ | 終わりが上がる |
| 市場《いちば》 | 《》の中の読みになる |
| game over、GitHub | よく使う英語は、カタカナで読む。ほかの英語は1文字ずつ |

## しくみ

1. **読む：** 辞書が、文を「かな」と「上げ下げ」にします（`pyxel_voice/`、`zundamon/words.py`）。
2. **話し方を決める：** 小さな計算の表（数字 約19万個）が、1音ずつの長さと、その中の高さと強さの動きを決めます（`zundamon/prosody.py`）。
3. **声の色を並べる：** 「前の音・子音・母音」ごとに測った声の色を、表から出してつなぎます（`zundamon/table.py`）。
4. **三角波にする：** 声の1周期（約400分の1秒）ごとに、もとの声に一番近くなる4つの三角波を選びます。周期の頭で、波は始めから鳴り直します
   （`solver/solver.c`、ブラウザでは WebAssembly）。
5. **はじける音を入れる：** t、k、p の頭は、もとの声に似せた短い音のならびに取りかえます（`zundamon/burst.py`）。
6. **MML に書く：** Pyxel がそのまま鳴らせる形にします（`zundamon/mml.py`）。

入れた文は、どこにも送りません。MML Studio のリンクを開いたときだけ、できた MML が kitao.dev に届きます。

### Pyxel で分かったこと

Pyxel は、新しい音が来ても、鳴らしている途中の1段（波の32分の1）を終わらせてから次へ進みます。そのままだと、波の頭が周期ごとにばらばらに遅れて、
ノイズになります。そこで、音と音の間に、聞こえないほど高くて短い音（`Y10500C192`）をはさんでいます。

「と」の頭のような、はじける音は10〜20ミリ秒しかありません。ここを、高さを少しずつふるわせた4つの波で作ると、和音のように聞こえて、
声がエコーのように2回始まった感じになります。0.4〜2ミリ秒の短い音を、もとの声の形に合わせて並べると、もとの声に近づきます。

## 動かす

```
python -m http.server -d docs     # http://localhost:8000/ を開く
```

## 直すとき

```
pip install -r requirements-dev.txt
python solver/build.py                     # solver.c を変えたあと（clang と wasm-ld が要る）
python web/build.py                        # Python のプログラムや声の数字を変えたあと
python -m pytest tests
cd tests/page && npm install && npm test   # ページの試験（Node.js 22.15 以上）
```

| フォルダー | 中身 |
|---|---|
| `docs/` | ページ |
| `docs/voice/` | 声の数字。ここだけ決まりがちがいます |
| `zundamon/` | 声を作る Python のプログラム |
| `solver/` | 三角波を選ぶプログラム（C） |
| `pyxel_voice/` | 日本語を読む部品（Pyxel Voice 0.2.0 から） |
| `web/`、`tools/`、`tests/` | ファイルを作る道具と、試験 |

## 確かめたことと、まだのこと

確かめたこと（2026年12月29日、Linux、Pyxel 3.0.8）：

- 試験と、ページの試験（Node.js の中で、ブラウザの代わりの道具を使った物）が通りました。
- ページが作った MML を Pyxel で鳴らし、音声認識に聞かせました。19の文で、聞きまちがいは音の2.6%でした。
- 読みは、500の文でくらべました。ちがいは3文でした。
- 直した版の3つの文を haruka_apps が耳で聞いて、合格にしました。

- Chromium で、ページから音が出ました（音の出口で測りました）。

くわしい表は [CHECKED.md](CHECKED.md)（英語）にあります。

まだのこと：

- Safari、Firefox、本物のスマートフォンで、ページを開いて音を聞くこと。
- Windows と macOS で、プログラムを動かすこと。

## AI の使い方

アイデア、声のえらび方、耳での確認は haruka_apps です。プログラムと測定は AI（Claude）が書きました。別の AI（Claude）が監査し、ページと説明を英語にもしました。

## ライセンス

プログラムは [MIT](LICENSE)。`docs/voice/` と `docs/kanji/` は別です。くわしくは [THIRD_PARTY.md](THIRD_PARTY.md)。
