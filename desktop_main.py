"""Windows entry point for Darsy-Print.

This file is intentionally separate from main.py so the Android entry point
and Android-specific build remain untouched.
"""
import os
from pathlib import Path

import flet as ft
import main as darsy_app
from database import DatabaseManager


class WindowsDatabaseManager(DatabaseManager):
    """Store Windows user data safely in the user's LocalAppData folder."""

    def __init__(self):
        base = Path(
            os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")
        )
        data_dir = base / "DarsyPrint"
        data_dir.mkdir(parents=True, exist_ok=True)
        super().__init__(str(data_dir / "scanner.db"))


# Keep the Android database behavior unchanged; replace it only in this process.
darsy_app.DatabaseManager = WindowsDatabaseManager


def main(page: ft.Page):
    page.title = "Darsy-Print | نسخة الكمبيوتر"
    page.window.width = 1280
    page.window.height = 850
    page.window.min_width = 980
    page.window.min_height = 680
    darsy_app.main(page)


if __name__ == "__main__":
    ft.run(main)
