// Shapes the MML for copying and saving.
// SPDX-License-Identifier: MIT

/** One channel on each line: channels 0, 1, 2 and 3 from the top. */
export function toText(mml) {
  return mml.join("\n") + "\n";
}

const STUDIO = "https://kitao.dev/pyxel/mml-studio/";
// The site took links of 64,000 characters and refused 100,000 (tried on 29 December 2026)
const STUDIO_LIMIT = 60_000;

/**
 * A link that opens Pyxel's own MML Studio with these four pieces in it, or null if it would be too long.
 * The Studio reads them from "?mml=": joined with ";", packed with deflate, written as base64url.
 */
export async function studioLink(mml) {
  const packed = new Blob([mml.join(";")]).stream().pipeThrough(new CompressionStream("deflate-raw"));
  const bytes = new Uint8Array(await new Response(packed).arrayBuffer());
  if ((bytes.length * 4) / 3 > STUDIO_LIMIT) return null;
  let text = "";
  for (const byte of bytes) text += String.fromCharCode(byte);
  return `${STUDIO}?mml=${btoa(text).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "")}`;
}

const CREDIT = `# Voice: an unofficial imitation of VOICEVOX:ずんだもん. Please write "VOICEVOX:ずんだもん" when you publish it
# 声：VOICEVOX:ずんだもん の声をまねた物（非公式）。公開するときは「VOICEVOX:ずんだもん」と書いてください
# Rules / 使い方の決まり: https://zunko.jp/con_ongen_kiyaku.html
`;

/** A Python program that runs as it is. */
export function toPython(mml) {
  return `# Needs only Pyxel (pip install -U pyxel, checked with 3.0.8)
${CREDIT}import pyxel

MML = [
${mml.map((code) => `    ${JSON.stringify(code)},`).join("\n")}
]

pyxel.init(160, 120, title="Voice")
sounds = []
for code in MML:
    sound = pyxel.Sound()
    sound.mml(code)
    sounds.append(sound)
# Everything is made first, so that the four channels start together
for channel, sound in enumerate(sounds):
    pyxel.play(channel, sound)
pyxel.show()
`;
}
