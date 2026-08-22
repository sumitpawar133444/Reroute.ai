"""Normalize location names used in the seeded beachhead corridor."""

from __future__ import annotations

ALIASES = {
    "sin": "singapore",
    "dxb": "dubai",
    "rtm": "rotterdam",
    "sha": "shanghai",
    "pvg": "shanghai",
    "jhb": "johor",
    "auh": "abu dhabi",
    "bom": "mumbai",
    "cmb": "colombo",
    "fra": "frankfurt",
    "cgn": "frankfurt",
    "ctu": "mumbai",
    "chi": "colombo",
    "la": "mumbai",
    "lax": "mumbai",
    "singapore": "singapore",
    "dubai": "dubai",
    "rotterdam": "rotterdam",
    "shanghai": "shanghai",
    "mumbai": "mumbai",
    "colombo": "colombo",
    "frankfurt": "frankfurt",
    "johor": "johor",
    "abu dhabi": "abu dhabi",
}

MAJOR_HUBS = {
    "singapore",
    "shanghai",
    "mumbai",
    "dubai",
    "colombo",
    "rotterdam",
    "frankfurt",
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
    "mumbai": "APAC",
    "colombo": "APAC",
    "johor": "APAC",
    "rotterdam": "EU",
    "frankfurt": "EU",
    "dubai": "MEA",
    "abu dhabi": "MEA",
}


def city_region(location: str | None) -> str:
    return CITY_REGION.get(normalize_location(location), "APAC")
