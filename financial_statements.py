"""Builds the Income Statement and Balance Sheet DIRECTLY from T-account
roll-ups of the actual posted journal entries (sum debits/credits per
account for FY2025, sign each per its normal balance) -- not hand-entered
numbers. Verifies Assets = Liabilities + Equity (with Retained Earnings
rolled forward by FY2025 net income) and produces common-size statements."""
import json

import pandas as pd

je = pd.read_csv("data/journal_entries.csv", dtype={"account_code": str})
coa = pd.read_csv("data/chart_of_accounts.csv", dtype={"account_code": str})

by_acct = je.groupby("account_code", as_index=False)[["debit", "credit"]].sum()
by_acct = by_acct.merge(coa, on="account_code", how="right").fillna({"debit": 0, "credit": 0})
by_acct["balance"] = by_acct.apply(
    lambda r: round(r["debit"] - r["credit"], 2) if r["normal_balance"] == "Debit"
    else round(r["credit"] - r["debit"], 2), axis=1)


def bal(code):
    row = by_acct.loc[by_acct["account_code"] == code, "balance"]
    return float(row.iloc[0]) if len(row) else 0.0


# ---- Income Statement -----------------------------------------------------
product_rev, service_rev = bal("4000"), bal("4100")
revenue = round(product_rev + service_rev, 2)
cogs = bal("5000")
gross_profit = round(revenue - cogs, 2)

opex_lines = {
    "Payroll Expense - Sales": bal("6000"), "Payroll Expense - Engineering": bal("6010"),
    "Payroll Expense - G&A": bal("6020"), "Payroll Expense - IT": bal("6030"),
    "Rent Expense": bal("6100"), "Utilities Expense": bal("6200"),
    "Depreciation Expense": bal("6300"), "Insurance Expense": bal("6400"),
    "Marketing Expense": bal("6500"), "R&D Expense": bal("6600"),
    "Office Supplies Expense": bal("6700"),
}
total_opex = round(sum(opex_lines.values()), 2)
operating_income = round(gross_profit - total_opex, 2)
interest_expense = bal("6800")
income_tax_expense = bal("6900")
net_income = round(operating_income - interest_expense - income_tax_expense, 2)

income_statement = {
    "productRevenue": product_rev, "serviceRevenue": service_rev, "totalRevenue": revenue,
    "costOfGoodsSold": cogs, "grossProfit": gross_profit, "grossMarginPct": round(gross_profit / revenue * 100, 2),
    "opexLines": {k: round(v, 2) for k, v in opex_lines.items()}, "totalOpex": total_opex,
    "operatingIncome": operating_income, "operatingMarginPct": round(operating_income / revenue * 100, 2),
    "interestExpense": interest_expense, "incomeTaxExpense": income_tax_expense,
    "netIncome": net_income, "netMarginPct": round(net_income / revenue * 100, 2),
    "commonSize": {
        "costOfGoodsSoldPctOfRevenue": round(cogs / revenue * 100, 2),
        "grossProfitPctOfRevenue": round(gross_profit / revenue * 100, 2),
        "totalOpexPctOfRevenue": round(total_opex / revenue * 100, 2),
        "operatingIncomePctOfRevenue": round(operating_income / revenue * 100, 2),
        "netIncomePctOfRevenue": round(net_income / revenue * 100, 2),
        **{f"{k}PctOfRevenue": round(v / revenue * 100, 2) for k, v in opex_lines.items()},
    },
}

# ---- Balance Sheet ----------------------------------------------------------
cash, ar, inv = bal("1000"), bal("1100"), bal("1200")
ppd_ins, ppd_rent = bal("1300"), bal("1310")
equip, bldg, acc_dep = bal("1500"), bal("1510"), bal("1590")

current_assets = round(cash + ar + inv + ppd_ins + ppd_rent, 2)
net_ppe = round(equip + bldg - acc_dep, 2)
total_assets = round(current_assets + net_ppe, 2)

ap, accr_payroll, accr_util, accr_int = bal("2000"), bal("2100"), bal("2110"), bal("2120")
deferred_rev, income_tax_payable = bal("2200"), bal("2300")
notes_payable = bal("2400")

current_liabilities = round(ap + accr_payroll + accr_util + accr_int + deferred_rev + income_tax_payable, 2)
total_liabilities = round(current_liabilities + notes_payable, 2)

common_stock = bal("3000")
retained_earnings_opening = bal("3100")
retained_earnings_ending = round(retained_earnings_opening + net_income, 2)
total_equity = round(common_stock + retained_earnings_ending, 2)

total_liab_and_equity = round(total_liabilities + total_equity, 2)
balances = abs(total_assets - total_liab_and_equity) < 0.01

balance_sheet = {
    "assets": {
        "cash": cash, "accountsReceivable": ar, "inventory": inv,
        "prepaidInsurance": ppd_ins, "prepaidRent": ppd_rent, "totalCurrentAssets": current_assets,
        "equipment": equip, "buildings": bldg, "accumulatedDepreciation": acc_dep,
        "netPPE": net_ppe, "totalAssets": total_assets,
    },
    "liabilities": {
        "accountsPayable": ap, "accruedPayroll": accr_payroll, "accruedUtilities": accr_util,
        "accruedInterestPayable": accr_int, "deferredRevenue": deferred_rev,
        "incomeTaxPayable": income_tax_payable, "totalCurrentLiabilities": current_liabilities,
        "notesPayable": notes_payable, "totalLiabilities": total_liabilities,
    },
    "equity": {
        "commonStock": common_stock, "retainedEarningsOpening": retained_earnings_opening,
        "netIncome": net_income, "retainedEarningsEnding": retained_earnings_ending,
        "totalEquity": total_equity,
    },
    "totalLiabilitiesAndEquity": total_liab_and_equity,
    "balances": bool(balances),
    "commonSize": {
        "cashPctOfAssets": round(cash / total_assets * 100, 2),
        "arPctOfAssets": round(ar / total_assets * 100, 2),
        "inventoryPctOfAssets": round(inv / total_assets * 100, 2),
        "netPPEPctOfAssets": round(net_ppe / total_assets * 100, 2),
        "totalLiabilitiesPctOfAssets": round(total_liabilities / total_assets * 100, 2),
        "totalEquityPctOfAssets": round(total_equity / total_assets * 100, 2),
    },
}

results = {"incomeStatement": income_statement, "balanceSheet": balance_sheet}
with open("output/financial_statements_results.json", "w") as f:
    json.dump(results, f, indent=2, default=str)

print("=== Income Statement (FY2025, built from T-account roll-ups) ===")
print(f"  Revenue: ${revenue:,.2f}   COGS: ${cogs:,.2f}   Gross Profit: ${gross_profit:,.2f} ({income_statement['grossMarginPct']}%)")
print(f"  Total Opex: ${total_opex:,.2f}   Operating Income: ${operating_income:,.2f}")
print(f"  Interest Expense: ${interest_expense:,.2f}   Income Tax Expense: ${income_tax_expense:,.2f}")
print(f"  Net Income: ${net_income:,.2f} ({income_statement['netMarginPct']}% net margin)")
print()
print("=== Balance Sheet (as of 2025-12-31) ===")
print(f"  Total Assets: ${total_assets:,.2f}")
print(f"  Total Liabilities: ${total_liabilities:,.2f}   Total Equity: ${total_equity:,.2f}")
print(f"  Total Liabilities + Equity: ${total_liab_and_equity:,.2f}")
print(f"  Assets = Liabilities + Equity: {balances}")
print("Saved output/financial_statements_results.json")
