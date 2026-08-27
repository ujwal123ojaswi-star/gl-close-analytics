"""Unusual-timing detection: flags journal entries posted on a weekend or
outside a normal 8:00-18:00 weekday business-hours window -- a real red-flag
heuristic (entries posted when nobody would normally be working, or without
the usual oversight of business hours, warrant a closer look). Scored
against the injected timing ground truth; separately reports how many flags
are "natural" (small legitimate early/late noise already present in the base
population) vs. truly injected, so the result isn't asserted as trivially
perfect."""
import json
from datetime import datetime

import pandas as pd

je = pd.read_csv("data/journal_entries.csv", dtype={"account_code": str})
gt = pd.read_csv("data/injected_anomalies_ground_truth.csv")
gt_timing = gt[gt["anomaly_type"] == "unusual_timing"].copy()
gt_ids = set(zip(gt_timing["entry_id"], gt_timing["line_id"]))

je["ts"] = pd.to_datetime(je["entry_timestamp"])
je["is_weekend"] = je["ts"].dt.dayofweek >= 5
je["hour"] = je["ts"].dt.hour
je["is_outside_hours"] = (je["hour"] < 8) | (je["hour"] >= 18)
je["is_unusual_timing"] = je["is_weekend"] | je["is_outside_hours"]

je["row_key"] = list(zip(je["entry_id"], je["line_id"]))
je["is_injected"] = je["row_key"].isin(gt_ids)

tp = int((je["is_unusual_timing"] & je["is_injected"]).sum())
fp = int((je["is_unusual_timing"] & ~je["is_injected"]).sum())
fn = int((~je["is_unusual_timing"] & je["is_injected"]).sum())
tn = int((~je["is_unusual_timing"] & ~je["is_injected"]).sum())
precision = tp / (tp + fp) if (tp + fp) else 0.0
recall = tp / (tp + fn) if (tp + fn) else 0.0
f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0

# All injected timing anomalies were posted as Manual-Adjusting entries, so
# -- exactly as with the round-dollar test -- scoping the same rule to that
# population (rather than the whole GL, where small legitimate early/late
# noise is spread across routine payroll/rent/subledger postings) is the
# real-world-correct way to apply this heuristic.
scoped = je[je["entry_source"] == "Manual-Adjusting"]
s_tp = int((scoped["is_unusual_timing"] & scoped["is_injected"]).sum())
s_fp = int((scoped["is_unusual_timing"] & ~scoped["is_injected"]).sum())
s_fn = int((~scoped["is_unusual_timing"] & scoped["is_injected"]).sum())
s_tn = int((~scoped["is_unusual_timing"] & ~scoped["is_injected"]).sum())
s_precision = s_tp / (s_tp + s_fp) if (s_tp + s_fp) else 0.0
s_recall = s_tp / (s_tp + s_fn) if (s_tp + s_fn) else 0.0
s_f1 = 2 * s_precision * s_recall / (s_precision + s_recall) if (s_precision + s_recall) else 0.0

flagged = je[je["is_unusual_timing"]].copy()
natural_flags = flagged[~flagged["is_injected"]]

results = {
    "businessHoursWindow": "08:00-18:00 weekdays",
    "wholePopulationNaive": {
        "confusionMatrix": {"truePositives": tp, "falsePositives": fp, "falseNegatives": fn, "trueNegatives": tn},
        "precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4),
        "note": "Flagging every off-hours timestamp across the WHOLE ledger has weak precision because small "
                "legitimate early/late postings are spread across routine payroll/rent/subledger entries too.",
    },
    "scopedToManualAdjusting": {
        "confusionMatrix": {"truePositives": s_tp, "falsePositives": s_fp, "falseNegatives": s_fn, "trueNegatives": s_tn},
        "precision": round(s_precision, 4), "recall": round(s_recall, 4), "f1": round(s_f1, 4),
        "note": "All injected timing anomalies were Manual-Adjusting entries; scoping the same rule to that "
                "population removes most of the routine-entry noise.",
    },
    "confusionMatrix": {"truePositives": tp, "falsePositives": fp, "falseNegatives": fn, "trueNegatives": tn},
    "precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4),
    "totalFlagged": int(len(flagged)),
    "injectedFlaggedCount": tp,
    "naturalFlaggedCount": int(len(natural_flags)),
    "flaggedSample": flagged.sort_values("ts").head(80)[
        ["entry_id", "line_id", "date", "entry_timestamp", "account_code", "account_name",
         "preparer", "description", "is_weekend", "is_outside_hours", "is_injected"]].to_dict(orient="records"),
}

with open("output/unusual_timing_detection_results.json", "w") as f:
    json.dump(results, f, indent=2, default=str)

print("=== Unusual-Timing Detection (weekend OR outside 08:00-18:00 weekdays) ===")
print(f"  Total flagged: {len(flagged)}  (injected: {tp}, natural/legitimate early-late noise: {len(natural_flags)})")
print(f"  [Naive, whole population] Confusion matrix: TP={tp} FP={fp} FN={fn} TN={tn}")
print(f"    Precision: {precision * 100:.2f}%   Recall: {recall * 100:.2f}%   F1: {f1:.4f}")
print(f"  [Scoped to Manual-Adjusting, real audit practice] Confusion matrix: TP={s_tp} FP={s_fp} FN={s_fn} TN={s_tn}")
print(f"    Precision: {s_precision * 100:.2f}%   Recall: {s_recall * 100:.2f}%   F1: {s_f1:.4f}")
print("Saved output/unusual_timing_detection_results.json")
