"""Duplicate-entry detection: flags any journal-entry line whose
(account_code, amount, date) combination appears more than once anywhere in
the full year of data -- a real, generic detection rule that does NOT read
the injection ground truth to decide what counts as a match. Scored at the
duplicate-GROUP level (not per-row) against the actual injected ground truth
recorded at generation time (data/injected_anomalies_ground_truth.csv),
mirroring how real JE-testing tools (e.g. ACL/CaseWare IDEA duplicate tests)
present results as flagged groups, since a legitimate original transaction
and its accidental re-posting share one (account, amount, date) key."""
import json

import pandas as pd

je = pd.read_csv("data/journal_entries.csv", dtype={"account_code": str})
gt = pd.read_csv("data/injected_anomalies_ground_truth.csv")
gt_dupes = gt[gt["anomaly_type"] == "duplicate"].copy()

je["amount"] = je["debit"].where(je["debit"] > 0, je["credit"])
je["group_key"] = je["account_code"] + "|" + je["amount"].round(2).astype(str) + "|" + je["date"]

group_counts = je.groupby("group_key").size()
flagged_groups = set(group_counts[group_counts > 1].index)

injected_groups = set(gt_dupes["group_key"].unique())
all_groups = set(je["group_key"].unique())

tp_groups = flagged_groups & injected_groups
fp_groups = flagged_groups - injected_groups
fn_groups = injected_groups - flagged_groups
tn_groups = all_groups - flagged_groups - injected_groups

tp, fp, fn, tn = len(tp_groups), len(fp_groups), len(fn_groups), len(tn_groups)
precision = tp / (tp + fp) if (tp + fp) else 0.0
recall = tp / (tp + fn) if (tp + fn) else 0.0
f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0

flagged_rows = je[je["group_key"].isin(flagged_groups)].copy()
flagged_rows["is_injected_duplicate"] = flagged_rows["group_key"].isin(injected_groups)

results = {
    "totalGroups": len(all_groups),
    "injectedDuplicateGroups": len(injected_groups),
    "flaggedGroups": len(flagged_groups),
    "confusionMatrix": {"truePositives": tp, "falsePositives": fp, "falseNegatives": fn, "trueNegatives": tn},
    "precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4),
    "falsePositiveGroupKeys": sorted(fp_groups),
    "falseNegativeGroupKeys": sorted(fn_groups),
    "flaggedRowCount": int(len(flagged_rows)),
    "flaggedSample": flagged_rows.sort_values("group_key").head(60)[
        ["entry_id", "line_id", "date", "account_code", "account_name", "amount",
         "preparer", "description", "is_injected_duplicate"]].to_dict(orient="records"),
}

with open("output/duplicate_detection_results.json", "w") as f:
    json.dump(results, f, indent=2, default=str)

print("=== Duplicate-Entry Detection (account/amount/date match) ===")
print(f"  Total distinct (account, amount, date) groups: {len(all_groups)}")
print(f"  Injected duplicate groups (ground truth): {len(injected_groups)}")
print(f"  Flagged groups (count > 1): {len(flagged_groups)}")
print(f"  Confusion matrix: TP={tp} FP={fp} FN={fn} TN={tn}")
print(f"  Precision: {precision * 100:.2f}%   Recall: {recall * 100:.2f}%   F1: {f1:.4f}")
if fp_groups:
    print(f"  {fp} false-positive group(s) -- natural coincidental (account,amount,date) collisions not from injection")
if fn_groups:
    print(f"  {fn} false-negative group(s) -- injected duplicate not flagged")
print("Saved output/duplicate_detection_results.json")
