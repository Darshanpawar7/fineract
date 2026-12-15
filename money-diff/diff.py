# Licensed to the Apache Software Foundation (ASF) under one
# or more contributor license agreements. See the NOTICE file
# distributed with this work for additional information
# regarding copyright ownership. The ASF licenses this file
# to you under the Apache License, Version 2.0 (the
# "License"); you may not use this file except in compliance
# with the License. You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing,
# software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
# KIND, either express or implied. See the License for the
# specific language governing permissions and limitations
# under the License.
"""Compare two runs of money fingerprints (MoneyFingerprintHook) and report every amount that changed.

usage: diff.py BASE_DIR CHANGED_DIR --label TEXT [--md FILE] [--json FILE]

Each run directory holds <feature file>/<line>.json, one file per scenario. Ids, external ids, account numbers,
names and audit timestamps are removed first, so only what a customer or an accountant would see is compared:
amounts, business dates, statuses, schedule rows, transactions, charges and journal entries.
"""
import argparse
import copy
import json
import re
from decimal import Decimal
from pathlib import Path

# Case-sensitive on purpose: "Id$" must not match "Paid".
DROP_KEY = re.compile(r"^(id|externalId|accountNo|resourceId|clientName|displayName|clientDisplayName|groupName"
                      r"|loanOfficerName|staffName|officeName|clientAccountNo|clientExternalId)$|Id$|Ids$|ExternalId$"
                      r"|AccountNo$|Username$|Firstname$|Lastname$|FirstName$|LastName$")
DROP_KEY_ANY_CASE = re.compile(r"created|lastmodified|modifiedon|lastupdated", re.IGNORECASE)

# Lists that Fineract returns in no fixed order (two identical runs gave them in different orders), with the fields
# that identify an element. They are sorted by those fields, then by the whole element, before comparing.
UNORDERED_LISTS = {
    "loanChargePaidByList": ("installmentNumber", "name"),
    "charges": ("name", "dueDate"),
    "transactionRelations": ("relationType", "toLoanTransaction", "fromLoanTransaction"),
    "disbursementDetails": ("expectedDisbursementDate", "actualDisbursementDate"),
}
# Database ids of other transactions; replaced by the position of that transaction in the loan.
TRANSACTION_REFERENCES = ("toLoanTransaction", "fromLoanTransaction")

CATEGORIES = (
    ("journalEntries", "accounting (journal entries)"),
    ("repaymentSchedule", "repayment schedule"),
    ("transactions", "transactions"),
    ("summary", "loan summary"),
    ("charges", "charges"),
)


def load_run(directory):
    run = {}
    for path in Path(directory).glob("*/*.json"):
        data = json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)
        run[(data["feature"], int(data["line"]))] = data
    return run


def as_date(value):
    if isinstance(value, list) and len(value) == 3 and all(isinstance(x, int) for x in value) and value[0] > 1900:
        return "%04d-%02d-%02d" % tuple(value)
    return None


def canonical(value):
    return json.dumps(value, sort_keys=True, default=str)


def element_key(element, fields):
    if not isinstance(element, dict):
        return ((), canonical(element))
    return (tuple(str(element.get(f, "")) for f in fields), canonical(element))


def schedule_row_key(row):
    # Rows keep their order (due date, then period number); payout rows of the same day, which carry no period
    # number and came back in either order, are ordered by their content.
    if not isinstance(row, dict):
        return ("", -1, canonical(row))
    period = row.get("period")
    return (str(row.get("dueDate", "")), period if isinstance(period, int) else -1, canonical(row))


def clean(value, key=None):
    if isinstance(value, dict):
        return {k: clean(v, k) for k, v in value.items() if not DROP_KEY.search(k) and not DROP_KEY_ANY_CASE.search(k)}
    if isinstance(value, list):
        date = as_date(value)
        if date:
            return date
        cleaned = [clean(v) for v in value]
        if key in UNORDERED_LISTS:
            return sorted(cleaned, key=lambda e: element_key(e, UNORDERED_LISTS[key]))
        if key == "periods":
            return sorted(cleaned, key=schedule_row_key)
        return cleaned
    return value


def replace_transaction_references(transactions, transaction_index):
    for transaction in transactions:
        if not isinstance(transaction, dict):
            continue
        for relation in transaction.get("transactionRelations") or []:
            for field in TRANSACTION_REFERENCES:
                if isinstance(relation, dict) and field in relation:
                    position = transaction_index.get(relation[field])
                    relation[field] = "transaction %d" % position if position is not None else "(not in this loan)"


def journal_entry(entry, transaction_index):
    reference = str(entry.get("transactionId") or "")
    number = reference[1:] if reference[:1].isalpha() else reference
    return {
        "transaction": transaction_index.get(int(number)) if number.isdigit() else None,
        "date": as_date(entry.get("transactionDate")) or entry.get("transactionDate"),
        "side": (entry.get("entryType") or {}).get("value"),
        "glAccount": "%s %s" % (entry.get("glAccountCode"), entry.get("glAccountName")),
        "amount": entry.get("amount"),
        "reversed": entry.get("reversed"),
    }


