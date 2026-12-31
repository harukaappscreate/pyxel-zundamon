// Tests the page without a browser: jsdom stands in for the page, a thread for the worker.
//   cd tests/page && npm install && npm test
// VOICE_FILES can name a folder with numpy for Pyodide (a wheel), for a computer without a net.
// Looks and sound are not tested here. A path as an argument: the MML that was made goes there.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { Worker as Thread } from "node:worker_threads";

import { JSDOM } from "jsdom";

import { PAGE } from "./browser.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DOCS = path.resolve(HERE, "../../docs");
const OUTPUT = process.argv[2];

// -------------------- Instead of a browser --------------------

const dom = new JSDOM(fs.readFileSync(path.join(DOCS, "index.html"), "utf8"), { url: PAGE });
const { window } = dom;
const { document } = window;
globalThis.document = document;
globalThis.addEventListener = window.addEventListener.bind(window);

let thread;
class Worker {
  constructor(url, options) {
    assert.equal(options.type, "module");
    thread = new Thread(new URL("browser.mjs", import.meta.url));
    thread.on("error", (error) => {
      throw error;
    });
  }
  addEventListener(name, listen) {
    if (name === "message") thread.on("message", (data) => listen({ data }));
  }
  postMessage(message) {
    thread.postMessage(message);
  }
}
globalThis.Worker = Worker;

const player = {
  voiceQueue: [], voiceStop: false, voiceState: "",
  pyxelContext: { resolveInput: null },
};
Object.defineProperty(document.getElementById("player"), "contentWindow", { value: player });

let clipboard = "";
Object.defineProperty(globalThis, "navigator", {
  configurable: true,
  value: { clipboard: { writeText: async (text) => void (clipboard = text) } },
});
let saved;
URL.createObjectURL = (blob) => ((saved = blob), "blob:test");
URL.revokeObjectURL = () => {};
window.HTMLAnchorElement.prototype.click = function () {
  saved.name = this.download;
};

const $ = (id) => document.getElementById(id);
const click = (id) => $(id).dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
async function until(check, what, seconds = 90) {
  for (let count = 0; count < seconds * 50; count++) {
    if (check()) return;
    await sleep(20);
  }
  throw new Error(`timed out: ${what}. The page says: ${$("status").textContent}`);
}
const asked = () =>
  new Promise((resolve) => {
    const listen = (data) => {
      if (data.type !== "asked") return;
      thread.off("message", listen);
      resolve(data);
    };
    thread.on("message", listen);
    thread.postMessage({ type: "asked" });
  });
async function speak(text) {
  $("text").value = text;
  player.voiceQueue.length = 0;
  const begin = performance.now();
  click("speak");
  await until(() => player.voiceQueue.length, "the first sentence");
  const first = performance.now() - begin;
  await until(() => !$("mml").hidden, "the MML");
  // Until all of it has gone to player.html
  await sleep(120);
  console.log(`  ${text.slice(0, 24).replaceAll("\n", " ")}: first sound after ${first.toFixed(0)} ms, ` +
    `all after ${(performance.now() - begin - 120).toFixed(0)} ms, ${player.voiceQueue.length} parts`);
  return joinPieces([...player.voiceQueue], HEADER);
}

// The page says that it speaks as long as something is in the queue. This empties it
async function says(pattern) {
  player.voiceQueue.length = 0;
  await sleep(120);
  assert.match($("status").textContent, pattern);
}

// -------------------- The tests --------------------

const HEADER = "T80000Q100O3L6";
const results = {};
globalThis.setInterval = ((real) => (...args) => {
  const timer = real(...args);
  timer.unref();
  return timer;
})(globalThis.setInterval);

await import(pathToFileURL(path.join(DOCS, "app.js")));
const { joinPieces } = await import(pathToFileURL(path.join(DOCS, "engine.js")));

console.log("What has to be on the page: whose voice it is, that it is not official, what is forbidden");
const words = document.body.textContent;
for (const needed of [
  "VOICEVOX:ずんだもん", "非公式", "政治や宗教", "yusei-games", "unofficial", "politics or religion", "keep to the same rules",
]) assert.ok(words.includes(needed), needed);
const links = [...document.querySelectorAll("a")].map((link) => link.getAttribute("href"));
assert.ok(links.includes("https://zunko.jp/con_ongen_kiyaku.html"));
assert.ok(links.includes("https://github.com/yusei-games/mml-voice"));

