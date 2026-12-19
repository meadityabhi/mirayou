"""Brand assets are the MiraYou ones, and every page that shows one still finds it.

Wave 2 of the rebrand replaced the images under assets/: the wordmark, the hero
and popover screenshots, the comparison card, the hook GIF, the site's og image.
A half-done rename leaves broken <img> tags or the old Freefall artwork on a
page, so this checks the files, their sizes, and every reference to them."""

import hashlib
import re
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
DOCS = ROOT / "docs"
REF = re.compile(r"(?:\.\./)*assets/mirayou-[\w.-]+")

SIZES = {
    "mirayou-logo-light.png": (1836, 412),
    "mirayou-logo-dark.png": (1836, 412),
    "mirayou-readme-hero-light.png": (1600, 800),
    "mirayou-readme-hero-dark.png": (1600, 800),
    "mirayou-app-popover-light.png": (720, 762),
    "mirayou-app-popover-dark.png": (720, 762),
    "mirayou-feature-compare.png": (1600, 900),
}
# The pages and files that display assets. The public docs tree mirrors the
# three assets the site uses, so its references are resolved next to it.
PAGES = [ROOT / "README.md"] + sorted(DOCS.rglob("*.html")) + [DOCS / "llms.txt"]


def test_no_freefall_asset_files_or_references_survive():
    assert not list(ASSETS.glob("freefall-*"))
    assert not list((DOCS / "assets").glob("freefall-*"))
    for page in PAGES:
        text = page.read_text(encoding="utf-8")
        assert "assets/freefall-" not in text, page.relative_to(ROOT)


def test_every_referenced_asset_exists_where_the_page_looks_for_it():
    missing = []
    seen = set()
    for page in PAGES:
        for ref in REF.findall(page.read_text(encoding="utf-8")):
            target = page.parent / ref
            if not target.is_file():
                missing.append(f"{page.relative_to(ROOT)} -> {ref}")
            seen.add(target.resolve())
    assert missing == []
    assert (ASSETS / "mirayou-hook-talk-small.gif").resolve() in seen


def test_the_wordmark_and_screenshots_are_real_images_at_full_size():
    for name, size in SIZES.items():
        with Image.open(ASSETS / name) as im:
            assert im.size == size, name
            if name.startswith("mirayou-logo-"):
                assert im.mode == "RGBA", name
                assert im.getpixel((0, 0))[3] == 0, f"{name}: logo background is not transparent"


def test_the_hook_gif_keeps_its_full_timeline():
    with Image.open(ASSETS / "mirayou-hook-talk-small.gif") as im:
        assert im.size == (600, 600)
        assert im.n_frames == 114
        assert im.info.get("loop") == 0
        assert [f.info.get("duration") for f in _frames(im)][:4] == [70, 60, 70, 70]


def _frames(im):
    for i in range(im.n_frames):
        im.seek(i)
        yield im


def test_the_docs_copies_match_the_repo_assets():
    for name in ["mirayou-hook-talk-small.gif", "mirayou-logo-light.png", "mirayou-logo-dark.png"]:
        a = hashlib.sha256((ASSETS / name).read_bytes()).hexdigest()
        b = hashlib.sha256((DOCS / "assets" / name).read_bytes()).hexdigest()
        assert a == b, name
    with Image.open(DOCS / "og.png") as im:
        assert im.size == (1200, 630)
