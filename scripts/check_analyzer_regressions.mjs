import assert from "node:assert/strict";
import fs from "node:fs";

import {
  detectSubscriptions,
  parseCsvText,
  parsePdfDateStr,
  subscriptionId,
} from "../subscription-web/frontend/src/lib/analyzer.js";

const invalidCsv = "Date,Description,Amount\n2026-02-30,INVALID,-100.00\n";
assert.equal(parseCsvText(invalidCsv).length, 0, "невалидная календарная дата должна игнорироваться");
assert.equal(parsePdfDateStr("31.02.2026"), null, "невалидная PDF-дата должна отклоняться");

const longPrefix = `UNKNOWN SERVICE ${"A".repeat(50)}`;
assert.notEqual(
  subscriptionId(`${longPrefix} ALPHA`),
  subscriptionId(`${longPrefix} BETA`),
  "длинные названия не должны терять различия при создании id",
);

const csv = fs.readFileSync(new URL("../examples/demo_statement.csv", import.meta.url), "utf8");
const subscriptions = detectSubscriptions(parseCsvText(csv));
const ids = subscriptions.map((subscription) => subscription.id);
assert.equal(new Set(ids).size, ids.length, "идентификаторы подписок должны быть уникальны");
assert(ids.includes("muzyka_podpiska"), "кириллическое название должно давать транслитерированный id");

const yandex = subscriptions.find((subscription) => subscription.name === "Яндекс Плюс");
assert(yandex, "варианты YNDX_PLUS и YANDEX PLUS должны объединяться в один бренд");
assert.equal(yandex.charges, 4);

const zvuk = subscriptions.find((subscription) => subscription.name === "Звук");
assert(zvuk?.price_change?.hasChange, "промо-цена и полная цена должны распознаваться как смена тарифа");

console.log(`Analyzer regressions OK: ${subscriptions.length} subscriptions, unique IDs, valid dates, brand glue.`);
