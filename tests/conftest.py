import importlib.util
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def load(path):
    """Opens a program that is not part of a package."""
    spec = importlib.util.spec_from_file_location(path.replace("/", "_")[:-3], ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def reader():
    pytest.importorskip("jpreprocess")
    from pyxel_voice import reading

    return reading.jpreprocess_reader()


@pytest.fixture(scope="session")
def voice():
    import zundamon

    folder = ROOT / "docs" / "voice"
    return zundamon.Voice(*((folder / name).read_bytes() for name in ("sounds.bin", "speaking.bin", "bursts.bin")))


@pytest.fixture(scope="session")
def solver(tmp_path_factory):
    if not shutil.which("cc"):
        pytest.skip("needs a C compiler")
    return load("solver/build.py").native(tmp_path_factory.mktemp("solver"))
