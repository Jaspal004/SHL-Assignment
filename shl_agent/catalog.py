from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "shl_product_catalog.json"

KEY_TO_TYPE = {
    "Ability & Aptitude": "A",
    "Assessment Exercises": "E",
    "Biodata & Situational Judgment": "B",
    "Competencies": "C",
    "Development & 360": "D",
    "Knowledge & Skills": "K",
    "Personality & Behavior": "P",
    "Simulations": "S",
}


def clean_text(value: object) -> str:
    if value is None:
        return ""
    text = str(value)
    text = "".join(" " if ord(ch) < 32 else ch for ch in text)
    text = text.replace("\u2013", "-").replace("\u2014", "-")
    return re.sub(r"\s+", " ", text).strip()


@dataclass(frozen=True)
class CatalogItem:
    entity_id: str
    name: str
    url: str
    test_type: str
    keys: tuple[str, ...]
    duration: str
    languages: tuple[str, ...]
    job_levels: tuple[str, ...]
    description: str
    search_text: str

    def recommendation(self) -> dict[str, str]:
        return {
            "name": self.name,
            "url": self.url,
            "test_type": self.test_type,
        }


def _type_from_item(raw: dict) -> str:
    keys = [clean_text(key) for key in raw.get("keys", [])]
    types = [KEY_TO_TYPE[key] for key in keys if key in KEY_TO_TYPE]
    if "development report" in clean_text(raw.get("name")).lower():
        return "D"
    return ",".join(dict.fromkeys(types))


def _load_json(path: Path) -> list[dict]:
    # The supplied catalog has a few literal control characters inside strings.
    return json.JSONDecoder(strict=False).decode(path.read_text(encoding="utf-8"))


def load_catalog(path: Path = CATALOG_PATH) -> list[CatalogItem]:
    raw_items = _load_json(path)
    items: list[CatalogItem] = []
    for raw in raw_items:
        name = clean_text(raw.get("name"))
        url = clean_text(raw.get("link"))
        if url.endswith("/microsoft-excel-365-new/") and name == "Microsoft 365 (New)":
            name = "Microsoft Excel 365 (New)"
        if not name or not url or "shl.com/products/product-catalog/view/" not in url:
            continue
        keys = tuple(clean_text(key) for key in raw.get("keys", []) if clean_text(key))
        languages = tuple(clean_text(lang) for lang in raw.get("languages", []) if clean_text(lang))
        job_levels = tuple(clean_text(level) for level in raw.get("job_levels", []) if clean_text(level))
        duration = clean_text(raw.get("duration") or raw.get("duration_raw"))
        description = clean_text(raw.get("description"))
        search_text = " ".join(
            [
                name,
                description,
                " ".join(keys),
                " ".join(languages),
                " ".join(job_levels),
                duration,
            ]
        ).lower()
        items.append(
            CatalogItem(
                entity_id=clean_text(raw.get("entity_id")),
                name=name,
                url=url,
                test_type=_type_from_item(raw),
                keys=keys,
                duration=duration,
                languages=languages,
                job_levels=job_levels,
                description=description,
                search_text=search_text,
            )
        )
    return items


class Catalog:
    def __init__(self, items: Iterable[CatalogItem] | None = None) -> None:
        self.items = list(items) if items is not None else load_catalog()
        self.by_name = {item.name.lower(): item for item in self.items}
        self.by_url = {item.url: item for item in self.items}

    def require(self, name: str) -> CatalogItem:
        item = self.by_name.get(name.lower())
        if not item:
            available = ", ".join(sorted(self.by_name)[:8])
            raise KeyError(f"Catalog item not found: {name!r}. Examples: {available}")
        return item

    def pick(self, names: Iterable[str]) -> list[CatalogItem]:
        picked: list[CatalogItem] = []
        seen: set[str] = set()
        for name in names:
            item = self.require(name)
            if item.url not in seen:
                picked.append(item)
                seen.add(item.url)
        return picked[:10]
