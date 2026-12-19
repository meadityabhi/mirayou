"""The rename kept working for whoever installed this as Freefall.

MiraYou used to be called Freefall, and the names that carried that are the ones a
user cannot edit: the environment they exported, the folder holding their per-app
notes, consent and downloaded speech models, and the config file they wrote. This
file is the contract that those still work, and that the new names win when both
exist. It also proves the one thing a rebrand most often leaks: a source file that
reads the old name directly instead of going through `legacy`.
"""

import re
from pathlib import Path

import pytest

from mirayou import legacy
from mirayou.config import (
    CONFIG_PATHS,
    CWD_CONFIG,
    LEGACY_CWD_CONFIG,
    MIRAYOU_ENVS,
    default_data_dir,
    load_config,
)


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A machine that has never run this program, then whichever folder we plant."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls, *_a, **_k: tmp_path))
    for name in list(__import__("os").environ):
        if name.startswith(("FREEFALL_", "MIRAYOU_")):
            monkeypatch.delenv(name, raising=False)
    return tmp_path


def test_an_old_variable_becomes_a_new_one_without_losing_an_explicit_new_value():
    env = {"FREEFALL_PROVIDER": "kourier:deepseek-v4.1-flash", "FREEFALL_STT": "", "MIRAYOU_DECIDER": "local"}
    assert legacy.adopt_legacy_env(env) == 1
    assert env["MIRAYOU_PROVIDER"] == "kourier:deepseek-v4.1-flash"
    assert "MIRAYOU_DECIDER" in env and env["MIRAYOU_DECIDER"] == "local"
    assert "MIRAYOU_STT" not in env, "an empty value is not a value to copy"


def test_every_old_name_maps_to_the_new_one_and_back():
    assert legacy.legacy_env("MIRAYOU_DATA_DIR") == "FREEFALL_DATA_DIR"
    assert legacy.legacy_env("OPENAI_API_KEY") == "OPENAI_API_KEY", "a provider key is not ours to rename"


def test_a_blank_value_is_still_a_value_the_old_way_set_it(home, monkeypatch):
    """`FREEFALL_DATA_DIR=""` meant "blank", which config rejects. Falling back to
    the default instead would hide the mistake behind a folder the user did not pick."""
    monkeypatch.setenv("FREEFALL_DATA_DIR", "")
    assert legacy.env_raw("MIRAYOU_DATA_DIR") == ""
    monkeypatch.setenv("MIRAYOU_DATA_DIR", "/somewhere")
    assert legacy.env_raw("MIRAYOU_DATA_DIR") == "/somewhere"


def test_the_data_folder_is_the_new_one_once_it_exists(home):
    assert default_data_dir() == home / ".mirayou", "nothing stored yet: use the new name"
    (home / ".freefall").mkdir()
    assert default_data_dir() == home / ".freefall", "the old folder still holds the notes and models"
    (home / ".mirayou").mkdir()
    assert default_data_dir() == home / ".mirayou", "a migrated folder wins"


def test_the_old_folder_moves_into_place_and_its_contents_come_with_it(home):
    old = home / ".freefall"
    (old / "catalog").mkdir(parents=True)
    (old / "app-notes.json").write_text('{"apps":{}}')
    (home / ".config" / "freefall").mkdir(parents=True)
    (home / ".config" / "freefall" / "config.toml").write_text('provider = "kourier:deepseek-v4.1-flash"\n')
    assert legacy.adopt_legacy_paths() is True
    assert (home / ".mirayou" / "app-notes.json").is_file() and (home / ".mirayou" / "catalog").is_dir()
    assert not old.exists(), "a half-moved data folder is two sources of truth"
    assert (home / ".config" / "mirayou" / "config.toml").read_text().startswith("provider")
    assert legacy.adopt_legacy_paths() is False, "nothing to do twice"


def test_a_new_folder_older_data_never_gets_overwritten(home):
    (home / ".freefall").mkdir()
    (home / ".freefall" / "app-notes.json").write_text("old")
    (home / ".mirayou").mkdir()
    (home / ".mirayou" / "app-notes.json").write_text("new")
    assert legacy.adopt_legacy_paths() is False
    assert (home / ".mirayou" / "app-notes.json").read_text() == "new"
    assert (home / ".freefall" / "app-notes.json").exists(), "the user decides what to delete"


