"""Compatibility with the names this product used as Freefall.

MiraYou reads the new environment prefix first and the old one second, and moves
the old data folder into place once. Nothing here writes a key value anywhere:
`adopt_legacy_env` copies names between the environment of this process only, and
`migrate_dir` renames a folder rather than reading what is inside it.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

LEGACY_PREFIX = "FREEFALL_"
NEW_PREFIX = "MIRAYOU_"
LEGACY_NAME = "freefall"
NEW_NAME = "mirayou"
DISPLAY_NAME = "MiraYou"
# The macOS app folder was named for display, not for the import: ~/Library/Application
# Support/Freefall holds the speech models a user paid bandwidth for.
LEGACY_DISPLAY_NAME = "Freefall"


def legacy_env(new_name: str) -> str:
    """The pre-rename variable for a MIRAYOU_-prefixed one."""
    return LEGACY_PREFIX + new_name[len(NEW_PREFIX) :] if new_name.startswith(NEW_PREFIX) else new_name


def env_value(name: str, environ: "os._Environ[str] | None" = None) -> str:
    """A variable by its new name, falling back to the name Freefall used."""
    env = os.environ if environ is None else environ
    return env.get(name) or env.get(legacy_env(name)) or ""


def env_raw(name: str, environ: "os._Environ[str] | None" = None) -> str | None:
    """Like `env_value`, but an empty value stays empty: setting a variable to ""
    means blank to this code, and `data_dir = ""` must still fail loudly."""
    env = os.environ if environ is None else environ
    if name in env:
        return env[name]
    legacy = legacy_env(name)
    return env[legacy] if legacy in env else None


def adopt_legacy_env(environ: "os._Environ[str] | None" = None) -> int:
    """Give every FREEFALL_X a MIRAYOU_X twin, unless the new name is already set.

    Called once at each entry point, so the rest of the code and every child
    process this one starts see a single spelling. Returns how many were copied.
    """
    env = os.environ if environ is None else environ
    adopted = 0
    for name in list(env):
        if not name.startswith(LEGACY_PREFIX):
            continue
        new = NEW_PREFIX + name[len(LEGACY_PREFIX) :]
        if new not in env and env[name]:
            env[new] = env[name]
            adopted += 1
    return adopted


def migrate_dir(legacy: Path, new: Path) -> bool:
    """Rename an old file or folder to the new one, only when nothing is there yet.

    An existing MiraYou path wins: a partial sync of the old location must never
    overwrite data the user already has under the new name.
    """
    try:
        if new.exists() or not legacy.exists():
            return False
        new.parent.mkdir(parents=True, exist_ok=True)
        legacy.rename(new)
        return True
    except OSError:
        return False


def legacy_data_dir() -> Path:
    return Path.home() / f".{LEGACY_NAME}"


def adopt_legacy_paths() -> bool:
    """Move ~/.freefall to ~/.mirayou and ~/.config/freefall to ~/.config/mirayou.

    The macOS app folder comes too: it holds the downloaded speech models, and a
    user who re-downloads 150 MB because of a rename will read that as breakage.
    """
    moved = migrate_dir(legacy_data_dir(), Path.home() / f".{NEW_NAME}")
    if sys.platform == "darwin":
        support = Path.home() / "Library/Application Support"
        moved = migrate_dir(support / LEGACY_DISPLAY_NAME, support / DISPLAY_NAME) or moved
    old_cfg = Path.home() / ".config" / LEGACY_NAME
    if old_cfg.is_dir():
        new_cfg = Path.home() / ".config" / NEW_NAME
        if not new_cfg.exists():
            # The user config is one file; move it but leave a folder that may hold
            # other tools' files behind.
            if (old_cfg / "config.toml").is_file() and not (new_cfg / "config.toml").exists():
                new_cfg.mkdir(parents=True, exist_ok=True)
                migrate_dir(old_cfg / "config.toml", new_cfg / "config.toml")
    return moved
