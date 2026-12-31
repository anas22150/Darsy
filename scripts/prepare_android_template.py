#!/usr/bin/env python3
"""Inject the original Android Print activity into the Flet Android template."""
from __future__ import annotations

import sys
from pathlib import Path


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: prepare_android_template.py <unzipped-template-root>")

    root = Path(sys.argv[1]).resolve()
    manifests = list(root.rglob("cookiecutter.json"))
    if not manifests:
        raise SystemExit(f"Flet template cookiecutter.json not found under {root}")
    template_dir = manifests[0].parent

    main_activities = [
        p for p in template_dir.rglob("MainActivity.kt")
        if "android" in p.parts and "kotlin" in p.parts
    ]
    if len(main_activities) != 1:
        raise SystemExit(
            "Expected exactly one Android MainActivity.kt in template; "
            f"found {len(main_activities)}"
        )

    main_activity = main_activities[0]
    package_line = next(
        (line for line in main_activity.read_text(encoding="utf-8").splitlines()
         if line.strip().startswith("package ")),
        None,
    )
    if not package_line:
        raise SystemExit("Could not read Kotlin package declaration from MainActivity.kt")

    project_root = Path(__file__).resolve().parents[1]
    native_source = project_root / "native" / "PrinterActivity.kt"
    theme_source = project_root / "native" / "darsy_print_styles.xml"
    if not native_source.is_file() or not theme_source.is_file():
        raise SystemExit("Native PrinterActivity or theme resource is missing")

    kotlin = native_source.read_text(encoding="utf-8")
    lines = kotlin.splitlines()
    lines[0] = package_line
    kotlin = "\n".join(lines) + "\n"
    printer_activity = main_activity.with_name("PrinterActivity.kt")
    printer_activity.write_text(kotlin, encoding="utf-8")

    android_main = next(
        (parent for parent in main_activity.parents if (parent / "AndroidManifest.xml").is_file()),
        None,
    )
    if android_main is None:
        raise SystemExit("Could not locate Android app src/main directory from MainActivity.kt")
    manifest_path = android_main / "AndroidManifest.xml"
    if not manifest_path.is_file():
        raise SystemExit(f"Android manifest not found: {manifest_path}")
    manifest = manifest_path.read_text(encoding="utf-8")
    if ".PrinterActivity" in manifest:
        raise SystemExit("PrinterActivity is already registered in the template")

    permissions = [
        '    <uses-permission android:name="android.permission.INTERNET" />',
        '    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />',
        '    <uses-permission android:name="android.permission.ACCESS_WIFI_STATE" />',
    ]
    for permission in permissions:
        marker = permission.split('"')[1]
        if marker not in manifest:
            manifest = manifest.replace("<application", permission + "\n    <application", 1)

    activity = """
        <activity
            android:name=".PrinterActivity"
            android:exported="true"
            android:launchMode="singleTop"
            android:theme="@style/DarsyPrinterTheme">
            <intent-filter>
                <action android:name="android.intent.action.VIEW" />
                <category android:name="android.intent.category.DEFAULT" />
                <category android:name="android.intent.category.BROWSABLE" />
                <data android:scheme="darsyprint" android:host="print" />
            </intent-filter>
        </activity>
"""
    if "</application>" not in manifest:
        raise SystemExit("Could not find </application> in Android manifest")
    manifest = manifest.replace("</application>", activity + "    </application>", 1)
    manifest_path.write_text(manifest, encoding="utf-8")

    values_dir = android_main / "res" / "values"
    values_dir.mkdir(parents=True, exist_ok=True)
    (values_dir / "darsy_print_styles.xml").write_text(
        theme_source.read_text(encoding="utf-8"), encoding="utf-8"
    )

    print(f"Prepared Darsy-Print Android template: {template_dir}")
    print(f"Added: {printer_activity}")
    print(f"Updated: {manifest_path}")


if __name__ == "__main__":
    main()
