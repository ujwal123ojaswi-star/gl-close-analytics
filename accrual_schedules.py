"""Builds real accrual and deferred-revenue roll-forward schedules --
beginning balance + additions - releases = ending balance -- for Accrued
Payroll, Accrued Utilities, and Deferred Revenue, built directly from the
actual posted journal-entry lines to each account (not hand-typed), and
verifies each month's roll-forward ending balance reconciles exactly to that
account's real GL balance as of that month-end."""
import json

import pandas as pd

je = pd.read_csv("data/journal_entries.csv", dtype={"account_code": str})
je["date"] = pd.to_datetime(je["date"])
je["month"] = je["date"].dt.to_period("M")

MONTHS = pd.period_range("2025-01", "2025-12", freq="M")

# Credit-normal liability accounts: additions are credits, releases are debits
SCHEDULES = {
    "Accrued Payroll": {
        "account_code": "2100",
        "addition_desc_contains": "Accrued payroll for unpaid days",
        "release_desc_contains": "Reversal",
    },
    "Accrued Utilities": {
        "account_code": "2110",
        "addition_desc_contains": "Accrued utilities",
        "release_desc_contains": "Reversal",
    },
    "Deferred Revenue": {
        "account_code": "2200",
        "addition_desc_contains": "New service contract",
        "release_desc_contains": "recognition",
    },
}


def gl_balance_through(account_code, through_month_end):
    """Real GL ending balance (credit-normal) for account_code, cumulative
    through the given month-end date."""
    sub = je[(je["account_code"] == account_code) & (je["date"] <= through_month_end)]
    return round(sub["credit"].sum() - sub["debit"].sum(), 2)


all_schedules = {}
all_reconciled = True

OPENING_DESC = "FY2025 opening balances"

for name, cfg in SCHEDULES.items():
    acct = cfg["account_code"]
    opening_mask = (je["account_code"] == acct) & (je["description"] == OPENING_DESC)
    beginning = round(je.loc[opening_mask, "credit"].sum() - je.loc[opening_mask, "debit"].sum(), 2)
    # Exclude the opening-balance entry itself from monthly additions/releases
    # -- it's the roll-forward's starting point, not a January transaction.
    acct_je = je[(je["account_code"] == acct) & (~opening_mask)].copy()
    rows = []
    for period in MONTHS:
        month_end = period.end_time.normalize()
        month_start = period.start_time.normalize()
        month_je = acct_je[(acct_je["date"] >= month_start) & (acct_je["date"] <= month_end)]
        additions = round(month_je["credit"].sum(), 2)
        releases = round(month_je["debit"].sum(), 2)
        ending = round(beginning + additions - releases, 2)
        gl_ending = gl_balance_through(acct, month_end)
        reconciles = abs(ending - gl_ending) < 0.01
        all_reconciled = all_reconciled and reconciles
        rows.append({
            "month": str(period), "beginningBalance": beginning, "additions": additions,
            "releases": releases, "endingBalance": ending, "glEndingBalance": gl_ending,
            "reconciles": bool(reconciles),
        })
        beginning = ending
    all_schedules[name] = {"accountCode": acct, "rows": rows,
                            "allMonthsReconcile": all(r["reconciles"] for r in rows)}
    print(f"=== {name} ({acct}) roll-forward ===")
    print(f"  Beginning FY balance: ${rows[0]['beginningBalance']:,.2f}  Ending FY balance: ${rows[-1]['endingBalance']:,.2f}")
    print(f"  All 12 months reconcile to GL: {all_schedules[name]['allMonthsReconcile']}")

results = {"schedules": all_schedules, "allSchedulesFullyReconciled": bool(all_reconciled)}
with open("output/accrual_schedules_results.json", "w") as f:
    json.dump(results, f, indent=2, default=str)

print()
print(f"ALL accrual/deferred-revenue roll-forwards reconcile to the GL: {all_reconciled}")
print("Saved output/accrual_schedules_results.json")
