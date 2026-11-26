import fs from "node:fs";

import {
  detectSubscriptions,
  parseCsvText,
} from "../subscription-web/frontend/src/lib/analyzer.js";

const csvPath = process.argv[2];
if (!csvPath) throw new Error("Usage: node scripts/analyzer_parity.mjs <statement.csv>");

const transactions = parseCsvText(fs.readFileSync(csvPath, "utf8"));
const fields = [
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
];
const subscriptions = detectSubscriptions(transactions, "2026-11-26")
  .map((subscription) => Object.fromEntries(fields.map((field) => [field, subscription[field]])))
  .sort((a, b) => a.id.localeCompare(b.id));

process.stdout.write(JSON.stringify({ transactions: transactions.length, subscriptions }));
