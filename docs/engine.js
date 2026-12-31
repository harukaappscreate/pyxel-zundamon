// Turns a text into MML. Runs in worker.js in a browser, and in Node for the tests.
// SPDX-License-Identifier: MIT
//
// - The dictionary (kanji/, WebAssembly) reads the text.
// - The Python packages pyxel_voice and zundamon, in Pyodide (Python for browsers), work out what the
//   voice does and write the MML.
// - solver.js (WebAssembly) finds the waves of Pyxel for it.

import { openSolver } from "./solver.js";

export const PYODIDE_VERSION = "314.0.8";
// From the same place as Pyxel itself, so that the browser downloads it only once
export const PYODIDE_URLS = [
  `https://kitao.dev/pyxel/pyodide/v${PYODIDE_VERSION}/`,
  `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`,
];
const PACKAGE_URL = PYODIDE_URLS[1];
const PYTHON_SIZE = 14_000_000; // Pyodide with numpy, a rough size, only for showing the progress

// The numbers are the slots of reserve() in kanji_reader.wasm
const KANJI_FILES = [
  [0, "metadata.json"], [1, "char_def.bin"], [2, "matrix.mtx"], [3, "dict.trie"],
  [4, "dict.valsidx"], [5, "dict.vals"], [6, "dict.wordsidx"], [7, "dict.words"], [9, "unk.bin"],
];
const KANJI_TEXT = 8;
const VOICE_FILES = ["sounds.bin", "speaking.bin", "bursts.bin"];

const SETUP = `
import sys
sys.path.insert(0, "/voice")
import numpy as np
from pyodide.ffi import to_js
from pyxel_voice import reading
import zundamon
from zundamon.mml import HEADER

files = []
for name in ("sounds.bin", "speaking.bin", "bursts.bin"):
    with open("/voice/" + name, "rb") as file:
        files.append(file.read())
voice = zundamon.Voice(*files)

def solve(colour, breath, voiced, pitch, frame_ms, channels):
    parts = [to_js(np.ascontiguousarray(part, np.float32).ravel()) for part in (colour, breath, voiced, pitch)]
    ticks, keys, volumes = (np.asarray(part.to_py()) for part in run_solver(*parts, frame_ms, channels))
    return ticks.tolist(), keys.reshape(-1, 8).tolist(), volumes.reshape(-1, 4).tolist()

def read(sentence):
    return reading.words_from_csv(read_kanji(sentence))

def begin(text, pitch, speed, intonation, channels):
    """Returns the pieces of this text and the list of what nobody could read. Every text keeps its own"""
    unread = []
    style = zundamon.Style(pitch=pitch, speed=speed, intonation=intonation, channels=channels)
    return zundamon.build_pieces(text, voice, solve, read, style, unread), unread

def advance(pieces):
    return next(pieces, None)
`;

/** Something that went wrong. code: "start" (something could not be loaded), "silent" or "other". */
export class Trouble extends Error {
  constructor(code, detail = "") {
    super(detail || code);
    this.code = code;
    this.detail = detail;
  }
}

/** Finds out what kind of trouble an error is. */
export function explain(error) {
  if (error instanceof Trouble) return error;
  const detail = lastLine(error);
  return detail.includes("nothing to speak") ? new Trouble("silent") : new Trouble("other", detail);
}

