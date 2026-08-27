"""Trial balance reconciliation: proves total debits = total credits across
the full FY2025 general ledger (the basic integrity check every close
process runs), and builds a full account-by-account trial balance with each
account's ending balance signed per its normal balance."""
import json

import pandas as pd

je = pd.read_csv("data/journal_entries.csv", dtype={"account_code": str})
coa = pd.read_csv("data/chart_of_accounts.csv", dtype={"account_code": str})

total_debits = round(je["debit"].sum(), 2)
total_credits = round(je["credit"].sum(), 2)
diff = round(total_debits - total_credits, 2)
balanced = abs(diff) < 0.01

by_acct = je.groupby(["account_code"], as_index=False)[["debit", "credit"]].sum()
by_acct = by_acct.merge(coa, on="account_code", how="left")
by_acct["ending_balance"] = by_acct.apply(
    lambda r: round(r["debit"] - r["credit"], 2) if r["normal_balance"] == "Debit"
    else round(r["credit"] - r["debit"], 2), axis=1)
by_acct = by_acct.sort_values("account_code")

results = {
    "totalDebits": total_debits,
    "totalCredits": total_credits,
    "difference": diff,
    "balanced": bool(balanced),
    "entryCount": int(je["entry_id"].nunique()),
    "lineCount": int(len(je)),
    "byAccount": by_acct[["account_code", "account_name", "account_type", "normal_balance",
                          "debit", "credit", "ending_balance"]].round(2).to_dict(orient="records"),
}

with open("output/trial_balance_results.json", "w") as f:
    json.dump(results, f, indent=2, default=str)

by_acct.to_csv("output/trial_balance.csv", index=False)

print("=== Trial Balance Reconciliation (FY2025) ===")
print(f"  Total debits:  ${total_debits:,.2f}")
print(f"  Total credits: ${total_credits:,.2f}")
print(f"  Difference:    ${diff:,.4f}")
print(f"  Balanced: {balanced}")
print(f"  {results['entryCount']} journal entry headers, {results['lineCount']} lines, {len(by_acct)} accounts")
print("Saved output/trial_balance_results.json, output/trial_balance.csv")
