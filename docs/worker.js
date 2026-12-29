// Does the heavy work of making a voice in the background, so that the page never freezes.
// SPDX-License-Identifier: MIT

import { Engine, PYODIDE_VERSION, explain, matches } from "./engine.js";

const PYODIDE_MODULE = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/pyodide.mjs`;
const CACHE = "pyxel-zundamon-1";

async function loadPyodide(places, packageBaseUrl) {
  const { loadPyodide: load } = await import(PYODIDE_MODULE);
  let failure;
  for (const indexURL of places) {
    try {
      return await load({ indexURL, packageBaseUrl });
    } catch (error) {
      failure = error;
    }
  }
  throw failure;
}

// Large files are kept in the browser, so that they are fetched only once
async function openCache() {
  try {
    return await caches.open(CACHE);
  } catch {
    return null;
  }
}

async function download(url, options, progress) {
  const response = await fetch(url, options);
  if (!response.ok) throw new Error(`${response.status} from ${url}`);
  const parts = [];
  let size = 0;
  const reader = response.body.getReader();
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    parts.push(value);
    size += value.length;
    progress(size);
  }
  return new Uint8Array(await new Blob(parts).arrayBuffer());
}

async function fetchBytes(url, sha256, progress = () => {}) {
  // Small files without a checksum are not kept: always look for a newer one
  if (!sha256) return download(url, { cache: "no-cache" }, progress);
  const cache = await openCache();
  const kept = await cache?.match(url);
  if (kept) {
    const bytes = new Uint8Array(await kept.arrayBuffer());
    if (await matches(bytes, sha256)) {
      progress(bytes.length);
      return bytes;
    }
  }
  const bytes = await download(url, {}, progress);
  if (!(await matches(bytes, sha256))) throw new Error(`the content is not the expected version: ${url}`);
  await cache?.put(url, new Response(bytes)).catch(() => {});
  return bytes;
}

const engine = new Engine({
  loadPyodide,
  fetchBytes,
  base: new URL("./", self.location.href),
  report: (done, total) => postMessage({ type: "progress", done, total }),
});

let newest = 0;

async function speak({ id, text, options }) {
  newest = id;
  const pieces = engine.make(text, options);
  for (;;) {
    const { value, done } = await pieces.next();
    if (newest !== id) return void pieces.return();
    if (done) {
      postMessage({ type: "done", id, unread: value });
      return;
    }
    postMessage({ type: "piece", id, mml: value });
    // Lets a newer text come in. Then this one ends here
    await new Promise((resolve) => setTimeout(resolve));
    if (newest !== id) return void pieces.return();
  }
}

addEventListener("message", async ({ data }) => {
  try {
    if (data.type === "speak") await speak(data);
  } catch (error) {
    fail(error, data.id);
  }
});

function fail(error, id) {
  console.warn(error);
  const { code, detail } = explain(error);
  postMessage({ type: "error", id, code, detail });
}

engine.start().then(() => postMessage({ type: "started", header: engine.header }), fail);
