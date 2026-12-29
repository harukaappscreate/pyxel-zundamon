"""Packs the net that knows how ずんだもん speaks: python tools/pack_speaking.py NET.npz

NET.npz comes from the learning (its way is written down in 音の表の作り方.md). The weights are kept in
8 bits with one size for every output of a layer.

SPDX-License-Identifier: MIT
"""

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from zundamon.numbers import pack  # noqa: E402


def small(weights):
    size = np.abs(weights).max(tuple(range(weights.ndim - 1)), keepdims=True) / 127 + 1e-12
    return np.round(weights / size).astype(np.int8), size.astype("<f4")


def main(source):
    net = np.load(source)
    distances = net["dil"].astype("<i4")
    names = {"in": net["ein"], "out": net["out"]}
    for layer in range(len(distances)):
        names[f"near{layer}"] = net[f"w{layer}"]
        names[f"back{layer}"] = net[f"o{layer}"]
    arrays = {"distances": distances, "base": net["ob"].astype("<f4")}
    for layer in range(len(distances)):
        arrays[f"base{layer}"] = net[f"b{layer}"].astype("<f4")
    for name, weights in names.items():
        arrays[name], arrays[f"{name}_size"] = small(weights)
    data = pack({"voice": "VOICEVOX:ずんだもん"}, arrays)
    (ROOT / "docs" / "voice" / "speaking.bin").write_bytes(data)
    print(f"docs/voice/speaking.bin: {len(data) / 1000:.0f} KB")


if __name__ == "__main__":
    main(sys.argv[1])