/** Checks the content, so that nothing broken or changed on the way is used. */
export async function matches(bytes, sha256) {
  if (!sha256) return true;
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  return sha256 === [...digest].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

export class Engine {
  /**
   * loadPyodide: starts Pyodide (gets the places to load it from, returns Pyodide)
   * fetchBytes: (url, SHA-256 of the content, function that is told the progress) => Uint8Array
   * base: where this page is
   * report: is told (amount done, whole amount)
   */
  constructor({ loadPyodide, fetchBytes, base, report = () => {} }) {
    Object.assign(this, { loadPyodide, fetchBytes, base, report });
    this.starting = null;
  }

  /** Fetches everything, once. After a failure, the next call may try again. */
  start() {
    this.starting ??= this.open().catch((error) => {
      this.starting = null;
      throw new Trouble("start", lastLine(error));
    });
    return this.starting;
  }

  async open() {
    const get = (name, sha256, progress) => this.fetchBytes(new URL(name, this.base), sha256, progress);
    const listed = async (folder) =>
      Object.entries(JSON.parse(new TextDecoder().decode(await get(`${folder}/files.json`)))).map(
        ([name, file]) => ({ name: `${folder}/${name}`, ...file }),
      );
    const files = [...(await listed("kanji")), ...(await listed("voice"))];

    let failed = false;
    let python = 0;
    const done = files.map(() => 0);
    const total = files.reduce((sum, { size }) => sum + size, PYTHON_SIZE);
    // What still arrives after a failure is not worth a word
    const show = () => failed || this.report(Math.min(python + done.reduce((a, b) => a + b, 0), total - 1), total);
    show();
    try {
      const [, solver, ...bytes] = await Promise.all([
        this.openPython().then(() => {
          python = PYTHON_SIZE;
          show();
        }),
        Promise.all([get("solver.wasm"), get("waves.bin")]).then((parts) => openSolver(...parts)),
        ...files.map(({ name, sha256 }, index) =>
          get(name, sha256, (size) => {
            done[index] = size;
            show();
          }),
        ),
      ]);
      const content = Object.fromEntries(files.map(({ name }, index) => [name, bytes[index]]));
      for (const name of VOICE_FILES) this.python.FS.writeFile(`/voice/${name}`, content[`voice/${name}`]);
      this.python.globals.set("read_kanji", await openDictionary(content));
      this.python.globals.set("run_solver", solver);
      this.python.runPython(SETUP);
      this.header = this.python.globals.get("HEADER");
      this.report(1, 1);
    } catch (error) {
      failed = true;
      throw error;
    }
  }

  async openPython() {
    const [python, ...packs] = await Promise.all([
      this.loadPyodide(PYODIDE_URLS, PACKAGE_URL),
      ...["pyxel_voice.zip", "zundamon.zip"].map((name) => this.fetchBytes(new URL(name, this.base))),
    ]);
    for (const pack of packs) python.unpackArchive(pack, "zip", { extractDir: "/voice" });
    await python.loadPackage("numpy", { messageCallback: () => {} });
    // Pyodide does not say when it did not arrive, but then this fails
    python.runPython("import numpy");
    this.python = python;
  }

  /** Yields the MML of each part, one piece for each channel (1 to 4). At last it returns the characters nobody could read. */
  async *make(text, { pitch = 0, speed = 1, intonation = 1, channels = 4 } = {}) {
    await this.start();
    const get = (name) => this.python.globals.get(name);
    const made = get("begin")(text, pitch, speed, intonation, channels);
    const [pieces, unread] = made.toJs({ depth: 1 });
    made.destroy();
    const advance = get("advance");
    try {
      for (;;) {
        const piece = advance(pieces);
        if (!piece) break;
        const mml = piece.toJs();
        piece.destroy();
        yield mml;
      }
      return unread.toJs();
    } finally {
      pieces.destroy();
      unread.destroy();
    }
  }
}

/** Opens the dictionary. Returns a function that reads a sentence (one line for each word). */
async function openDictionary(content) {
  const unpack = async (name) => {
    const stream = new Blob([content[`kanji/${name}.gz`]]).stream().pipeThrough(new DecompressionStream("gzip"));
    return new Uint8Array(await new Response(stream).arrayBuffer());
  };
  const [program, ...parts] = await Promise.all([
    unpack("kanji_reader.wasm"),
    ...KANJI_FILES.map(([, name]) => unpack(name)),
  ]);
  const { instance } = await WebAssembly.instantiate(program, {});
  const reader = instance.exports;
  const put = (slot, bytes) => {
    const place = reader.reserve(slot, bytes.length);
    new Uint8Array(reader.memory.buffer).set(bytes, place);
  };
  const result = () =>
    new TextDecoder().decode(new Uint8Array(reader.memory.buffer, reader.result_ptr(), reader.result_len()));
  KANJI_FILES.forEach(([slot], index) => put(slot, parts[index]));
  if (reader.open()) throw new Error(`the dictionary does not open: ${result()}`);
  return (text) => {
    put(KANJI_TEXT, new TextEncoder().encode(text));
    if (reader.read()) throw new Error(`the dictionary does not read: ${result()}`);
    return result();
  };
}

/** Joins the MML of all parts into one piece for each channel. They play without a break. */
export function joinPieces(pieces, header) {
  return pieces[0].map(
    (_, channel) => header + pieces.map((piece) => piece[channel].slice(header.length)).join(""),
  );
}

/** The last line of an error. In an error from Python, that is the one that says what happened. */
function lastLine(error) {
  const lines = String(error?.message ?? error).trim().split("\n");
  return lines[lines.length - 1].replace(/^\w*(Error|Exception): /, "");
}