def journal_sort_key(entry):
    return (entry["transaction"] is None, entry["transaction"] or 0, str(entry["date"]), str(entry["side"]),
            entry["glAccount"], str(entry["amount"]), str(entry["reversed"]))


def normalize_loan(item):
    loan = copy.deepcopy(item.get("loan") or {})  # each run is compared more than once: never change it
    transactions = loan.get("transactions") or []
    transaction_index = {t.get("id"): i for i, t in enumerate(transactions) if isinstance(t, dict)}
    entries = [journal_entry(e, transaction_index) for e in item.get("journalEntries") or []]
    replace_transaction_references(transactions, transaction_index)
    return {"loan": clean(loan), "journalEntries": sorted(entries, key=journal_sort_key)}


def flatten(value, prefix, out):
    if isinstance(value, dict):
        for key in sorted(value):
            flatten(value[key], "%s.%s" % (prefix, key) if prefix else key, out)
    elif isinstance(value, list):
        if not value:
            out[prefix] = "[]"
        for i, element in enumerate(value):
            flatten(element, "%s[%d]" % (prefix, i), out)
    else:
        out[prefix] = value


def scenario_values(scenario):
    out = {}
    for i, item in enumerate(scenario.get("loans") or []):
        flatten(normalize_loan(item), "loan%d" % (i + 1), out)
    if scenario.get("error"):
        out["error"] = scenario["error"]
    return out


def category(path):
    for key, name in CATEGORIES:
        if "." + key in path:
            return name
    return "other loan fields"


def compare(base, changed):
    results = []
    for key in sorted(set(base) & set(changed)):
        before, after = scenario_values(base[key]), scenario_values(changed[key])
        differences = [(p, before.get(p, "(absent)"), after.get(p, "(absent)"))
                       for p in sorted(set(before) | set(after)) if before.get(p, "(absent)") != after.get(p, "(absent)")]
        results.append({
            "feature": key[0], "line": key[1], "name": changed[key]["name"],
            "baseStatus": base[key]["status"], "changedStatus": changed[key]["status"],
            "loans": len(changed[key].get("loans") or []),
            "values": len(after),
            "differences": differences,
            "categories": sorted({category(p) for p, _, _ in differences}),
        })
    return results


def report(label, base, changed, results, examples=12):
    compared = len(results)
    with_money = [r for r in results if r["loans"]]
    changed_scenarios = [r for r in results if r["differences"]]
    hidden = [r for r in changed_scenarios if r["changedStatus"] == "PASSED"]
    lines = ["## %s" % label, ""]
    lines.append("| | |")
    lines.append("|---|---|")
    lines.append("| Scenarios compared | %d (%d with loans, %d values each on average) |" % (
        compared, len(with_money), sum(r["values"] for r in with_money) // max(1, len(with_money))))
    lines.append("| Only in one run | %d |" % len(set(base) ^ set(changed)))
    lines.append("| Steps that failed in the changed run | %d of %d scenarios |" % (
        sum(1 for r in results if r["changedStatus"] != "PASSED"), compared))
    lines.append("| **Scenarios where money changed** | **%d** |" % len(changed_scenarios))
    lines.append("| ... and every step still passed | %d |" % len(hidden))
    lines.append("")
    if changed_scenarios:
        counts = {}
        for r in changed_scenarios:
            for c in r["categories"]:
                counts[c] = counts.get(c, 0) + 1
        lines.append("What changed: " + ", ".join("%s in %d scenarios" % (c, n) for c, n in sorted(counts.items(), key=lambda x: -x[1])))
        lines.append("")
        by_feature = {}
        for r in changed_scenarios:
            by_feature.setdefault(r["feature"], []).append(r)
        lines.append("| Test file | Scenarios with changed money | of which all steps passed |")
        lines.append("|---|---|---|")
        for feature, rows in sorted(by_feature.items()):
            lines.append("| %s | %d | %d |" % (feature, len(rows), sum(1 for r in rows if r["changedStatus"] == "PASSED")))
        lines.append("")
        lines.append("<details><summary>Examples</summary>")
        lines.append("")
        for r in (hidden + [r for r in changed_scenarios if r not in hidden])[:examples]:
            lines.append("**%s:%d** %s (steps %s)" % (r["feature"], r["line"], r["name"], r["changedStatus"].lower()))
            lines.append("")
            lines.append("```")
            for path, before, after in r["differences"][:8]:
                lines.append("%s: %s -> %s" % (path, before, after))
            if len(r["differences"]) > 8:
                lines.append("... %d more" % (len(r["differences"]) - 8))
            lines.append("```")
            lines.append("")
        lines.append("</details>")
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("changed")
    parser.add_argument("--label", required=True)
    parser.add_argument("--md")
    parser.add_argument("--json")
    args = parser.parse_args()
    base, changed = load_run(args.base), load_run(args.changed)
    results = compare(base, changed)
    text = report(args.label, base, changed, results)
    print(text)
    if args.md:
        Path(args.md).write_text(text + "\n", encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps(results, default=str, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
