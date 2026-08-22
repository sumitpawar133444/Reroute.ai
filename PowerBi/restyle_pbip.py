"""Restyle Helios Brands Control Tower PBIP visuals for a dark enterprise theme."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "Helios_Brands_Control_Tower" / "Helios_Brands_Control_Tower.Report"

CANVAS = "#0C1116"
PANEL = "#141C24"
PANEL_DEEP = "#10171E"
LINE = "#273542"
TEXT = "#E8EEF3"
MUTED = "#8D9BAB"
TITLE = "#C9D4CE"
ACCENT = "#3F8F86"
GOLD = "#C9A15B"

LIGHT_CHROME = {
    key.upper(): value
    for key, value in {
        "#EBEBEB": LINE,
        "#D0D0D0": LINE,
        "#C8C6C4": LINE,
        "#F3F2F1": PANEL,
        "#F5F5F5": PANEL,
        "#252423": TEXT,
        "#242424": TEXT,
        "#605E5C": MUTED,
        "#616161": MUTED,
        "#118DFF": ACCENT,
        "#12239E": ACCENT,
    }.items()
}

SEMANTIC_KEEP = {
    "#C45C65",
    "#D08946",
    "#C9A15B",
    "#4EA37A",
    "#3F8F86",
    "#8D9BAB",
    "#D64554",
    "#141C24",
    "#0C1116",
    "#273542",
    "#E8EEF3",
    "#C9D4CE",
}


def literal(value: str) -> dict:
    return {"expr": {"Literal": {"Value": value}}}


def solid(color: str) -> dict:
    return {"solid": {"color": {"expr": {"Literal": {"Value": f"'{color}'"}}}}}


def first_props(objects: dict, key: str) -> dict:
    blocks = objects.setdefault(key, [{}])
    if not blocks:
        blocks.append({})
        objects[key] = blocks
    blocks[0].setdefault("properties", {})
    return blocks[0]["properties"]


def replace_theme_background(node):
    if isinstance(node, dict):
        if "ThemeDataColor" in node:
            return {"Literal": {"Value": f"'{PANEL}'"}}
        return {key: replace_theme_background(value) for key, value in node.items()}
    if isinstance(node, list):
        return [replace_theme_background(item) for item in node]
    return node


def remap_light_literals(node, *, in_text_style: bool = False, in_fill: bool = False, in_shadow: bool = False):
    if isinstance(node, dict):
        if "textStyle" in node:
            updated = {key: remap_light_literals(value, in_text_style=key == "textStyle") for key, value in node.items()}
            return updated
        next_fill = in_fill or "fillColor" in node
        next_shadow = in_shadow or "dropShadow" in node or ("color" in node and "shadowBlur" in node)
        return {
            key: remap_light_literals(
                value,
                in_text_style=in_text_style,
                in_fill=next_fill or key in {"fillColor", "fill"},
                in_shadow=next_shadow or key == "dropShadow",
            )
            for key, value in node.items()
        }
    if isinstance(node, list):
        return [
            remap_light_literals(item, in_text_style=in_text_style, in_fill=in_fill, in_shadow=in_shadow)
            for item in node
        ]
    if not isinstance(node, str):
        return node

    raw = node.strip("'")
    upper = raw.upper()
    if in_shadow and upper == "#000000":
        return node
    if upper in {c.upper() for c in SEMANTIC_KEEP}:
        return node
    mapped = LIGHT_CHROME.get(upper)
    if mapped:
        return f"'{mapped}'" if node.startswith("'") else mapped
    if upper == "#FFFFFF":
        target = PANEL if in_fill else TEXT
        return f"'{target}'" if node.startswith("'") else target
    if upper == "#000000" and in_text_style:
        return TEXT
    return node


def restyle_container(visual: dict, visual_type: str) -> None:
    containers = visual.setdefault("visualContainerObjects", {})
    is_textbox = visual_type == "textbox"
    is_slicer = visual_type == "slicer"
    is_shape = visual_type == "shape"
    is_button = visual_type == "actionButton"

    title = first_props(containers, "title")
    if title.get("show", {}).get("expr", {}).get("Literal", {}).get("Value") != "false":
        title["fontColor"] = solid(TITLE)
        title["fontSize"] = literal("11D")
        title["fontFamily"] = literal("'Segoe UI Semibold'")

    if "subTitle" in containers:
        subtitle = first_props(containers, "subTitle")
        subtitle["fontColor"] = solid(MUTED)
        if is_slicer:
            subtitle["show"] = literal("false")

    bg_color = ACCENT if is_shape else (CANVAS if is_textbox else PANEL)
    bg_transparency = "100L" if is_textbox else "0L"
    if is_textbox:
        paragraphs = ((visual.get("objects") or {}).get("general") or [{}])[0].get("properties", {}).get("paragraphs") or []
        joined = " ".join(
            run.get("value") or ""
            for para in paragraphs
            for run in para.get("textRuns") or []
        )
        if "DEMO ENVIRONMENT" in joined:
            bg_color = PANEL
            bg_transparency = "0L"
    first_props(containers, "background").update(
        {
            "show": literal("true"),
            "color": solid(bg_color),
            "transparency": literal(bg_transparency),
        }
    )

    border_show = "false" if is_textbox or is_shape or is_button else "true"
    border_color = GOLD if False else LINE
    paragraphs = ((visual.get("objects") or {}).get("general") or [{}])[0].get("properties", {}).get("paragraphs") or []
    joined = " ".join(
        run.get("value") or ""
        for para in paragraphs
        for run in para.get("textRuns") or []
    )
    if is_textbox and "DEMO ENVIRONMENT" in joined:
        border_show = "true"
        border_color = GOLD
    first_props(containers, "border").update(
        {
            "show": literal(border_show),
            "color": solid(border_color),
            "radius": literal("8L"),
            "width": literal("1L"),
        }
    )

    shadow = first_props(containers, "dropShadow")
    shadow["show"] = literal("false")

    if is_slicer and "spacing" in containers:
        spacing = first_props(containers, "spacing")
        spacing["verticalSpacing"] = literal("2D")
        spacing["spaceBelowSubTitle"] = literal("4D")
        spacing["spaceAbovePlotArea"] = literal("4D")
        spacing["spaceAboveDivider"] = literal("4D")
        spacing["spaceAboveSubtitle"] = literal("2D")

    padding = first_props(containers, "padding")
    pad = "8L" if visual_type in {"cardVisual", "tableEx", "pivotTable", "map"} else "6L"
    if is_slicer:
        pad = "4L"
    if is_textbox or is_shape:
        pad = "2L"
    for side in ("top", "bottom", "left", "right"):
        padding[side] = literal(pad)


def restyle_textbox(visual: dict) -> None:
    general = (visual.get("objects") or {}).get("general") or []
    for item in general:
        for para in item.get("properties", {}).get("paragraphs") or []:
            for run in para.get("textRuns") or []:
                style = run.setdefault("textStyle", {})
                text = run.get("value") or ""
                size = str(style.get("fontSize") or "")
                if "DEMO ENVIRONMENT" in text:
                    style["color"] = GOLD
                    style["fontSize"] = "9pt"
                    style["fontWeight"] = "bold"
                    style["fontFamily"] = "Segoe UI Semibold"
                elif size in {"15.2pt"} or (style.get("fontWeight") == "bold" and "pt" in size and float(size.replace("pt", "") or 0) >= 11):
                    style["color"] = TEXT
                    style["fontSize"] = "18pt"
                    style["fontFamily"] = "Segoe UI Semibold"
                elif size in {"11pt"}:
                    style["color"] = TEXT
                    style["fontSize"] = "18pt"
                    style["fontFamily"] = "Segoe UI Semibold"
                else:
                    style["color"] = MUTED
                    style["fontSize"] = "10pt"
                    style["fontFamily"] = "Segoe UI"


def restyle_card(visual: dict) -> None:
    objects = visual.setdefault("objects", {})
    for block in objects.get("value") or []:
        props = block.setdefault("properties", {})
        color = (
            ((props.get("fontColor") or {}).get("solid") or {}).get("color") or {}
        ).get("expr", {}).get("Literal", {}).get("Value", "")
        raw = str(color).strip("'").upper()
        if raw in {"#252423", "#242424", "#000000", "#FFFFFF", ""}:
            props["fontColor"] = solid(TEXT)
        current = (((props.get("fontSize") or {}).get("expr") or {}).get("Literal") or {}).get("Value", "16D")
        try:
            numeric = float(str(current).rstrip("D"))
        except ValueError:
            numeric = 16
        if numeric < 16:
            props["fontSize"] = literal("18D")
        elif numeric < 20:
            props["fontSize"] = literal("20D")
        props["fontFamily"] = literal("'Segoe UI Semibold'")
    for block in objects.get("label") or []:
        props = block.setdefault("properties", {})
        props["fontColor"] = solid(MUTED)
        props["fontSize"] = literal("9D")


def restyle_slicer(visual: dict) -> None:
    objects = visual.setdefault("objects", {})
    items = first_props(objects, "items")
    items["fontColor"] = solid(TEXT)
    items["background"] = solid(PANEL_DEEP)
    items["textSize"] = literal("9D")
    header = first_props(objects, "header")
    if "show" not in header:
        header["show"] = literal("false")
    header["fontColor"] = solid(MUTED)
    header["background"] = solid(PANEL)


def restyle_table(visual: dict) -> None:
    objects = visual.setdefault("objects", {})
    headers = first_props(objects, "columnHeaders")
    headers["fontColor"] = solid(MUTED)
    headers["backColor"] = solid(PANEL_DEEP)
    headers["fontSize"] = literal("9D")
    headers["bold"] = literal("true")

    values_blocks = objects.setdefault("values", [{}])
    if not values_blocks:
        values_blocks.append({})
        objects["values"] = values_blocks
    default_values = values_blocks[0].setdefault("properties", {})
    if "fontColor" not in default_values:
        default_values["fontColor"] = solid(TEXT)
    default_values["backColor"] = solid(PANEL)
    default_values["fontSize"] = literal("9D")

    grid = first_props(objects, "grid")
    grid["gridHorizontal"] = literal("true")
    grid["gridHorizontalColor"] = solid(LINE)
    grid["outlineColor"] = solid(LINE)
    if "rowPadding" not in grid:
        grid["rowPadding"] = literal("4L")


def restyle_pivot(visual: dict) -> None:
    objects = visual.setdefault("objects", {})
    for key, color, back in (
        ("rowHeaders", TEXT, PANEL),
        ("columnHeaders", MUTED, PANEL_DEEP),
        ("values", TEXT, PANEL),
    ):
        props = first_props(objects, key)
        props["fontColor"] = solid(color)
        props["backColor"] = solid(back)
        props["fontSize"] = literal("9D")


def restyle_chart(visual: dict) -> None:
    objects = visual.setdefault("objects", {})
    visual_type = visual.get("visualType")
    if visual_type != "donutChart" and visual_type != "map":
        category = first_props(objects, "categoryAxis")
        category["labelColor"] = solid(MUTED)
        value_axis = first_props(objects, "valueAxis")
        value_axis["labelColor"] = solid(MUTED)
        value_axis["gridlineColor"] = solid(LINE)
    if "labels" in objects or visual_type in {"clusteredBarChart", "barChart", "donutChart"}:
        labels = first_props(objects, "labels")
        labels["color"] = solid(TEXT)
        size = (((labels.get("fontSize") or {}).get("expr") or {}).get("Literal") or {}).get("Value")
        if size in {"7.0D", "7D"}:
            labels["fontSize"] = literal("9D")
    if "legend" in objects:
        legend = first_props(objects, "legend")
        legend["labelColor"] = solid(TITLE)
    if "dataPoint" in objects:
        for block in objects["dataPoint"]:
            props = block.setdefault("properties", {})
            default = ((props.get("defaultColor") or {}).get("solid") or {}).get("color") or {}
            value = (default.get("expr") or {}).get("Literal", {}).get("Value", "")
            if str(value).strip("'").upper() in {"#118DFF", "#3F8F86"}:
                props["defaultColor"] = solid(ACCENT)


def restyle_button(visual: dict) -> None:
    objects = visual.setdefault("objects", {})
    text = first_props(objects, "text")
    text["fontColor"] = solid(TEXT)
    text["fontSize"] = literal("10D")
    fill = first_props(objects, "fill")
    fill["show"] = literal("true")
    fill["fillColor"] = solid("#1A2430")
    outline = first_props(objects, "outline")
    outline["show"] = literal("true")
    outline["weight"] = literal("1L")
    outline["color"] = solid(LINE)


def restyle_visual(data: dict) -> dict:
    data = replace_theme_background(data)
    data = remap_light_literals(data)
    visual = data.get("visual") or {}
    visual_type = visual.get("visualType")
    restyle_container(visual, visual_type)
    if visual_type == "textbox":
        restyle_textbox(visual)
    elif visual_type == "cardVisual":
        restyle_card(visual)
    elif visual_type == "slicer":
        restyle_slicer(visual)
    elif visual_type == "tableEx":
        restyle_table(visual)
    elif visual_type == "pivotTable":
        restyle_pivot(visual)
    elif visual_type in {
        "clusteredBarChart",
        "clusteredColumnChart",
        "barChart",
        "donutChart",
        "lineClusteredColumnComboChart",
        "map",
    }:
        restyle_chart(visual)
    elif visual_type == "actionButton":
        restyle_button(visual)
    data["visual"] = visual
    return data


def register_theme() -> None:
    report_path = ROOT / "definition" / "report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["themeCollection"]["customTheme"] = {
        "name": "ReRouteControlTowerDark-8f3c1e2a9b4d47c6.json",
        "reportVersionAtImport": {
            "visual": "2.12.0",
            "report": "3.4.0",
            "page": "2.3.1",
        },
        "type": "RegisteredResources",
    }
    packages = report.setdefault("resourcePackages", [])
    registered = next((pkg for pkg in packages if pkg.get("name") == "RegisteredResources"), None)
    item = {
        "name": "ReRouteControlTowerDark-8f3c1e2a9b4d47c6.json",
        "path": "ReRouteControlTowerDark-8f3c1e2a9b4d47c6.json",
        "type": "CustomTheme",
    }
    if registered is None:
        packages.append({"name": "RegisteredResources", "type": "RegisteredResources", "items": [item]})
    else:
        items = registered.setdefault("items", [])
        if not any(existing.get("name") == item["name"] for existing in items):
            items.append(item)

    report["objects"]["outspacePane"] = [
        {
            "properties": {
                "expanded": literal("false"),
            }
        }
    ]
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    pages_path = ROOT / "definition" / "pages" / "pages.json"
    pages = json.loads(pages_path.read_text(encoding="utf-8"))
    pages["activePageName"] = "6f6ff796947a4e22833b"
    pages_path.write_text(json.dumps(pages, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    visuals = list(ROOT.glob("definition/pages/*/visuals/*/visual.json"))
    for path in visuals:
        original = json.loads(path.read_text(encoding="utf-8"))
        restyled = restyle_visual(original)
        path.write_text(json.dumps(restyled, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    register_theme()
    leftover = ROOT / "StaticResources" / "SharedResources" / "BuiltInThemes" / "ReRouteControlTowerDark.json"
    if leftover.exists():
        leftover.unlink()
    print(f"Updated {len(visuals)} visuals and registered dark theme")


if __name__ == "__main__":
    main()
