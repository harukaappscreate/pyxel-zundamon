// Runs the page: gives the text to worker.js, and lets player.html play the MML that comes back.
// SPDX-License-Identifier: MIT

import { joinPieces } from "./engine.js";
import { studioLink, toPython, toText } from "./mml.js";
import { SAMPLES } from "./samples.js";
import { TEXT } from "./text.js";

const $ = (id) => document.getElementById(id);
const START_LIMIT_MS = 90_000; // after this, waiting for Pyxel counts as a failure

let language = "en";
let t = TEXT[language];
let header = "";
let job = 0; // number of the current text
let making = false; // is the worker still making it?
let made = false; // is all of it made?
let silent = false; // after Stop nothing is played, but the MML is made to its end, for copying
let stopped = false;
let pieces = [];
let waiting = []; // MML that player.html has not received yet
let waitingSince = 0;
let loading = null; // how much of the files is here: 0 to 1, null when all of them are
let trouble = null; // { code, detail }
let unread = "";
let pressed = false; // no browser lets a page make a sound before somebody pressed something
let mml = null;

const worker = new Worker(new URL("worker.js", import.meta.url), { type: "module" });

// -------------------- What the page says --------------------

const player = () => $("player").contentWindow;
const audio = () => player()?.pyxelContext?.pyodide?._module?.SDL2?.audioContext;

/** The state of the page in one sentence. It is made anew each time, so no old message can stay. */
function status() {
  const window = player();
  const state = window?.voiceState;
  if (trouble) return [t.trouble[trouble.code] + (trouble.detail && ` (${trouble.detail})`), true];
  if (loading !== null && (making || !made)) return [t.loading(Math.floor(loading * 100))];
  if (making && silent) return [t.stoppedMaking];
  if (state === "playing" || (state === "ready" && window.voiceQueue.length)) {
    return [audio()?.state === "suspended" ? t.tap : t.speaking];
  }
  if (making) return [t.making];
  if (waiting.length) {
    const failed = state === "failed" || window?.pyxelContext?.hasFatalError || Date.now() - waitingSince > START_LIMIT_MS;
    return failed ? [t.failed, true] : [t.waiting];
  }
  if (made) return [unread ? t.unread(unread) : stopped ? t.stopped : t.done];
  return [t.idle];
}

function show() {
  const [message, wrong = false] = status();
  if ($("status").textContent !== message) $("status").textContent = message;
  $("status").parentElement.classList.toggle("trouble", wrong);
  $("progress").hidden = loading === null || Boolean(trouble) || (made && !making);
  $("progress").value = loading ?? 0;
}

// -------------------- Speaking --------------------

const options = () => ({
  speed: Number($("speed").value),
  pitch: Number($("pitch").value),
  intonation: Number($("intonation").value),
  channels: Number($("channels-select").value),
});

function speak() {
  const text = $("text").value;
  stopSound();
  job += 1; // whatever still comes from the text before is ignored from now on
  pieces = [];
  made = false;
  stopped = false;
  trouble = null;
  unread = "";
  setMml(null);
  making = Boolean(text.trim());
  silent = !making;
  if (making) worker.postMessage({ type: "speak", id: job, text, options: options() });
  else trouble = { code: "empty", detail: "" };
  show();
}

function stopSound() {
  waiting = [];
  silent = true;
  stopped = true;
  const window = player();
  if (window?.voiceQueue) {
    window.voiceQueue.length = 0;
    window.voiceStop = true;
  }
}

worker.addEventListener("error", (event) => {
  making = false;
  trouble = { code: "browser", detail: event.message || "" };
  show();
});

worker.addEventListener("message", ({ data }) => {
  if (data.type === "started") header = data.header;
  if (data.type === "progress") {
    const share = data.done / data.total;
    loading = share < 1 ? share : null;
  }
  if (data.type === "error" && (data.id === undefined || data.id === job)) {
    trouble = { code: data.code, detail: data.detail };
    if (data.id !== undefined) making = false;
    loading = null;
  }
  if (data.id === job && data.type === "piece") {
    pieces.push(data.mml);
    if (!silent) {
      if (!waiting.length) waitingSince = Date.now();
      waiting.push(data.mml);
    }
  }
  if (data.id === job && data.type === "done") {
    making = false;
    made = true;
    unread = [...new Set(data.unread)].join("");
    setMml(joinPieces(pieces, header));
  }
  show();
});

// -------------------- The Pyxel screen --------------------

// Pyxel waits for a press before it starts, as every browser demands. A press on this page is told to it
function wakePlayer() {
  if (pressed) player()?.pyxelContext?.resolveInput?.();
}

