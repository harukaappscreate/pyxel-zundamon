// Every word of the page that changes while it runs, in both languages.
// SPDX-License-Identifier: MIT

export const TEXT = {
  en: {
    other: "日本語",
    title: "Pyxel Zundamon (unofficial): type Japanese, and Pyxel imitates the voice of Zundamon",
    player: "The Pyxel screen that speaks",
    samples: "Example texts",
    idle: "Press Speak",
    loading: (percent) => `Getting ready… ${percent}%`,
    making: "Making the voice…",
    stoppedMaking: "The sound is stopped. The MML is still being made…",
    waiting: "The voice is made. Pyxel is getting ready…",
    failed: "Pyxel did not start. Check the connection and reload the page. The MML below is complete and can be copied.",
    tap: "Tap the page once more to hear the voice",
    speaking: "Speaking…",
    done: "Done",
    stopped: "The sound is stopped. The MML is ready.",
    unread: (letters) => `Skipped, because I do not know how to read them: ${letters}`,
    trouble: {
      start: "The page could not load everything it needs. Check the connection and press Speak again.",
      empty: "Type a text to speak first",
      silent: "There is nothing to speak in this text",
      browser: "This browser cannot run the page",
      other: "Something went wrong",
    },
    size: (count) => `(${count.toLocaleString("en-US")} characters in all)`,
    free: (count) =>
      count === 4
        ? "With fewer, a game can use the rest for music and sounds."
        : count === 3
          ? "A game can use the other one for music or sounds."
          : `A game can use the other ${count === 2 ? "two" : "three"} for music and sounds.`,
    again: " Press Speak again.",
    pieces: (count) =>
      count === 1
        ? "Pyxel alone plays it, on one channel."
        : `Pyxel alone plays it. Play the ${count} pieces on channels 0 to ${count - 1} at the same time.`,
    copyAll: (count) => (count === 1 ? "Copy the MML" : `Copy all ${count}`),
    channel: (index) => `Channel ${index}`,
    copy: "Copy",
    copyChannel: (index) => `Copy the MML of channel ${index}`,
    copied: (what, count) => `Copied: ${what} (${count.toLocaleString("en-US")} characters)`,
    all: (count) => (count === 1 ? "the MML" : `all ${count} channels`),
    python: "the Python program",
    link: "the link to MML Studio",
    notCopied: "Copying did not work. Use “Save as a file” instead.",
    times: (value) => `${value} x`,
  },
  ja: {
    other: "English",
    title: "Pyxel Zundamon（非公式）：文字を入れると、Pyxel がずんだもんの声をまねてしゃべる",
    player: "しゃべっている Pyxel の画面",
    samples: "文の例",
    idle: "「しゃべる」を押してください",
    loading: (percent) => `準備しています… ${percent}%`,
    making: "声を作っています…",
    stoppedMaking: "音は止めました。MML を作っています…",
    waiting: "声はできました。Pyxel を準備しています…",
    failed: "Pyxel を動かせませんでした。通信を確かめて、ページを開き直してください。下の MML はできていて、コピーできます。",
    tap: "画面のどこかを、もう一度押すと、音が出ます",
    speaking: "しゃべっています…",
    done: "できました",
    stopped: "音は止めました。MML はできています。",
    unread: (letters) => `読めなかった字があります: ${letters}`,
    trouble: {
      start: "要る物を読み込めませんでした。通信を確かめて、もう一度「しゃべる」を押してください。",
      empty: "しゃべる文を入れてください",
      silent: "しゃべれる文字がありません",
      browser: "このブラウザでは動かせませんでした",
      other: "うまくいきませんでした",
    },
    size: (count) => `（合わせて ${count.toLocaleString("ja-JP")} 文字）`,
    free: (count) =>
      count === 4 ? "数を減らすと、残りをゲームの曲や効果音に使えます。" : `残りの${4 - count}つは、曲や効果音に使えます。`,
    again: "「しゃべる」で作り直します。",
    pieces: (count) =>
      count === 1
        ? "Pyxel だけで鳴ります。使うのは1チャンネルだけです。"
        : `Pyxel だけで鳴ります。${count}本を、チャンネル0〜${count - 1}で同時に鳴らしてください。`,
    copyAll: (count) => (count === 1 ? "MML をコピー" : `${count}本まとめてコピー`),
    channel: (index) => `チャンネル${index}`,
    copy: "コピー",
    copyChannel: (index) => `チャンネル${index}の MML をコピー`,
    copied: (what, count) => `${what}をコピーしました（${count.toLocaleString("ja-JP")} 文字）`,
    all: (count) => (count === 1 ? "MML" : `${count}本`),
    python: "Python のプログラム",
    link: "MML Studio のリンク",
    notCopied: "コピーできませんでした。「ファイルに保存」を使ってください",
    times: (value) => `${value}倍`,
  },
};
