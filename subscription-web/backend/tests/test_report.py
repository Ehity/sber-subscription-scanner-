"""Тесты воспроизводимого генератора отчёта."""

import json
from datetime import date
from pathlib import Path

import pytest

from report import (
    build_report,
    render_html,
    validate_report,
    validate_report_artifacts,
    write_report,
)

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT / "examples" / "demo_statement.csv"


def test_build_report_is_reproducible():
    report = build_report(FIXTURE.read_bytes(), date(2026, 11, 26), FIXTURE.name)
    assert report["transaction_count"] == 26
    assert report["subscription_count"] == 5
    assert report["as_of"] == "2026-11-26"
    assert len(report["input_sha256"]) == 64
    assert report["total_monthly"] == round(
        sum(abs(item["monthly_cost"]) for item in report["subscriptions"]), 2
    )
    netflix = next(item for item in report["subscriptions"] if item["name"] == "Netflix")
    assert netflix["next_charge"] == "2026-12-05"


def test_write_report_creates_matching_artifacts(tmp_path):
    html_path = tmp_path / "report.html"
    json_path = tmp_path / "report.json"
    report = write_report(FIXTURE, html_path, json_path, date(2026, 11, 26))
    assert json.loads(json_path.read_text(encoding="utf-8")) == report
    assert html_path.read_text(encoding="utf-8") == render_html(report)


def test_render_html_escapes_subscription_name():
    report = build_report(FIXTURE.read_bytes(), date(2026, 11, 26), FIXTURE.name)
    report["subscriptions"][0]["name"] = "<script>alert(1)</script>"
    rendered = render_html(report)
    assert "<script>alert(1)</script>" not in rendered
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in rendered


def test_validate_report_rejects_inconsistent_totals():
    report = build_report(FIXTURE.read_bytes(), date(2026, 11, 26), FIXTURE.name)
    report["total_monthly"] += 1
    with pytest.raises(ValueError, match="Итоговые суммы"):
        validate_report(report)


def test_validate_report_artifacts_rejects_stale_html():
    report = build_report(FIXTURE.read_bytes(), date(2026, 11, 26), FIXTURE.name)
    stale_html = render_html(report).replace("1 895,00", "1 896,00", 1)
    with pytest.raises(ValueError, match="HTML не соответствует"):
        validate_report_artifacts(report, stale_html)
