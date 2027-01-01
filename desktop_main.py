"""Windows entry point for Darsy-Print.

This file is intentionally separate from main.py so the Android entry point
and Android-specific build remain untouched.
"""
import os
from pathlib import Path

import flet as ft
import main as darsy_app
from database import DatabaseManager


def windows_database_manager():
    """Keep Windows user data in LocalAppData, not beside the executable."""
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    data_dir = base / "DarsyPrint"
    data_dir.mkdir(parents=True, exist_ok=True)
    return DatabaseManager(str(data_dir / "scanner.db"))


# main.main() resolves this module-level class when it creates its database.
darsy_app.DatabaseManager = type(
    "WindowsDatabaseManager",
    (DatabaseManager,),
    {"__init__": lambda self: DatabaseManager.__init__(
        self,
        str(
            Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
            / "DarsyPrint"
            / "scanner.db"
        )
    )},
)


def main(page: ft.Page):
    page.title = "Darsy-Print | نسخة الكمبيوتر"
    page.window.width = 1280
    page.window.height = 850
    page.window.min_width = 980
    page.window.min_height = 680
    darsy_app.main(page)


if __name__ == "__main__":
    ft.run(main)
