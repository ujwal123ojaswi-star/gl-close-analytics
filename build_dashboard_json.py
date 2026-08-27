"""Consolidates every analysis script's real output into a single
output/gl_dashboard_data.json designed to directly power the React demo."""
import json

import pandas as pd


def load(name):
    with open(f"output/{name}") as f:
        return json.load(f)


coa = pd.read_csv("data/chart_of_accounts.csv", dtype={"account_code": str})
je = pd.read_csv("data/journal_entries.csv", dtype={"account_code": str})

tb = load("trial_balance_results.json")
benford = load("benford_results.json")
dup = load("duplicate_detection_results.json")
rd = load("round_dollar_detection_results.json")
timing = load("unusual_timing_detection_results.json")
accr = load("accrual_schedules_results.json")
fs = load("financial_statements_results.json")
ratios = load("ratio_analysis_results.json")
close = load("close_metrics_results.json")

kpis = {
    "fiscalYear": "FY2025 (2025-01-01 to 2025-12-31)",
    "totalJournalEntries": tb["entryCount"],
    "totalLines": tb["lineCount"],
    "totalAccounts": len(coa),
    "trialBalanceBalanced": tb["balanced"],
    "totalDebits": tb["totalDebits"],
    "totalCredits": tb["totalCredits"],
    "benfordFullPopulationMad": benford["fullPopulation"]["mad"],
    "benfordFullPopulationConformity": benford["fullPopulation"]["conformity"],
    "benfordManualAdjustingMad": benford["manualAdjustingSubset"]["mad"],
    "benfordManualAdjustingConformity": benford["manualAdjustingSubset"]["conformity"],
    "duplicatePrecision": dup["precision"], "duplicateRecall": dup["recall"],
    "roundDollarScopedPrecision": rd["scopedToManualAdjusting"]["precision"],
    "roundDollarScopedRecall": rd["scopedToManualAdjusting"]["recall"],
    "timingScopedPrecision": timing["scopedToManualAdjusting"]["precision"],
    "timingScopedRecall": timing["scopedToManualAdjusting"]["recall"],
    "revenue": fs["incomeStatement"]["totalRevenue"],
    "netIncome": fs["incomeStatement"]["netIncome"],
    "netMarginPct": fs["incomeStatement"]["netMarginPct"],
    "totalAssets": fs["balanceSheet"]["assets"]["totalAssets"],
    "balanceSheetBalances": fs["balanceSheet"]["balances"],
    "closeChecklistCompletionPct": close["closeChecklistCompletionPct"],
}

def clean_nan(records):
    """pandas' string dtype leaves NaN as a literal float even after
    .where()/.fillna(None) in some pandas versions, and Python's json.dump
    happily emits an invalid `NaN` token for it -- which breaks strict JSON
    parsers (e.g. Vite's JSON loader for the React demo). Replace any NaN
    float with None explicitly, record by record."""
    for r in records:
        for k, v in r.items():
            if isinstance(v, float) and v != v:  # NaN != NaN
                r[k] = None
    return records


dashboard = {
    "kpis": kpis,
    "chartOfAccounts": clean_nan(coa.to_dict(orient="records")),
    "trialBalance": tb,
    "benford": benford,
    "duplicateDetection": dup,
    "roundDollarDetection": rd,
    "timingDetection": timing,
    "accrualSchedules": accr,
    "incomeStatement": fs["incomeStatement"],
    "balanceSheet": fs["balanceSheet"],
    "ratios": ratios,
    "closeMetrics": close,
}

with open("output/gl_dashboard_data.json", "w") as f:
    json.dump(dashboard, f, indent=2, default=str)

import os
size_kb = os.path.getsize("output/gl_dashboard_data.json") / 1024
print(f"Saved output/gl_dashboard_data.json ({size_kb:.1f} KB)")
print(f"Top-level keys: {list(dashboard.keys())}")
