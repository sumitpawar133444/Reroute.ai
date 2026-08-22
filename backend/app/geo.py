"""Normalize location names used in the seeded network."""

from __future__ import annotations

ALIASES = {
    "la": "los angeles",
    "lax": "los angeles",
    "sin": "singapore",
    "dxb": "dubai",
    "rtm": "rotterdam",
    "sha": "shanghai",
    "pvg": "shanghai",
    "jhb": "johor",
    "cgn": "cologne",
    "ctu": "chengdu",
    "chi": "chicago",
    "auh": "abu dhabi",
    "los angeles": "los angeles",
    "singapore": "singapore",
    "dubai": "dubai",
    "rotterdam": "rotterdam",
    "shanghai": "shanghai",
}

MAJOR_HUBS = {
    "singapore",
    "rotterdam",
    "shanghai",
    "los angeles",
    "dubai",
}


def normalize_location(value: str | None) -> str:
    if not value:
        return ""
    cleaned = " ".join(value.strip().lower().split())
    return ALIASES.get(cleaned, cleaned)


def locations_match(left: str | None, right: str | None) -> bool:
    return bool(left) and bool(right) and normalize_location(left) == normalize_location(right)


def is_major_hub(location: str) -> bool:
    return normalize_location(location) in MAJOR_HUBS


CITY_REGION = {
    "singapore": "APAC",
    "shanghai": "APAC",
    "johor": "APAC",
    "chengdu": "APAC",
    "rotterdam": "EU",
    "cologne": "EU",
    "dubai": "MEA",
    "abu dhabi": "MEA",
    "los angeles": "NA",
    "chicago": "NA",
}


def city_region(location: str | None) -> str:
    return CITY_REGION.get(normalize_location(location), "APAC")
