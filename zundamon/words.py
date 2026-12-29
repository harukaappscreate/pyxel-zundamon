"""Words that the dictionary reads another way than people say them, and English words in kana.

SPDX-License-Identifier: MIT

This file stands on its own: it needs only the Word of Pyxel Voice, so that Pyxel Voice can use it too.

    text = english(text)                    # before the reading: game over -> ゲームオーバー
    reader = corrected(reader)              # a reader is a function from a string to a list of Word
"""

import dataclasses
import re

NAME = "ずんだもん"

# English words that people meet every day and the dictionary spells letter by letter
ENGLISH = dict(line.split() for line in """
Pyxel ピクセル
VOICEVOX ボイスボックス
Python パイソン
JavaScript ジャバスクリプト
TypeScript タイプスクリプト
Java ジャバ
Rust ラスト
Ruby ルビー
Swift スウィフト
Kotlin コトリン
GitHub ギットハブ
Git ギット
Steam スチーム
Switch スイッチ
Nintendo ニンテンドー
PlayStation プレイステーション
Xbox エックスボックス
Unity ユニティ
Unreal アンリアル
Godot ゴドー
Scratch スクラッチ
Minecraft マインクラフト
Tetris テトリス
YouTube ユーチューブ
Twitter ツイッター
TikTok ティックトック
Instagram インスタグラム
Discord ディスコード
Slack スラック
Zoom ズーム
Spotify スポティファイ
Netflix ネットフリックス
Amazon アマゾン
Google グーグル
Apple アップル
Microsoft マイクロソフト
Windows ウィンドーズ
Mac マック
Linux リナックス
iPhone アイフォン
iPad アイパッド
Android アンドロイド
Chrome クローム
Safari サファリ
Firefox ファイヤーフォックス
Excel エクセル
Word ワード
PowerPoint パワーポイント
Bluetooth ブルートゥース
Wi-Fi ワイファイ
WiFi ワイファイ
Wikipedia ウィキペディア
Qiita キータ
Zenn ゼン
Notion ノーション
Figma フィグマ
Blender ブレンダー
Arduino アルドゥイーノ
Docker ドッカー
Claude クロード
Gemini ジェミニ
ChatGPT チャットジーピーティー
game ゲーム
games ゲームズ
over オーバー
player プレイヤー
play プレイ
start スタート
stop ストップ
open オープン
close クローズ
music ミュージック
sound サウンド
voice ボイス
song ソング
movie ムービー
video ビデオ
photo フォト
image イメージ
page ページ
web ウェブ
site サイト
online オンライン
offline オフライン
news ニュース
mail メール
email イーメール
chat チャット
phone フォン
smartphone スマートフォン
tablet タブレット
computer コンピューター
yes イエス
no ノー
hello ハロー
thank サンク
thanks サンクス
you ユー
sorry ソーリー
please プリーズ
good グッド
morning モーニング
night ナイト
bye バイ
happy ハッピー
birthday バースデー
new ニュー
year イヤー
merry メリー
christmas クリスマス
love ラブ
like ライク
nice ナイス
cool クール
cute キュート
world ワールド
japan ジャパン
english イングリッシュ
note ノート
tone トーン
beat ビート
rock ロック
jazz ジャズ
pop ポップ
dance ダンス
live ライブ
event イベント
ticket チケット
shop ショップ
sale セール
free フリー
point ポイント
card カード
level レベル
up アップ
down ダウン
clear クリア
score スコア
bonus ボーナス
boss ボス
item アイテム
map マップ
stage ステージ
code コード
coding コーディング
program プログラム
programming プログラミング
bug バグ
debug デバッグ
error エラー
test テスト
beta ベータ
version バージョン
update アップデート
download ダウンロード
upload アップロード
login ログイン
logout ログアウト
password パスワード
user ユーザー
name ネーム
data データ
file ファイル
folder フォルダー
server サーバー
cloud クラウド
app アプリ
apps アップス
software ソフトウェア
hardware ハードウェア
browser ブラウザー
blog ブログ
color カラー
red レッド
blue ブルー
green グリーン
black ブラック
white ホワイト
star スター
time タイム
day デイ
one ワン
two ツー
three スリー
first ファースト
last ラスト
next ネクスト
best ベスト
top トップ
power パワー
magic マジック
robot ロボット
pixel ピクセル
dot ドット
art アート
design デザイン
coffee コーヒー
the ザ
and アンド
of オブ
my マイ
is イズ
""".strip().splitlines())
_KANA = {word.lower(): kana for word, kana in ENGLISH.items()}
_WORD = re.compile(r"(?<![A-Za-z0-9])(Wi-Fi|[A-Za-z]{2,})(?![A-Za-z0-9])", re.IGNORECASE)


def english(text):
    """Puts kana in place of the English words in the list. Others stay for the reader to spell."""
    def kana(found):
        word = found[1]
        # IS or NO in capitals may be letters to spell. A name such as VOICEVOX is written that way
        if word.isupper() and len(word) < 4:
            return word
        return _KANA.get(word.lower(), word)
    text = _WORD.sub(kana, text)
    # game over: one word after another needs no space
    return re.sub(r"(?<=[ァ-ヶー]) +(?=[ァ-ヶー])", "", text)


_FOOD = re.compile(
    r"カレー|ラーメン|キムチ|スープ|料理|味|口|食|唐辛子|とうがらし|わさび|ワサビ|からし|カラシ|マーボー|麻婆|鍋|"
    r"ソース|スパイス|胡椒|こしょう|タレ|たれ|塩|しょうゆ|醤油|味噌|みそ|汁|麺|めん|チゲ|タバスコ|おかず|弁当|"
    r"おにぎり|パスタ|ピザ|チキン|肉|水を|飲")
_HARD = re.compile(r"仕事|別れ|気持ち|心|胸|思い|人生|立場|毎日|悲し|苦し|泣|病気|練習|試験|勉強|生活|過去|失恋|切な")
_SHOPPING = re.compile(r"買|魚|野菜|果物|朝市|食べ|店|屋台|新鮮|商店|にぎわ|賑わ")
_MONEY = re.compile(r"株|金融|経済|為替|価格|取引|投資|労働|規模|世界市場|市場調査|シェア|企業|需要|供給|開拓")


def _hot_or_hard(words, index, text):
    """辛い: からい (hot) with food near it, else つらい (hard)."""
    word = words[index]
    hot = bool(_FOOD.search(text)) and not _HARD.search(text)
    return dataclasses.replace(word, pron=("カラ" if hot else "ツラ") + word.pron[2:])


def corrected(reader):
    """A reader that says some words the way people do. It looks at the other words of the sentence."""
    def read(text):
        words = list(reader(text))
        for index, word in enumerate(words):
            if word.surface == "明後日" and word.pron == "ミョーゴニチ":
                words[index] = dataclasses.replace(word, pron="アサッテ", accent=2, size=4)
            elif word.surface.startswith("辛") and word.pron[:2] in ("カラ", "ツラ") and "形容詞" in word.pos:
                words[index] = _hot_or_hard(words, index, text)
            elif word.surface == "市場" and word.pron == "シジョー" and not word.chained:
                if _SHOPPING.search(text) and not _MONEY.search(text):
                    words[index] = dataclasses.replace(word, pron="イチバ", accent=1, size=3)
            elif word.surface == "宝物" and word.pron == "ホーモツ":
                words[index] = dataclasses.replace(word, pron="タカラモノ", accent=0, size=5)
            elif word.surface == "葵" and word.pron == "マモル":
                words[index] = dataclasses.replace(word, pron="アオイ", accent=0, size=3)
        return words
    return read
