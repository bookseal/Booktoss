"""Filesystem locations for checked-in application data and browser assets."""
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
DATA_DIR = PACKAGE_DIR / "data"
UI_ASSETS_DIR = PACKAGE_DIR / "ui" / "assets"
