"""Benford's Law analysis on the leading-digit distribution of journal entry
line amounts -- a genuine, widely-used forensic-accounting/audit technique
for flagging potential manipulation (Nigrini, 1996 onward). Computes the
real chi-square statistic and Nigrini's MAD (Mean Absolute Deviation)
against the theoretical Benford distribution P(d) = log10(1 + 1/d), run on
(1) the full population of nonzero JE line amounts, and (2) the
Manual-Adjusting entry_source subset only -- the population where the
round-dollar anomalies were deliberately concentrated -- so the comparison
honestly shows whether/how the injected anomalies shift the statistic.

Nigrini's MAD conformity thresholds (first-digit test, 9 buckets):
  < 0.006            close conformity
  0.006 - 0.012       acceptable conformity
  0.012 - 0.015       marginally acceptable conformity
  > 0.015            nonconformity
"""
import json

import numpy as np
import pandas as pd
from scipy import stats

je = pd.read_csv("data/journal_entries.csv", dtype={"account_code": str})

BENFORD = {d: np.log10(1 + 1 / d) for d in range(1, 10)}


def leading_digit(x):
    x = abs(x)
    if x <= 0:
        return None
    while x < 1:
        x *= 10
    while x >= 10:
        x /= 10
    return int(x)


def benford_stats(amounts, label):
    digits = [leading_digit(a) for a in amounts if a and a > 0]
    digits = [d for d in digits if d is not None]
    n = len(digits)
    counts = pd.Series(digits).value_counts().reindex(range(1, 10), fill_value=0).sort_index()
    observed_prop = (counts / n).to_dict()
    expected_counts = np.array([BENFORD[d] * n for d in range(1, 10)])
    observed_counts = counts.values.astype(float)
    chi_sq = float(np.sum((observed_counts - expected_counts) ** 2 / expected_counts))
    p_value = float(1 - stats.chi2.cdf(chi_sq, df=8))
    mad = float(np.mean([abs(observed_prop[d] - BENFORD[d]) for d in range(1, 10)]))
    if mad < 0.006:
        conformity = "Close conformity"
    elif mad < 0.012:
        conformity = "Acceptable conformity"
    elif mad < 0.015:
        conformity = "Marginally acceptable conformity"
    else:
        conformity = "Nonconformity"
    print(f"--- {label} (n={n}) ---")
    print(f"  Chi-square: {chi_sq:.4f}  (df=8, p={p_value:.4f})")
    print(f"  MAD: {mad:.5f}  -> {conformity}")
    return {
        "label": label, "n": n,
        "observedDigitCounts": {str(d): int(counts[d]) for d in range(1, 10)},
        "observedProportions": {str(d): round(observed_prop[d], 5) for d in range(1, 10)},
        "expectedProportions": {str(d): round(BENFORD[d], 5) for d in range(1, 10)},
        "chiSquare": round(chi_sq, 4), "degreesOfFreedom": 8, "pValue": round(p_value, 4),
        "mad": round(mad, 5), "conformity": conformity,
    }


je["amount"] = je["debit"].where(je["debit"] > 0, je["credit"])
full_pop = je["amount"].tolist()
manual_pop = je.loc[je["entry_source"] == "Manual-Adjusting", "amount"].tolist()
subledger_pop = je.loc[je["entry_source"].isin(["Subledger-AR", "Subledger-AP"]), "amount"].tolist()

full_result = benford_stats(full_pop, "Full population (all JE line amounts)")
subledger_result = benford_stats(subledger_pop, "Subledger-only population (naturally varying AR/AP transactions, no injected anomalies)")
manual_result = benford_stats(manual_pop, "Manual-Adjusting subset (where round-dollar anomalies were concentrated)")

print(
    "Note: the full population includes Recurring-Standard postings (rent, depreciation, insurance amortization, "
    "standard payroll) that repeat the same fixed amount every month -- a well-documented real confound for "
    "whole-ledger Benford testing. The Subledger-only population (naturally varying, no injected anomalies) isolates "
    "that effect; the Manual-Adjusting subset isolates where this project's injected round-dollar anomalies live."
)

results = {"fullPopulation": full_result, "subledgerOnlyPopulation": subledger_result, "manualAdjustingSubset": manual_result}
with open("output/benford_results.json", "w") as f:
    json.dump(results, f, indent=2, default=str)

print()
print(f"MAD comparison: full population {full_result['mad']:.5f} ({full_result['conformity']}) "
      f"vs. Manual-Adjusting subset {manual_result['mad']:.5f} ({manual_result['conformity']})")
print("Saved output/benford_results.json")
