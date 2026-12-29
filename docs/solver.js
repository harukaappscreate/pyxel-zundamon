// Opens solver.wasm, which finds the four waves for every period of the voice (its source is solver/solver.c).
// SPDX-License-Identifier: MIT

const PLACES = ["ints_in", "floats_in", "noise_in"]; // where the three parts of waves.bin go

/**
 * program: solver.wasm, waves: waves.bin (both made by solver/build.py)
 * Returns a function: (colour, breath, voiced, pitch, length of a frame in ms) => [ticks, keys, volumes].
 * The first four are Float32Arrays with the numbers of each frame, one frame after the other.
 */
export async function openSolver(program, waves) {
  const { instance } = await WebAssembly.instantiate(program, {});
  const wasm = instance.exports;
  const put = (place, numbers) => {
    const bytes = new Uint8Array(numbers.buffer, numbers.byteOffset, numbers.byteLength);
    new Uint8Array(wasm.memory.buffer).set(bytes, place);
  };
  const content = waves.slice();
  const sizes = new Int32Array(content.buffer, 0, PLACES.length);
  let at = sizes.byteLength;
  PLACES.forEach((name, index) => {
    const length = sizes[index] * 4;
    put(wasm[name](), content.subarray(at, at + length));
    at += length;
  });
  wasm.setup();

  return (colour, breath, voiced, pitch, frameMs) => {
    if (pitch.length > wasm.most_frames()) throw new Error("this part of the text is too long");
    put(wasm.colour_in(), colour);
    put(wasm.breath_in(), breath);
    put(wasm.voiced_in(), voiced);
    put(wasm.pitch_in(), pitch);
    const count = wasm.sentence(pitch.length, frameMs);
    const { buffer } = wasm.memory;
    return [
      new Int32Array(buffer, wasm.ticks_out(), count).slice(),
      new Int32Array(buffer, wasm.keys_out(), count * 8).slice(),
      new Float32Array(buffer, wasm.volumes_out(), count * 4).slice(),
    ];
  };
}
