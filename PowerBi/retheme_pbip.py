"""Switch the Helios Brands Control Tower PBIP report between the dark and light palettes.

The published report bakes colours into three places, and all three have to move
together or the report ends up half-dark:

1. `definition/pages/*/visuals/*/visual.json` — per-visual overrides
2. `definition/pages/*/page.json`             — page canvas background
3. the registered custom theme + `definition/report.json` annotations

The light palette mirrors the control tower's own light tokens in
`frontend/src/styles.css`, so the embedded report matches the surrounding UI.

Usage (from the PowerBi folder):

    python retheme_pbip.py --to light
    python retheme_pbip.py --to dark

Then reopen the .pbip in Power BI Desktop and republish.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "Helios_Brands_Control_Tower" / "Helios_Brands_Control_Tower.Report"
DEFINITION = ROOT / "definition"
RESOURCES = ROOT / "StaticResources" / "RegisteredResources"

# role -> (dark, light). Light values come from :root[data-theme="light"] in styles.css.
PALETTE: dict[str, tuple[str, str]] = {
    "canvas": ("#0C1116", "#F3F7F5"),
    "panel": ("#141C24", "#FFFFFF"),
    "panel_elevated": ("#10171E", "#EDF3F1"),
    "panel_alt": ("#1A2430", "#E3ECE8"),
    "panel_sunken": ("#0D151C", "#F7FAF9"),
    "line": ("#273542", "#CBD9D5"),
    "text": ("#E8EEF3", "#193236"),
    "muted": ("#8D9BAB", "#607579"),
    "title": ("#C9D4CE", "#286056"),
    "disabled": ("#5C6B78", "#8A9A9E"),
    "accent": ("#3F8F86", "#267E74"),
    "critical": ("#C45C65", "#B83F50"),
    "high": ("#D08946", "#A55F24"),
    "medium": ("#C9A15B", "#94651D"),
    "low": ("#4EA37A", "#2E805D"),
    "critical_strong": ("#D64554", "#A8313F"),
    "categorical_blue": ("#5B8DEF", "#3E6CB5"),
    "grey": ("#999999", "#7C8B8F"),
}

THEME_FILES = {
    "dark": "ReRouteControlTowerDark-8f3c1e2a9b4d47c6.json",
    "light": "ReRouteControlTowerLight-5c2a9f7e1d3b46a8.json",
}

THEME_NAMES = {"dark": "ReRoute Control Tower Dark", "light": "ReRoute Control Tower Light"}

# Report header annotations store rgb() strings rather than hex.
HEADER_ANNOTATIONS = {
    "dark": {
        "pbipInMins.headerBackground": "rgb(20, 28, 36)",
        "pbipInMins.headerTextColor": "rgb(232, 238, 243)",
        "pbipInMins.canvasBackgroundColor": "#141C24",
    },
    "light": {
        "pbipInMins.headerBackground": "rgb(255, 255, 255)",
        "pbipInMins.headerTextColor": "rgb(25, 50, 54)",
        "pbipInMins.canvasBackgroundColor": "#FFFFFF",
    },
}

HEX = re.compile(r"#[0-9A-Fa-f]{6}")


def colour_map(target: str) -> dict[str, str]:
    """Map every source colour to its counterpart in the target palette."""
    source = "dark" if target == "light" else "light"
    index = {"dark": 0, "light": 1}
    return {
        pair[index[source]].upper(): pair[index[target]]
        for pair in PALETTE.values()
    }


def remap(text: str, mapping: dict[str, str]) -> tuple[str, int]:
    """Replace known colours. Unknown ones (drop-shadow #000000) are left alone."""
    changes = 0

    def swap(match: re.Match[str]) -> str:
        nonlocal changes
        replacement = mapping.get(match.group(0).upper())
        if replacement is None:
            return match.group(0)
        changes += 1
        return replacement

    return HEX.sub(swap, text), changes


def retheme_definition(mapping: dict[str, str]) -> tuple[int, int]:
    """Rewrite visuals and page canvases in place."""
    targets = sorted(DEFINITION.glob("pages/*/visuals/*/visual.json")) + sorted(
        DEFINITION.glob("pages/*/page.json")
    )
    touched = 0
    total = 0
    for path in targets:
        original = path.read_text(encoding="utf-8")
        updated, changes = remap(original, mapping)
        if changes:
            path.write_text(updated, encoding="utf-8")
            touched += 1
            total += changes
    return touched, total


def write_theme_resource(target: str, mapping: dict[str, str]) -> Path:
    """Derive the target theme JSON from the existing one so the two stay in sync."""
    source_path = RESOURCES / THEME_FILES["dark" if target == "light" else "light"]
    target_path = RESOURCES / THEME_FILES[target]
    if not source_path.exists():
        raise FileNotFoundError(f"Cannot find source theme {source_path}")

    remapped, _ = remap(source_path.read_text(encoding="utf-8"), mapping)
    theme = json.loads(remapped)
    theme["name"] = THEME_NAMES[target]
    target_path.write_text(json.dumps(theme, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target_path


def update_report(target: str) -> None:
    """Point the report at the target theme and fix the header annotations."""
    path = DEFINITION / "report.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    filename = THEME_FILES[target]

    report["themeCollection"]["customTheme"]["name"] = filename

    for package in report.get("resourcePackages", []):
        if package.get("name") != "RegisteredResources":
            continue
        items = package.setdefault("items", [])
        theme_items = [item for item in items if item.get("type") != "CustomTheme"]
        theme_items.append({"name": filename, "path": filename, "type": "CustomTheme"})
        package["items"] = theme_items

    wanted = HEADER_ANNOTATIONS[target]
    for annotation in report.get("annotations", []):
        if annotation.get("name") in wanted:
            annotation["value"] = wanted[annotation["name"]]

    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--to", choices=["light", "dark"], default="light")
    args = parser.parse_args()

    mapping = colour_map(args.to)
    files, swaps = retheme_definition(mapping)
    theme_path = write_theme_resource(args.to, mapping)
    update_report(args.to)

    print(f"Retheme -> {args.to}")
    print(f"  visuals/pages updated : {files} files, {swaps} colour swaps")
    print(f"  theme resource        : {theme_path.name}")
    print("  report.json           : custom theme + header annotations updated")
    print("\nReopen the .pbip in Power BI Desktop and republish to update the embed.")


if __name__ == "__main__":
    main()
