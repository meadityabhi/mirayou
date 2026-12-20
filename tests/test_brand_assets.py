"""Brand assets are the MiraYou ones, and every page that shows one still finds it.

Wave 2 of the rebrand replaced the images under assets/: the wordmark, the hero
and popover screenshots, the comparison card, the hook GIF, the site's og image.
A half-done rename leaves broken <img> tags or the old Freefall artwork on a
page, so this checks the files, their sizes, and every reference to them."""

import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

import pytest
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
        assert "freefall/favicon" not in text, page.relative_to(ROOT)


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


@pytest.mark.skipif(sys.platform != "darwin" or not shutil.which("iconutil"), reason="macOS iconutil")
def test_the_app_icon_covers_every_macos_size(tmp_path):
    icns = ROOT / "app" / "Resources" / "AppIcon.icns"
    iconset = tmp_path / "AppIcon.iconset"
    subprocess.run(
        ["iconutil", "-c", "iconset", str(icns), "-o", str(iconset)],
        check=True,
        capture_output=True,
    )
    expected = {
        "icon_16x16.png": 16,
        "icon_16x16@2x.png": 32,
        "icon_32x32.png": 32,
        "icon_32x32@2x.png": 64,
        "icon_128x128.png": 128,
        "icon_128x128@2x.png": 256,
        "icon_256x256.png": 256,
        "icon_256x256@2x.png": 512,
        "icon_512x512.png": 512,
        "icon_512x512@2x.png": 1024,
    }
    for name, px in expected.items():
        with Image.open(iconset / name) as im:
            assert im.size == (px, px), name
    with Image.open(iconset / "icon_512x512@2x.png") as im:
        assert im.getpixel((4, 4))[3] == 0, "icon corners should stay transparent"


def test_the_favicon_is_the_rocket_tile():
    svg = (DOCS / "favicon.svg").read_text(encoding="utf-8")
    root = ElementTree.fromstring(svg)
    assert root.get("viewBox") == "0 0 64 64"
    assert 'rx="14.4"' in svg  # midnight squircle tile
    assert 'fill="url(#body)"' in svg  # ruby rocket body
    assert "#d91c41" in svg and "#ff6a80" in svg  # crimson ruby, not saffron
    assert "#f5efe8" in svg  # ivory porthole
    assert "url(#spark)" not in svg  # the old monogram spark is gone

