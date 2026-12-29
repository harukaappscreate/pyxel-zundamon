"""Everything that is made from other files is up to date, and the page says what it has to say."""

import io
import re
import zipfile

import pytest
from conftest import ROOT, load

build = load("web/build.py")


def content(data):
    """What is in a zip. The packed bytes themselves depend on the version of zlib."""
    with zipfile.ZipFile(io.BytesIO(data)) as pack:
        return {name: pack.read(name) for name in pack.namelist()}


@pytest.mark.parametrize("name", build.PACKAGES)
def test_packages_are_up_to_date(name):
    assert content((ROOT / "docs" / f"{name}.zip").read_bytes()) == content(build.package(name)), "run python web/build.py"


@pytest.mark.parametrize("folder", list(build.LISTS))
def test_lists_are_up_to_date(folder):
    assert (ROOT / "docs" / folder / "files.json").read_text(encoding="utf-8") == build.listed(folder)


def test_page_and_script_use_the_same_names():
    page = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    script = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
    known = set(re.findall(r'id="([\w-]+)"', page))
    assert set(re.findall(r'\$\("([\w-]+)"\)', script)) <= known


JAPANESE = ("非公式", "政治", "宗教", "同じ決まり", "権利者の方から求めがあれば")
ENGLISH = ("nofficial", "politics or religion", "the same rules", "If the rights holders ask")


@pytest.mark.parametrize("name, needed", [
    ("docs/index.html", JAPANESE + ENGLISH), ("docs/voice/LICENSE.txt", ("非公式", "政治", "宗教", "同じ決まり", "nofficial", "politics and religion", "the same rules")),
    ("README.md", ENGLISH), ("README.ja.md", JAPANESE)])
def test_credit_and_rules_are_there(name, needed):
    text = (ROOT / name).read_text(encoding="utf-8")
    for words in (*needed, "VOICEVOX:ずんだもん", "zunko.jp/con_ongen_kiyaku.html"):
        assert words in text, words


def test_both_languages_have_the_same_words():
    script = (ROOT / "docs" / "text.js").read_text(encoding="utf-8")
    english, japanese = script.split("  ja: {")
    names = re.compile(r"^ +(\w+): ", re.M)
    assert names.findall(english.split("  en: {")[1]) == names.findall(japanese)


def test_copied_program_names_the_voice():
    assert "VOICEVOX:ずんだもん" in (ROOT / "docs" / "mml.js").read_text(encoding="utf-8")


def test_the_table_is_not_said_to_be_mit():
    assert "docs/voice/LICENSE.txt" in (ROOT / "LICENSE").read_text(encoding="utf-8")
