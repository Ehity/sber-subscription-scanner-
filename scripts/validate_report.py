"""Проверяет согласованность JSON- и HTML-артефактов отчёта."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "subscription-web" / "backend"))

from report import validate_report_artifacts  # noqa: E402


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: python scripts/validate_report.py <report.json> <report.html>")
        return 2
    json_path = Path(sys.argv[1])
    html_path = Path(sys.argv[2])
    report = json.loads(json_path.read_text(encoding="utf-8"))
    html = html_path.read_text(encoding="utf-8")
    validate_report_artifacts(report, html)
    print(f"Artifact OK: {json_path.name} and {html_path.name} are consistent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
