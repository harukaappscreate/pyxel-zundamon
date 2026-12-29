// Runs docs/worker.js in a thread of Node instead of a browser.
// It hands out the files of docs/ as if the page were at https://example.github.io/my-repo/.
import fs from "node:fs";
import { registerHooks } from "node:module";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { parentPort } from "node:worker_threads";

export const PAGE = "https://example.github.io/my-repo/";
const DOCS = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../docs");
// Without a net, VOICE_FILES can name a folder with the files fetched before, numpy for Pyodide included
const FILES = process.env.VOICE_FILES;
const wheel = FILES && fs.readdirSync(FILES).find((name) => /^numpy-.*\.whl$/.test(name));
const NUMPY = wheel ? path.join(FILES, wheel) : null;

if (parentPort) {
  const asked = [];
  const real = globalThis.fetch;
  globalThis.fetch = async (url, options) => {
    url = String(url);
    asked.push(url);
    const name = url.split("/").pop();
    let file = url.startsWith(PAGE) ? path.join(DOCS, url.slice(PAGE.length)) : null;
    
    if (!file) return real(url, options);
    if (!fs.existsSync(file)) return new Response("", { status: 404 });
    return new Response(fs.readFileSync(file));
  };
  const kept = new Map();
  globalThis.caches = {
    open: async () => ({
      match: async (url) => kept.get(String(url))?.clone(),
      put: async (url, response) => void kept.set(String(url), response),
    }),
  };
  Object.defineProperty(globalThis, "self", { value: { location: { href: `${PAGE}worker.js` } } });
  globalThis.postMessage = (message) => parentPort.postMessage(message);
  globalThis.addEventListener = (name, listen) =>
    parentPort.on("message", (data) => {
      if (data.type === "asked") parentPort.postMessage({ type: "asked", asked, kept: kept.size });
      else listen({ data });
    });

  // The same version of Pyodide from npm instead of the CDN
  registerHooks({
    resolve(specifier, context, next) {
      if (specifier.startsWith("https://cdn.jsdelivr.net/pyodide/v314.0.8/")) {
        return { url: "test:pyodide", shortCircuit: true };
      }
      return next(specifier, context);
    },
    load(url, context, next) {
      if (url !== "test:pyodide") return next(url, context);
      const real = import.meta.resolve("pyodide");
      const source = `import { loadPyodide as load } from ${JSON.stringify(real)};
        import fs from "node:fs";
        const numpy = ${JSON.stringify(NUMPY)};
        export async function loadPyodide() {
          const python = await load({ packageCacheDir: process.env.PYODIDE_CACHE });
          if (numpy) python.loadPackage = async () => python.unpackArchive(
            new Uint8Array(fs.readFileSync(numpy)), "wheel", { extractDir: "/lib/python3.14/site-packages" });
          return python;
        }`;
      return { format: "module", source, shortCircuit: true };
    },
  });
  await import(pathToFileURL(path.join(DOCS, "worker.js")));
}
