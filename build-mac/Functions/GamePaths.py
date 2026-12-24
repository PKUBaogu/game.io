"""Portable desktop data, or a per-user working copy for a read-only macOS application."""
from pathlib import Path
import os
import shutil
import sys
import tempfile


FROZEN = getattr(sys, "frozen", False)
MAC_APP = FROZEN and sys.platform == "darwin"
EXE_DIR = Path(sys.executable).resolve().parent
if MAC_APP:
    ROOT = Path.home() / "Library/Application Support/BigHeadV7.2"
else:
    ROOT = EXE_DIR if FROZEN else Path(__file__).resolve().parents[1]
RESOURCES = ROOT / "Resources"
PORTABLE = MAC_APP or (RESOURCES / "Settings").is_dir() or (RESOURCES / "Saves").is_dir()
SETTINGS = RESOURCES / "Settings" if PORTABLE else ROOT
SAVES = RESOURCES / "Saves" if PORTABLE else ROOT
REPLAYS = (RESOURCES if PORTABLE else ROOT) / "Replays"


def _bundled():
    # PyInstaller .app, then a directly launched onedir / onefile binary.
    for location in (EXE_DIR.parent / "Resources", Path(getattr(sys, "_MEIPASS", EXE_DIR)), EXE_DIR):
        resources = location / "Resources"
        if (resources / "Character/Characterlist.txt").is_file():
            return resources
    raise FileNotFoundError("BigHeadV7.2.app/Contents/Resources/Resources")


def _install(source, destination):
    """Only publish complete files. Simultaneous launches cannot replace user edits."""
    if destination.exists():
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, pending = tempfile.mkstemp(dir=destination.parent)
    try:
        with os.fdopen(fd, "wb") as temp, source.open("rb") as stream:
            shutil.copyfileobj(stream, temp)
        try:
            # Windows rename is already exclusive. On POSIX use link to avoid replacement.
            if os.name == "nt":
                os.rename(pending, destination)
            else:
                os.link(pending, destination)
        except FileExistsError:
            pass
    finally:
        Path(pending).unlink(missing_ok=True)


def _seed(source, output):
    output.mkdir(parents=True, exist_ok=True)
    for name in ("Settings", "Saves", "Replays"):
        (output / name).mkdir(exist_ok=True)
    # Settings, tournament history, replays, and any recycled items belong to the user.
    prior_custom = {part for part in ("Character", "Shirt") if (output / part / "Custom").exists()}
    for item in source.rglob("*"):
        relative = item.relative_to(source)
        if relative.parts[0] in {"Settings", "Saves", "Replays"} or "Deleted" in relative.parts:
            continue
        if relative.parts[0] in prior_custom and "Custom" in relative.parts:
            continue
        if item.is_file() and item.name not in {".DS_Store", "Thumbs.db"}:
            _install(item, output / relative)


def prepare():
    if MAC_APP:
        _seed(_bundled(), RESOURCES)
    if not RESOURCES.is_dir():
        raise FileNotFoundError(RESOURCES)
    os.chdir(ROOT)

