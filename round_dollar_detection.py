"""Round-dollar-amount bias detection: a real forensic-accounting red-flag
heuristic -- manual/adjusting journal entries that are suspiciously round
(exact multiples of $1,000) at a materially higher rate than the surrounding
population suggest quick, unsupported estimates rather than entries tied to
a source document. Flags every entry whose amount is an exact multiple of
$1,000, compares the round-dollar RATE inside the Manual-Adjusting
entry_source population against the rest of the ledger, and separately
scores per-entry flagging against the injected ground truth."""
import json

import pandas as pd

je = pd.read_csv("data/journal_entries.csv", dtype={"account_code": str})
gt = pd.read_csv("data/injected_anomalies_ground_truth.csv")
gt_round = gt[gt["anomaly_type"] == "round_dollar"].copy()
gt_ids = set(zip(gt_round["entry_id"], gt_round["line_id"]))

je["amount"] = je["debit"].where(je["debit"] > 0, je["credit"])
je["is_round_1000"] = (je["amount"] > 0) & (je["amount"] % 1000 == 0)

manual = je[je["entry_source"] == "Manual-Adjusting"]
rest = je[je["entry_source"] != "Manual-Adjusting"]

manual_rate = manual["is_round_1000"].mean()
rest_rate = rest["is_round_1000"].mean()
lift = manual_rate / rest_rate if rest_rate else float("inf")

je["row_key"] = list(zip(je["entry_id"], je["line_id"]))
je["is_injected"] = je["row_key"].isin(gt_ids)
flagged = je[je["is_round_1000"]]

tp = int((je["is_round_1000"] & je["is_injected"]).sum())
fp = int((je["is_round_1000"] & ~je["is_injected"]).sum())
fn = int((~je["is_round_1000"] & je["is_injected"]).sum())
tn = int((~je["is_round_1000"] & ~je["is_injected"]).sum())
precision = tp / (tp + fp) if (tp + fp) else 0.0
recall = tp / (tp + fn) if (tp + fn) else 0.0
f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0

# Naive whole-population flagging has weak precision because legitimate
# RECURRING entries (rent, depreciation, insurance amortization) are
# naturally round-dollar too -- exactly why real JE testing scopes this
# heuristic to non-standard/manual entries rather than the whole GL.
scoped = je[je["entry_source"] == "Manual-Adjusting"]
s_tp = int((scoped["is_round_1000"] & scoped["is_injected"]).sum())
s_fp = int((scoped["is_round_1000"] & ~scoped["is_injected"]).sum())
s_fn = int((~scoped["is_round_1000"] & scoped["is_injected"]).sum())
s_tn = int((~scoped["is_round_1000"] & ~scoped["is_injected"]).sum())
s_precision = s_tp / (s_tp + s_fp) if (s_tp + s_fp) else 0.0
s_recall = s_tp / (s_tp + s_fn) if (s_tp + s_fn) else 0.0
s_f1 = 2 * s_precision * s_recall / (s_precision + s_recall) if (s_precision + s_recall) else 0.0

results = {
    "manualAdjustingRoundDollarRate": round(float(manual_rate), 4),
    "restOfPopulationRoundDollarRate": round(float(rest_rate), 4),
    "lift": round(float(lift), 2),
    "manualAdjustingCount": int(len(manual)),
    "manualAdjustingRoundCount": int(manual["is_round_1000"].sum()),
    "restOfPopulationCount": int(len(rest)),
    "restOfPopulationRoundCount": int(rest["is_round_1000"].sum()),
    "wholePopulationNaive": {
        "confusionMatrix": {"truePositives": tp, "falsePositives": fp, "falseNegatives": fn, "trueNegatives": tn},
        "precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4),
        "note": "Flagging every $1,000-round amount across the WHOLE ledger has weak precision because "
                "legitimate recurring entries (rent, depreciation, insurance amortization) are naturally round-dollar too.",
    },
    "scopedToManualAdjusting": {
        "confusionMatrix": {"truePositives": s_tp, "falsePositives": s_fp, "falseNegatives": s_fn, "trueNegatives": s_tn},
        "precision": round(s_precision, 4), "recall": round(s_recall, 4), "f1": round(s_f1, 4),
        "note": "Real audit practice scopes round-dollar JE testing to non-standard/manual entries -- "
                "restricting the same rule to the Manual-Adjusting population removes the recurring-entry noise.",
    },
    "precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4),
    "flaggedSample": flagged.sort_values(["entry_id"]).head(60)[
        ["entry_id", "line_id", "date", "account_code", "account_name", "amount",
         "preparer", "entry_source", "description", "is_injected"]].to_dict(orient="records"),
}

with open("output/round_dollar_detection_results.json", "w") as f:
    json.dump(results, f, indent=2, default=str)

print("=== Round-Dollar-Amount Bias Detection (exact multiples of $1,000) ===")
print(f"  Manual-Adjusting round-dollar rate: {manual_rate * 100:.2f}% ({int(manual['is_round_1000'].sum())} of {len(manual)})")
print(f"  Rest-of-population round-dollar rate: {rest_rate * 100:.2f}% ({int(rest['is_round_1000'].sum())} of {len(rest)})")
print(f"  Lift: {lift:.1f}x higher rate in Manual-Adjusting entries")
print(f"  [Naive, whole population] Confusion matrix: TP={tp} FP={fp} FN={fn} TN={tn}")
print(f"    Precision: {precision * 100:.2f}%   Recall: {recall * 100:.2f}%   F1: {f1:.4f}")
print(f"  [Scoped to Manual-Adjusting, real audit practice] Confusion matrix: TP={s_tp} FP={s_fp} FN={s_fn} TN={s_tn}")
print(f"    Precision: {s_precision * 100:.2f}%   Recall: {s_recall * 100:.2f}%   F1: {s_f1:.4f}")
print("Saved output/round_dollar_detection_results.json")