function resumeSound() {
  if (audio()?.state === "suspended") audio().resume();
}

function connect() {
  wakePlayer();
  const window = player();
  // "" means that Pyxel is not running yet, so the MML stays here
  if (waiting.length && ["ready", "playing"].includes(window?.voiceState)) window.voiceQueue.push(...waiting.splice(0));
  show();
}

for (const name of ["pointerdown", "click", "keydown"]) {
  addEventListener(name, () => {
    pressed = true;
    wakePlayer();
    resumeSound();
  });
}
setInterval(connect, 50);

// -------------------- Handing out the MML --------------------

function setMml(value) {
  mml = value;
  $("mml").hidden = !mml;
  $("copied").textContent = "";
  showStudio();
  showChannels();
  if (!mml) return;
  $("mml-pieces").textContent = t.pieces(mml.length);
  $("copy-all").textContent = t.copyAll(mml.length);
  $("mml-size").textContent = t.size(mml.reduce((sum, code) => sum + code.length, 0));
  $("channels").replaceChildren(
    ...mml.map((code, channel) => {
      const row = document.createElement("li");
      const name = document.createElement("span");
      name.textContent = t.channel(channel);
      const start = document.createElement("code");
      start.textContent = code.slice(0, 160);
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = t.copy;
      button.setAttribute("aria-label", t.copyChannel(channel));
      button.addEventListener("click", () => copy(code, t.channel(channel)));
      row.append(name, start, button);
      return row;
    }),
  );
}

let studio = null; // the link to MML Studio, null if the MML is too long for one

async function showStudio() {
  const now = mml;
  studio = null;
  $("studio").hidden = true;
  $("studio-long").hidden = true;
  if (!mml) return;
  const link = await studioLink(mml);
  if (now !== mml) return; // there is a newer text already
  studio = link;
  $("studio").hidden = !link;
  $("studio-long").hidden = Boolean(link);
  if (link) $("open-studio").href = link;
}

async function copy(text, name) {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    // Older browsers copy from a text field
    const area = document.createElement("textarea");
    area.value = text;
    document.body.append(area);
    area.select();
    const ok = document.execCommand("copy");
    area.remove();
    if (!ok) {
      $("copied").textContent = t.notCopied;
      return;
    }
  }
  $("copied").textContent = t.copied(name, text.length);
}

function save() {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([toText(mml)], { type: "text/plain" }));
  link.download = "voice.mml";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
}

$("copy-all").addEventListener("click", () => copy(toText(mml), t.all(mml.length)));
$("copy-python").addEventListener("click", () => copy(toPython(mml), t.python));
$("save").addEventListener("click", save);
$("copy-studio").addEventListener("click", () => copy(studio, t.link));

// -------------------- Buttons and fields --------------------

$("speak").addEventListener("click", speak);
$("stop").addEventListener("click", () => {
  stopSound();
  show();
});

const SHOW = {
  speed: (value) => t.times(value.toFixed(2)),
  pitch: (value) => (value > 0 ? `+${value}` : `${value}`),
  intonation: (value) => t.times(value.toFixed(1)),
};
const showStyle = () => {
  for (const [id, form] of Object.entries(SHOW)) $(`${id}-value`).textContent = form(Number($(id).value));
};
for (const id of Object.keys(SHOW)) $(id).addEventListener("input", showStyle);

/** What is left for a game, and that the MML below is still the one from before the choice */
function showChannels() {
  const count = options().channels;
  $("channels-free").textContent = t.free(count) + (mml && mml.length !== count ? t.again : "");
}
$("channels-select").addEventListener("change", showChannels);

// -------------------- The language of the page --------------------

function setLanguage(next) {
  language = next;
  t = TEXT[language];
  document.documentElement.lang = language;
  document.title = t.title;
  $("language").textContent = t.other;
  $("language").lang = language === "en" ? "ja" : "en";
  $("player").title = t.player;
  $("samples").setAttribute("aria-label", t.samples);
  $("samples").replaceChildren(
    ...SAMPLES.map(({ name, text }) => {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = name[language];
      button.addEventListener("click", () => ($("text").value = text));
      return button;
    }),
  );
  showStyle(); // a browser may remember the sliders after a reload
  showChannels();
  if (mml) setMml(mml);
  show();
}

$("language").addEventListener("click", () => {
  setLanguage(language === "en" ? "ja" : "en");
  try {
    localStorage.setItem("pyxel-zundamon-language", language);
  } catch {
    // A private window may forget it
  }
});

let kept = "en";
try {
  kept = localStorage.getItem("pyxel-zundamon-language");
} catch {
  // Then the page starts in English
}
setLanguage(kept === "ja" ? "ja" : "en");