def test_an_old_config_file_is_read_and_the_new_one_wins(home, monkeypatch):
    (home / ".config" / "freefall").mkdir(parents=True)
    (home / ".config" / "freefall" / "config.toml").write_text('provider = "kourier:glm"\n')
    monkeypatch.setattr(
        "mirayou.config.CONFIG_PATHS",
        [home / ".config" / "freefall" / "config.toml", home / ".config" / "mirayou" / "config.toml"],
    )
    assert load_config().provider == "kourier:glm"
    (home / ".config" / "mirayou").mkdir()
    (home / ".config" / "mirayou" / "config.toml").write_text('provider = "bharatcode:glm-5.3-flash"\n')
    assert load_config().provider == "bharatcode:glm-5.3-flash"


def test_the_shipped_list_reads_both_config_folders_and_both_local_files():
    user_dirs = [p.parts[-3:-1] for p in CONFIG_PATHS if p.name == "config.toml"]
    assert (".config", legacy.LEGACY_NAME) in user_dirs, "an old ~/.config/freefall is still read"
    assert (".config", legacy.NEW_NAME) in user_dirs
    assert CONFIG_PATHS[-2:] == [LEGACY_CWD_CONFIG, CWD_CONFIG]
    assert CWD_CONFIG == Path("mirayou.toml"), "the working-directory file follows the program's name"


def test_the_names_are_assembled_from_the_prefix_not_glued_to_it(home, monkeypatch):
    """Every field and every vendor builds its variable name from `MIRAYOU_`, so an
    extra underscore asks for `MIRAYOU__MAX_TURNS` — a variable nobody can set, and
    the override stops with no error anywhere. `pointer` cannot catch this because
    it comes from the `MIRAYOU_ENVS` table, which spells the whole name out."""
    monkeypatch.setenv("FREEFALL_MAX_TURNS", "7")
    assert load_config().max_turns == 7
    monkeypatch.setenv("MIRAYOU_MAX_TURNS", "9")
    assert load_config().max_turns == 9
    monkeypatch.setenv("FREEFALL_KOURIER_BASE_URL", "https://mirror.invalid/v1")
    assert load_config().base_url_unchecked("kourier") == "https://mirror.invalid/v1"
    monkeypatch.setenv("MIRAYOU_KOURIER_BASE_URL", "https://new.invalid/v1")
    assert load_config().base_url_unchecked("kourier") == "https://new.invalid/v1"


def test_a_config_field_overrides_by_either_name(home, monkeypatch):
    monkeypatch.setenv("FREEFALL_POINTER", "dexter")
    assert load_config().pointer == "dexter"
    monkeypatch.setenv("MIRAYOU_POINTER", "none")
    assert load_config().pointer == "none", "the new name is the one that wins"
    assert all(n.startswith("MIRAYOU_") for n in MIRAYOU_ENVS), "the table lists current names only"


def test_no_source_file_reads_the_old_prefix_directly():
    """`legacy` is the only place allowed to know the old spelling. A direct read
    elsewhere means one half of the code stopped answering old machines."""
    root = Path(__file__).resolve().parents[1] / "src" / "mirayou"
    offenders = []
    for path in sorted(root.rglob("*.py")):
        if path.name == "legacy.py":
            continue
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            names_the_old_prefix = re.search(r"""["']FREEFALL_[A-Z]""", line) or re.search(
                r"""environ(?:\.get)?\(\s*f?["']FREEFALL""", line
            )
            if names_the_old_prefix:
                offenders.append(f"{path.relative_to(root)}:{lineno}")
    assert offenders == [], f"read these through legacy.env_value/env_raw instead: {offenders}"


def test_the_mac_app_folder_comes_with_its_speech_models(home, monkeypatch):
    """`models_root()` reads the new folder only, so the rename has to carry the
    weights over — re-downloading 150 MB is what a user calls breakage."""
    monkeypatch.setattr(legacy.sys, "platform", "darwin")
    old = home / "Library/Application Support" / "Freefall"
    (old / "models").mkdir(parents=True)
    (old / "models" / "ggml-base.bin").write_bytes(b"weights")
    assert legacy.adopt_legacy_paths() is True
    assert (home / "Library/Application Support/MiraYou/models/ggml-base.bin").read_bytes() == b"weights"
    assert not old.exists()


def test_a_machine_without_that_folder_keeps_what_it_has(home, monkeypatch):
    monkeypatch.setattr(legacy.sys, "platform", "linux")
    old = home / "Library/Application Support" / "Freefall"
    old.mkdir(parents=True)
    assert legacy.adopt_legacy_paths() is False
    assert old.is_dir(), "no app support folder outside macOS to move"
