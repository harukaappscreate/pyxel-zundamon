"""A small file for many numbers: a list of their names and shapes, and the numbers, packed with zlib.

SPDX-License-Identifier: MIT
"""

import json
import zlib

import numpy as np


def unpack(data):
    """Returns (what the file says about itself, the arrays by name)."""
    raw = zlib.decompress(data)
    size = int.from_bytes(raw[:4], "little")
    head = json.loads(raw[4:4 + size])
    place = 4 + size
    arrays = {}
    for name, kind, shape in head["arrays"]:
        count = int(np.prod(shape))
        arrays[name] = np.frombuffer(raw, kind, count, place).reshape(shape)
        place += count * np.dtype(kind).itemsize
    return head, arrays


def pack(head, arrays):
    """The other way round, for the tools that build the files."""
    listed = [[name, array.dtype.str, list(array.shape)] for name, array in arrays.items()]
    head = json.dumps({**head, "arrays": listed}, separators=(",", ":")).encode()
    return zlib.compress(len(head).to_bytes(4, "little") + head + b"".join(a.tobytes() for a in arrays.values()), 9)