console.log("English first, Japanese after a press on the button");
assert.equal(document.documentElement.lang, "en");
await until(() => $("status").textContent === "Press Speak", "the page is ready");
assert.equal($("speed-value").textContent, "1.00 x");
click("language");
assert.equal(document.documentElement.lang, "ja");
assert.equal($("status").textContent, "「しゃべる」を押してください");
assert.equal($("samples").querySelector("button").textContent, "あいさつ");

console.log("Pyxel is not running yet: the page must not say that it is done");
$("text").value = "こんにちは";
click("speak");
await until(() => !$("mml").hidden, "the MML");
await sleep(120);
assert.equal(player.voiceQueue.length, 0);
assert.match($("status").textContent, /Pyxel を準備しています/);
const { now } = Date;
Date.now = () => now() + 91_000;
await sleep(120);
assert.match($("status").textContent, /Pyxel を動かせませんでした/);
Date.now = now;
let woke = false;
player.pyxelContext.resolveInput = () => (woke = true);
player.voiceState = "ready";
await until(() => player.voiceQueue.length === 1, "it plays as soon as Pyxel runs");
await says(/^できました$/);

console.log("Kanji, English words, a question");
results.hello = await speak("こんにちは！ ぼくはずんだもんなのだ。");
assert.ok(woke, "Pyxel is told about the press");
results.star = await speak("遠い星から、小さなロボットがやってきました。");
results.english = await speak("GitHubとPythonで、gameを作るのだ〜！");
results.question = await speak("いっしょに冒険に行かないか？");
const again = await speak("こんにちは！ ぼくはずんだもんなのだ。");
assert.deepEqual(again, results.hello, "the same text always gives the same MML");

console.log("Speed, pitch and intonation");
const set = (id, value) => {
  $(id).value = value;
  $(id).dispatchEvent(new window.Event("input", { bubbles: true }));
};
set("speed", 1.5);
assert.equal($("speed-value").textContent, "1.50倍");
const quick = await speak("こんにちは！ ぼくはずんだもんなのだ。");
const size = (mml) => mml.reduce((sum, code) => sum + code.length, 0);
assert.ok(size(quick) < size(results.hello) * 0.8, "faster speech is shorter");
set("speed", 1);
set("pitch", -5);
assert.notDeepEqual(await speak("こんにちは！ ぼくはずんだもんなのだ。"), results.hello);
set("pitch", 0);

