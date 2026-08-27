"""Computes a standard ratio-analysis suite directly from the real financial
statements built in financial_statements.py: liquidity (current ratio, quick
ratio), profitability (gross margin, net margin), efficiency (asset
turnover), and leverage (debt-to-equity)."""
import json

with open("output/financial_statements_results.json") as f:
    fs = json.load(f)

inc = fs["incomeStatement"]
bs = fs["balanceSheet"]

current_assets = bs["assets"]["totalCurrentAssets"]
current_liabilities = bs["liabilities"]["totalCurrentLiabilities"]
inventory = bs["assets"]["inventory"]
total_assets = bs["assets"]["totalAssets"]
total_liabilities = bs["liabilities"]["totalLiabilities"]
total_equity = bs["equity"]["totalEquity"]
revenue = inc["totalRevenue"]
gross_profit = inc["grossProfit"]
net_income = inc["netIncome"]

current_ratio = round(current_assets / current_liabilities, 2)
quick_ratio = round((current_assets - inventory) / current_liabilities, 2)
gross_margin = round(gross_profit / revenue * 100, 2)
net_margin = round(net_income / revenue * 100, 2)
asset_turnover = round(revenue / total_assets, 2)
debt_to_equity = round(total_liabilities / total_equity, 2)

results = {
    "currentRatio": current_ratio, "quickRatio": quick_ratio,
    "grossMarginPct": gross_margin, "netMarginPct": net_margin,
    "assetTurnover": asset_turnover, "debtToEquity": debt_to_equity,
    "inputs": {
        "currentAssets": current_assets, "currentLiabilities": current_liabilities,
        "inventory": inventory, "totalAssets": total_assets, "totalLiabilities": total_liabilities,
        "totalEquity": total_equity, "revenue": revenue, "grossProfit": gross_profit, "netIncome": net_income,
    },
}

with open("output/ratio_analysis_results.json", "w") as f:
    json.dump(results, f, indent=2, default=str)

print("=== Ratio Analysis (from real FY2025 financial statements) ===")
print(f"  Current ratio:    {current_ratio}   (current assets ${current_assets:,.2f} / current liabilities ${current_liabilities:,.2f})")
print(f"  Quick ratio:      {quick_ratio}   ((current assets - inventory) / current liabilities)")
print(f"  Gross margin:     {gross_margin}%")
print(f"  Net margin:       {net_margin}%")
print(f"  Asset turnover:   {asset_turnover}x   (revenue ${revenue:,.2f} / total assets ${total_assets:,.2f})")
print(f"  Debt-to-equity:   {debt_to_equity}   (total liabilities ${total_liabilities:,.2f} / total equity ${total_equity:,.2f})")
print("Saved output/ratio_analysis_results.json")
