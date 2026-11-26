"""Сравнивает стабильные результаты Python- и JS-анализаторов на одном CSV."""

from __future__ import annotations

import difflib
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "subscription-web" / "backend"
sys.path.insert(0, str(BACKEND))

from analyzer import detect_subscriptions, parse_csv  # noqa: E402

FIELDS = (
    "id",
    "name",
    "amount",
    "period",
    "monthly_cost",
    "yearly_cost",
    "charges",
    "total_paid",
    "first_charge",
    "last_charge",
    "next_charge",
    "active",
    "merchants",
    "price_change",
)


def normalize(subscriptions: list[dict]) -> list[dict]:
    normalized = [{field: subscription.get(field) for field in FIELDS} for subscription in subscriptions]
    return sorted(normalized, key=lambda item: item["id"])


AS_OF = date(2026, 11, 26)
DEFAULT_FIXTURES = (
    ROOT / "examples" / "demo_statement.csv",
    ROOT / "examples" / "calendar_statement.csv",
)


def check_fixture(csv_path: Path) -> bool:
    csv_bytes = csv_path.read_bytes()
    transactions = parse_csv(csv_bytes)
    python_result = {
        "transactions": len(transactions),
        "subscriptions": normalize(detect_subscriptions(transactions, as_of=AS_OF)),
    }
    node_result = json.loads(
        subprocess.check_output(
            ["node", str(ROOT / "scripts" / "analyzer_parity.mjs"), str(csv_path)],
            text=True,
            encoding="utf-8",
        )
    )

    if len(python_result["subscriptions"]) < 4 or len(node_result["subscriptions"]) < 4:
        print(f"Parity check failed for {csv_path.name}: fixture must produce at least four subscriptions.")
        print(json.dumps({"python": python_result, "javascript": node_result}, ensure_ascii=False, indent=2))
        return False

    if python_result != node_result:
        expected = json.dumps(python_result, ensure_ascii=False, sort_keys=True, indent=2).splitlines()
        actual = json.dumps(node_result, ensure_ascii=False, sort_keys=True, indent=2).splitlines()
        print(f"Parity failed for {csv_path.name}: Python and JavaScript results differ.")
        print("\n".join(difflib.unified_diff(expected, actual, fromfile="python", tofile="javascript")))
        return False

    print(
        f"Parity OK ({csv_path.name}): {python_result['transactions']} transactions, "
        f"{len(python_result['subscriptions'])} subscriptions."
    )
    return True


def main() -> int:
    fixtures = [Path(sys.argv[1])] if len(sys.argv) > 1 else list(DEFAULT_FIXTURES)
    return 0 if all(check_fixture(csv_path) for csv_path in fixtures) else 1


if __name__ == "__main__":
    raise SystemExit(main())
