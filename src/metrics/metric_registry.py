import json
from pathlib import Path

REGISTRY_PATH = Path(__file__).resolve().parents[2] / "config" / "metric_definitions.json"


def load_metric_registry() -> dict:
    with open(REGISTRY_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def get_metric_map() -> dict[str, dict]:
    data = load_metric_registry()
    return {m["code"]: m for m in data["metrics"]}