console.log("How many channels: four, unless another number is chosen");
assert.ok(Object.values(results).every((mml) => mml.length === 4));
assert.equal($("channels-select").value, "4");
assert.ok(!$("channels-select").closest("details"), "it can be seen without opening anything");
const TOLD = {
  1: [/使うのは1チャンネルだけ/, "MML をコピー", /^MMLをコピーしました/, /on one channel/, "Copy the MML", /残りの3つ/, /other three/],
  2: [/2本を、チャンネル0〜1で/, "2本まとめてコピー", /^2本をコピーしました/, /the 2 pieces on channels 0 to 1/, "Copy all 2", /残りの2つ/, /other two/],
  3: [/3本を、チャンネル0〜2で/, "3本まとめてコピー", /^3本をコピーしました/, /the 3 pieces on channels 0 to 2/, "Copy all 3", /残りの1つ/, /the other one for/],
  4: [/4本を、チャンネル0〜3で/, "4本まとめてコピー", /^4本をコピーしました/, /the 4 pieces on channels 0 to 3/, "Copy all 4", /数を減らすと/, /With fewer/],
};
const choose = (count) => {
  $("channels-select").value = String(count);
  $("channels-select").dispatchEvent(new window.Event("change", { bubbles: true }));
};
for (const count of [3, 2, 1, 4]) {
  choose(count);
  assert.match($("channels-free").textContent, /「しゃべる」で作り直します。$/);
  const mml = await speak("ずんだもんなのだ。");
  assert.equal(mml.length, count);
  assert.ok(player.voiceQueue.every((piece) => piece.length === count));
  assert.equal($("channels").children.length, count);
  const [pieces, button, copied, english, englishButton, free, englishFree] = TOLD[count];
  assert.match($("channels-free").textContent, free);
  assert.doesNotMatch($("channels-free").textContent, /作り直します/);
  assert.match($("mml-pieces").textContent, pieces);
  assert.equal($("copy-all").textContent, button);
  click("copy-all");
  await sleep(10);
  assert.deepEqual(clipboard.trim().split("\n"), mml);
  assert.match($("copied").textContent, copied);
  click("copy-python");
  await sleep(10);
  assert.equal(clipboard.match(/^ {4}"T80000/gm).length, count);
  // What the page says is about the MML that is there, not about the next choice
  click("language");
  assert.match($("channels-free").textContent, englishFree);
  choose(count === 4 ? 1 : 4);
  assert.match($("channels-free").textContent, /Press Speak again\.$/);
  assert.match($("mml-pieces").textContent, english);
  assert.equal($("copy-all").textContent, englishButton);
  click("language");
  await until(() => !$("studio").hidden, "the link");
  const packed = atob(new URL($("open-studio").href).searchParams.get("mml").replace(/-/g, "+").replace(/_/g, "/"));
  const plain = new Blob([Uint8Array.from(packed, (c) => c.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
  assert.deepEqual((await new Response(plain).text()).split(";"), mml);
  results[`channels${count}`] = mml;
}

console.log("Copying and saving");
choose(3);
const whole = await speak("ずんだもちを、いっしょに食べるのだ。");
const rows = [...$("channels").querySelectorAll("button")];
assert.equal(rows.length, 3);
for (const [channel, button] of rows.entries()) {
  button.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
  await sleep(10);
  assert.equal(clipboard, whole[channel], `channel ${channel}`);
}
click("copy-all");
await sleep(10);
assert.equal(clipboard, whole.join("\n") + "\n");
click("save");
assert.equal(await saved.text(), clipboard);
assert.equal(saved.name, "voice.mml");
click("copy-python");
await sleep(10);
assert.match(clipboard, /VOICEVOX:ずんだもん/);
results.python = clipboard;
results.mochi = whole;
choose(4);

console.log("The link to MML Studio");
await until(() => !$("studio").hidden || !$("studio-long").hidden, "the link, or that it is too long");
if (!$("studio").hidden) {
  const url = new URL($("open-studio").href);
  assert.equal(url.origin + url.pathname, "https://kitao.dev/pyxel/mml-studio/");
  const raw = atob(url.searchParams.get("mml").replace(/-/g, "+").replace(/_/g, "/"));
  const stream = new Blob([Uint8Array.from(raw, (c) => c.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
  assert.deepEqual((await new Response(stream).text()).split(";"), whole);
} else console.log("  too long for a link");

console.log("A long text: begins with the first sentence, and all of it can be copied");
const { SAMPLES } = await import(pathToFileURL(path.join(DOCS, "samples.js")));
const long = SAMPLES.at(-1).text;
await speak(long);
assert.ok(player.voiceQueue.length > 3);

console.log("Stopping, a new text, letters nobody can read");
player.voiceQueue.length = 0;
$("text").value = long;
click("speak");
await until(() => player.voiceQueue.length, "the start");
click("stop");
assert.equal(player.voiceQueue.length, 0);
assert.ok(player.voiceStop);
assert.match($("status").textContent, /^音は止めました。MML を作っています/);
await until(() => !$("mml").hidden, "the MML is made although the sound is stopped");
assert.equal(player.voiceQueue.length, 0, "nothing plays after Stop");
await says(/^音は止めました。MML はできています/);
$("text").value = "★♪";
click("speak");
await until(() => $("status").textContent.includes("しゃべれる文字がありません"), "the message");
await speak("彁と猫");
await says(/読めなかった字があります: 彁/);
$("text").value = " ";
click("speak");
assert.match($("status").textContent, /しゃべる文を入れてください/);

console.log("Each file is fetched once, and what is typed goes nowhere");
const web = await asked();
for (const name of ["voice/sounds.bin", "voice/speaking.bin", "voice/bursts.bin", "kanji/dict.trie.gz", "zundamon.zip"]) {
  assert.equal(web.asked.filter((url) => url === PAGE + name).length, 1, name);
}
assert.ok(web.asked.every((url) => url.startsWith(PAGE) || url.startsWith("https://cdn.jsdelivr.net/pyodide/")), web.asked.join(" "));

if (OUTPUT) fs.writeFileSync(OUTPUT, JSON.stringify(results));
console.log("All passed");
process.exit(0);
