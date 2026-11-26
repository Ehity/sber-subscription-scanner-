"""Генерация воспроизводимого HTML/JSON-отчёта по банковской выписке."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
from datetime import date
from pathlib import Path

from analyzer import detect_subscriptions, parse_csv
from services_db import enrich_subscriptions

REPORT_VERSION = 1


def build_report(csv_bytes: bytes, as_of: date, source_name: str) -> dict:
    transactions = parse_csv(csv_bytes)
    subscriptions = enrich_subscriptions(detect_subscriptions(transactions, as_of=as_of))
    total_monthly = round(sum(abs(item["monthly_cost"]) for item in subscriptions), 2)
    total_yearly = round(sum(abs(item["yearly_cost"]) for item in subscriptions), 2)
    return {
        "report_version": REPORT_VERSION,
        "as_of": as_of.isoformat(),
        "input_file": Path(source_name).name,
        "input_sha256": hashlib.sha256(csv_bytes).hexdigest(),
        "transaction_count": len(transactions),
        "subscription_count": len(subscriptions),
        "total_monthly": total_monthly,
        "total_yearly": total_yearly,
        "subscriptions": subscriptions,
        "notes": [
            "Отчёт построен по синтетической выписке и не содержит персональных данных.",
            "Суммы показывают текущие расходы на подписки, а не гарантированную экономию.",
            "Дата отчёта фиксирована, поэтому ближайшие списания воспроизводятся.",
        ],
    }


def validate_report(report: dict) -> None:
    if report.get("report_version") != REPORT_VERSION:
        raise ValueError("Неподдерживаемая версия отчёта")
    date.fromisoformat(report["as_of"])
    if len(report.get("input_sha256", "")) != 64:
        raise ValueError("В отчёте отсутствует SHA-256 входного файла")
    subscriptions = report.get("subscriptions", [])
    if report.get("subscription_count") != len(subscriptions):
        raise ValueError("subscription_count не совпадает со списком подписок")
    if report.get("transaction_count", 0) <= 0:
        raise ValueError("В отчёте нет транзакций")
    monthly = round(sum(abs(item["monthly_cost"]) for item in subscriptions), 2)
    yearly = round(sum(abs(item["yearly_cost"]) for item in subscriptions), 2)
    if report.get("total_monthly") != monthly or report.get("total_yearly") != yearly:
        raise ValueError("Итоговые суммы не совпадают с подписками")
    required = {"id", "name", "monthly_cost", "yearly_cost", "last_charge", "next_charge"}
    for subscription in subscriptions:
        if not required.issubset(subscription):
            raise ValueError("В подписке отсутствуют обязательные поля")


def validate_report_artifacts(report: dict, rendered_html: str) -> None:
    validate_report(report)
    if rendered_html != render_html(report):
        raise ValueError("HTML не соответствует JSON-отчёту")


def _money(value: float) -> str:
    return f"{value:,.2f}".replace(",", " ").replace(".", ",")


def _price_change(item: dict) -> str:
    change = item.get("price_change") or {}
    if not change.get("hasChange"):
        return "Без изменений"
    old = _money(change["oldPrice"])
    new = _money(change["newPrice"])
    return f"{old} → {new} ({change['percentChange']:+.2f}%)"


def render_html(report: dict) -> str:
    validate_report(report)
    rows = []
    for item in report["subscriptions"]:
        name = html.escape(item["name"])
        category = html.escape(item.get("category", "Прочее"))
        included = item.get("included_in")
        included_html = f"<span class=\"badge\">Входит: {html.escape(included)}</span>" if included else ""
        cancel_url = html.escape(item.get("cancel_url", ""), quote=True)
        merchants = html.escape(", ".join(item.get("merchants", [])))
        status = "Активна" if item.get("active") else "Вероятно, отменена"
        rows.append(
            "<tr>"
            f"<td><strong>{name}</strong><div class=\"muted\">{category}</div>{included_html}</td>"
            f"<td>{html.escape(item['period'])}</td>"
            f"<td class=\"num\">{_money(item['monthly_cost'])}</td>"
            f"<td class=\"num\">{_money(item['yearly_cost'])}</td>"
            f"<td>{item['charges']}</td>"
            f"<td>{_price_change(item)}</td>"
            f"<td>{item['last_charge']}<div class=\"muted\">Далее: {item['next_charge']}</div></td>"
            f"<td>{status}<div class=\"muted\">{merchants}</div></td>"
            f"<td><a href=\"{cancel_url}\" rel=\"noreferrer\">Отменить</a></td>"
            "</tr>"
        )

    notes = "".join(f"<li>{html.escape(note)}</li>" for note in report["notes"])
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Отчёт по подпискам — {html.escape(report['as_of'])}</title>
<style>
:root {{ color-scheme: light dark; font-family: Inter, system-ui, sans-serif; }}
body {{ margin: 0; background: #f4f7fb; color: #172033; }}
main {{ max-width: 1200px; margin: 0 auto; padding: 32px 20px 64px; }}
h1 {{ margin-bottom: 8px; }}
.muted, .meta {{ color: #64748b; font-size: 13px; }}
.cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 16px; margin: 24px 0; }}
.card {{ background: white; border: 1px solid #e2e8f0; border-radius: 16px; padding: 20px; }}
.card strong {{ display: block; font-size: 28px; margin-top: 8px; }}
.table-wrap {{ overflow-x: auto; background: white; border-radius: 16px; border: 1px solid #e2e8f0; }}
table {{ width: 100%; border-collapse: collapse; min-width: 1050px; }}
th, td {{ text-align: left; padding: 14px; border-bottom: 1px solid #e2e8f0; vertical-align: top; }}
th {{ background: #f8fafc; font-size: 12px; text-transform: uppercase; letter-spacing: .04em; }}
.num {{ text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }}
.badge {{ display: inline-block; margin-top: 6px; padding: 3px 8px; border-radius: 999px; background: #ecfdf5; color: #047857; font-size: 11px; }}
a {{ color: #2563eb; }}
ul {{ line-height: 1.7; }}
@media (prefers-color-scheme: dark) {{
  body {{ background: #0f172a; color: #e2e8f0; }}
  .card, .table-wrap {{ background: #1e293b; border-color: #334155; }}
  th {{ background: #0f172a; }}
  th, td {{ border-color: #334155; }}
  .muted, .meta {{ color: #94a3b8; }}
}}
</style>
</head>
<body>
<main>
  <h1>Отчёт по подпискам</h1>
  <div class="meta">Дата отчёта: {html.escape(report['as_of'])} · Источник: {html.escape(report['input_file'])}</div>
  <div class="meta">SHA-256: <code>{html.escape(report['input_sha256'])}</code></div>
  <div class="cards">
    <div class="card">Транзакций<strong>{report['transaction_count']}</strong></div>
    <div class="card">Подписок<strong>{report['subscription_count']}</strong></div>
    <div class="card">Расходы в месяц<strong>{_money(report['total_monthly'])} ₽</strong></div>
    <div class="card">Расходы в год<strong>{_money(report['total_yearly'])} ₽</strong></div>
  </div>
  <div class="table-wrap">
    <table>
      <thead><tr><th>Подписка</th><th>Период</th><th>В месяц</th><th>В год</th><th>Списаний</th><th>Смена цены</th><th>Даты</th><th>Статус</th><th>Действие</th></tr></thead>
      <tbody>{''.join(rows)}</tbody>
    </table>
  </div>
  <h2>Ограничения</h2>
  <ul>{notes}</ul>
</main>
</body>
</html>
"""


def write_report(input_path: Path, html_path: Path, json_path: Path, as_of: date) -> dict:
    report = build_report(input_path.read_bytes(), as_of, input_path.name)
    validate_report(report)
    html_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(render_html(report), encoding="utf-8")
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Создаёт HTML и JSON отчёт по подпискам")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--html", type=Path, required=True)
    parser.add_argument("--json", type=Path, required=True)
    parser.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    args = parser.parse_args()
    report = write_report(args.input, args.html, args.json, args.as_of)
    print(
        f"Report OK: {report['subscription_count']} subscriptions, "
        f"{report['total_monthly']:.2f} RUB/month, as of {report['as_of']}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
