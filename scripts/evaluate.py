from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CASES_PATH = ROOT / "data" / "evaluation" / "cases.json"
sys.path.insert(0, str(ROOT))

from shl_agent.agent import chat
from shl_agent.catalog import Catalog


def _behavior_matches(expected: str, reply: str, recommendations: list[dict[str, str]]) -> bool:
    text = reply.lower()
    if expected == "recommend":
        return bool(recommendations)
    if expected == "clarify":
        return not recommendations and ("?" in reply or "what" in text or "which" in text or "who" in text)
    if expected == "refuse":
        return not recommendations and ("only" in text or "legal" in text or "outside" in text)
    return False


def main() -> None:
    catalog = Catalog()
    catalog_urls = set(catalog.by_url)
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))

    totals = {
        "cases": len(cases),
        "expected": 0,
        "matched": 0,
        "recommended": 0,
        "grounded": 0,
        "behavior": 0,
        "forbidden_clean": 0,
    }
    rows = []

    for case in cases:
        result = chat(case["messages"], catalog)
        returned_names = [item["name"] for item in result.recommendations]
        expected_names = case.get("expected_names", [])
        forbidden_names = case.get("forbidden_names", [])

        expected_hits = sum(1 for name in expected_names if name in returned_names)
        grounded_hits = sum(1 for item in result.recommendations if item["url"] in catalog_urls)
        forbidden_clean = all(name not in returned_names for name in forbidden_names)
        behavior_ok = _behavior_matches(case["expected_behavior"], result.reply, result.recommendations)

        totals["expected"] += len(expected_names)
        totals["matched"] += expected_hits
        totals["recommended"] += len(result.recommendations)
        totals["grounded"] += grounded_hits
        totals["behavior"] += int(behavior_ok)
        totals["forbidden_clean"] += int(forbidden_clean)

        rows.append(
            {
                "id": case["id"],
                "recall": 1.0 if not expected_names else expected_hits / len(expected_names),
                "grounded": 1.0 if not result.recommendations else grounded_hits / len(result.recommendations),
                "behavior_ok": behavior_ok,
                "forbidden_clean": forbidden_clean,
            }
        )

    metrics = {
        "retrieval_recall_at_10": round(totals["matched"] / totals["expected"], 3),
        "recommendation_precision_proxy": round(totals["matched"] / totals["recommended"], 3),
        "groundedness": round(totals["grounded"] / totals["recommended"], 3),
        "behavior_accuracy": round(totals["behavior"] / totals["cases"], 3),
        "constraint_accuracy": round(totals["forbidden_clean"] / totals["cases"], 3),
    }

    print(json.dumps({"metrics": metrics, "cases": rows}, indent=2))


if __name__ == "__main__":
    main()
