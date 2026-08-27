"""Builds the GL Close Analytics Excel workbook from the real output CSVs/
JSON produced by the other scripts -- chart of accounts, trial balance,
income statement, balance sheet, ratio analysis, Benford's Law (with a
native bar chart), duplicate/round-dollar/unusual-timing detection (with
conditional formatting), accrual & deferred-revenue roll-forwards (with a
native chart), and a close checklist. Follows the same openpyxl conventions
used elsewhere in this portfolio (see dsd-category-analytics/build_workbook.py)."""
import json

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

GOLD = "B8952E"
DARK = "111111"
RED_FILL = PatternFill("solid", fgColor="FFC7CE")
GREEN_FILL = PatternFill("solid", fgColor="C6EFCE")
HEADER_FILL = PatternFill("solid", fgColor=GOLD)
HEADER_FONT = Font(bold=True, color="FFFFFF")


def load(name):
    with open(f"output/{name}") as f:
        return json.load(f)


def write_df(ws, df, start_row=1):
    for j, col in enumerate(df.columns, start=1):
        cell = ws.cell(row=start_row, column=j, value=col)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center")
    for i, row in enumerate(df.itertuples(index=False), start=start_row + 1):
        for j, val in enumerate(row, start=1):
            ws.cell(row=i, column=j, value=val)
    for j, col in enumerate(df.columns, start=1):
        width = max(12, min(40, int(df[col].astype(str).str.len().max() or 10) + 2, len(col) + 4))
        ws.column_dimensions[get_column_letter(j)].width = width
    return start_row + len(df) + 1


wb = Workbook()

# ---- Tab 1: Chart of Accounts --------------------------------------------
ws1 = wb.active
ws1.title = "Chart of Accounts"
coa = pd.read_csv("data/chart_of_accounts.csv")
ws1["A1"] = "General Ledger Close & Journal Entry Analytics — Chart of Accounts (Synthetic FY2025 Data)"
ws1["A1"].font = Font(bold=True, size=13, color=DARK)
write_df(ws1, coa, start_row=3)

# ---- Tab 2: Trial Balance -------------------------------------------------
ws2 = wb.create_sheet("Trial Balance")
tb = load("trial_balance_results.json")
tb_df = pd.DataFrame(tb["byAccount"])
ws2["A1"] = "Trial Balance — FY2025"
ws2["A1"].font = Font(bold=True, size=13, color=DARK)
ws2["A2"] = f"Total Debits: ${tb['totalDebits']:,.2f}   Total Credits: ${tb['totalCredits']:,.2f}   Balanced: {tb['balanced']}"
end_row = write_df(ws2, tb_df, start_row=4)

# ---- Tab 3: Income Statement ----------------------------------------------
ws3 = wb.create_sheet("Income Statement")
fs = load("financial_statements_results.json")
inc = fs["incomeStatement"]
ws3["A1"] = "Income Statement — FY2025 (built from T-account roll-ups)"
ws3["A1"].font = Font(bold=True, size=13, color=DARK)
rows = [
    ("Product Revenue", inc["productRevenue"]), ("Service Revenue", inc["serviceRevenue"]),
    ("Total Revenue", inc["totalRevenue"]), ("Cost of Goods Sold", -inc["costOfGoodsSold"]),
    ("Gross Profit", inc["grossProfit"]), ("Gross Margin %", inc["grossMarginPct"]),
]
for k, v in inc["opexLines"].items():
    rows.append((k, -v))
rows += [
    ("Total Operating Expenses", -inc["totalOpex"]), ("Operating Income", inc["operatingIncome"]),
    ("Interest Expense", -inc["interestExpense"]), ("Income Tax Expense", -inc["incomeTaxExpense"]),
    ("Net Income", inc["netIncome"]), ("Net Margin %", inc["netMarginPct"]),
]
is_df = pd.DataFrame(rows, columns=["Line Item", "Amount"])
end3 = write_df(ws3, is_df, start_row=3)

# ---- Tab 4: Balance Sheet --------------------------------------------------
ws4 = wb.create_sheet("Balance Sheet")
bs = fs["balanceSheet"]
ws4["A1"] = "Balance Sheet — as of 2025-12-31 (built from T-account roll-ups)"
ws4["A1"].font = Font(bold=True, size=13, color=DARK)
bs_rows = [("ASSETS", "")]
for k, v in bs["assets"].items():
    bs_rows.append((k, v))
bs_rows.append(("LIABILITIES", ""))
for k, v in bs["liabilities"].items():
    bs_rows.append((k, v))
bs_rows.append(("EQUITY", ""))
for k, v in bs["equity"].items():
    bs_rows.append((k, v))
bs_rows.append(("Total Liabilities + Equity", bs["totalLiabilitiesAndEquity"]))
bs_rows.append(("Balances (Assets = Liabilities + Equity)", bs["balances"]))
bs_df = pd.DataFrame(bs_rows, columns=["Line Item", "Amount"])
write_df(ws4, bs_df, start_row=3)

# ---- Tab 5: Ratio Analysis --------------------------------------------------
ws5 = wb.create_sheet("Ratio Analysis")
ratios = load("ratio_analysis_results.json")
ws5["A1"] = "Ratio Analysis — computed from the real FY2025 financial statements above"
ws5["A1"].font = Font(bold=True, size=13, color=DARK)
ratio_rows = [
    ("Current Ratio (liquidity)", ratios["currentRatio"]),
    ("Quick Ratio (liquidity)", ratios["quickRatio"]),
    ("Gross Margin % (profitability)", ratios["grossMarginPct"]),
    ("Net Margin % (profitability)", ratios["netMarginPct"]),
    ("Asset Turnover (efficiency)", ratios["assetTurnover"]),
    ("Debt-to-Equity (leverage)", ratios["debtToEquity"]),
]
ratio_df = pd.DataFrame(ratio_rows, columns=["Ratio", "Value"])
write_df(ws5, ratio_df, start_row=3)

# ---- Tab 6: Benford's Law Analysis ------------------------------------------
ws6 = wb.create_sheet("Benford's Law")
benford = load("benford_results.json")
ws6["A1"] = "Benford's Law — Leading-Digit Analysis (Chi-Square & Nigrini's MAD)"
ws6["A1"].font = Font(bold=True, size=13, color=DARK)
b_rows = []
for d in range(1, 10):
    b_rows.append({
        "Digit": d,
        "Full Population %": benford["fullPopulation"]["observedProportions"][str(d)] * 100,
        "Manual-Adjusting Subset %": benford["manualAdjustingSubset"]["observedProportions"][str(d)] * 100,
        "Theoretical Benford %": benford["fullPopulation"]["expectedProportions"][str(d)] * 100,
    })
b_df = pd.DataFrame(b_rows)
end6 = write_df(ws6, b_df, start_row=3)
ws6[f"A{end6 + 1}"] = (f"Full population: Chi-sq={benford['fullPopulation']['chiSquare']}, "
                        f"MAD={benford['fullPopulation']['mad']} ({benford['fullPopulation']['conformity']})")
ws6[f"A{end6 + 2}"] = (f"Manual-Adjusting subset: Chi-sq={benford['manualAdjustingSubset']['chiSquare']}, "
                        f"MAD={benford['manualAdjustingSubset']['mad']} ({benford['manualAdjustingSubset']['conformity']})")

chart = BarChart()
chart.title = "Leading-Digit Distribution vs. Theoretical Benford"
chart.y_axis.title = "% of entries"
chart.x_axis.title = "Leading digit"
data = Reference(ws6, min_col=2, max_col=4, min_row=3, max_row=3 + len(b_df))
cats = Reference(ws6, min_col=1, min_row=4, max_row=3 + len(b_df))
chart.add_data(data, titles_from_data=True)
chart.set_categories(cats)
chart.width, chart.height = 20, 11
ws6.add_chart(chart, f"A{end6 + 4}")

# ---- Tab 7: Duplicate Detection ---------------------------------------------
ws7 = wb.create_sheet("Duplicate Detection")
dup = load("duplicate_detection_results.json")
ws7["A1"] = (f"Duplicate-Entry Detection — Precision {dup['precision'] * 100:.2f}%, "
             f"Recall {dup['recall'] * 100:.2f}% vs. injected ground truth")
ws7["A1"].font = Font(bold=True, size=13, color=DARK)
dup_df = pd.DataFrame(dup["flaggedSample"])
end7 = write_df(ws7, dup_df, start_row=3)
if "is_injected_duplicate" in dup_df.columns:
    col = dup_df.columns.get_loc("is_injected_duplicate") + 1
    letter = get_column_letter(col)
    ws7.conditional_formatting.add(f"{letter}4:{letter}{end7 - 1}",
                                    CellIsRule(operator="equal", formula=["TRUE"], fill=GREEN_FILL))

# ---- Tab 8: Round-Dollar Detection -------------------------------------------
ws8 = wb.create_sheet("Round-Dollar Detection")
rd = load("round_dollar_detection_results.json")
ws8["A1"] = (f"Round-Dollar Bias — Manual-Adjusting rate {rd['manualAdjustingRoundDollarRate'] * 100:.2f}% vs. "
             f"rest-of-population {rd['restOfPopulationRoundDollarRate'] * 100:.2f}% ({rd['lift']}x lift)")
ws8["A1"].font = Font(bold=True, size=13, color=DARK)
rd_df = pd.DataFrame(rd["flaggedSample"])
end8 = write_df(ws8, rd_df, start_row=3)
if "is_injected" in rd_df.columns:
    col = rd_df.columns.get_loc("is_injected") + 1
    letter = get_column_letter(col)
    ws8.conditional_formatting.add(f"{letter}4:{letter}{end8 - 1}",
                                    CellIsRule(operator="equal", formula=["TRUE"], fill=GREEN_FILL))

# ---- Tab 9: Unusual-Timing Detection ------------------------------------------
ws9 = wb.create_sheet("Unusual-Timing Detection")
timing = load("unusual_timing_detection_results.json")
ws9["A1"] = (f"Unusual-Timing Detection — scoped precision {timing['scopedToManualAdjusting']['precision'] * 100:.2f}%, "
             f"recall {timing['scopedToManualAdjusting']['recall'] * 100:.2f}%")
ws9["A1"].font = Font(bold=True, size=13, color=DARK)
t_df = pd.DataFrame(timing["flaggedSample"])
end9 = write_df(ws9, t_df, start_row=3)
if "is_injected" in t_df.columns:
    col = t_df.columns.get_loc("is_injected") + 1
    letter = get_column_letter(col)
    ws9.conditional_formatting.add(f"{letter}4:{letter}{end9 - 1}",
                                    CellIsRule(operator="equal", formula=["TRUE"], fill=GREEN_FILL))

# ---- Tab 10: Accrual & Deferred-Revenue Roll-Forwards --------------------------
ws10 = wb.create_sheet("Accrual Roll-Forwards")
accr = load("accrual_schedules_results.json")
ws10["A1"] = f"Accrual & Deferred-Revenue Roll-Forwards — all schedules reconcile to GL: {accr['allSchedulesFullyReconciled']}"
ws10["A1"].font = Font(bold=True, size=13, color=DARK)
row_cursor = 3
chart_anchor = None
for name, sched in accr["schedules"].items():
    ws10.cell(row=row_cursor, column=1, value=f"{name} ({sched['accountCode']})").font = Font(bold=True, size=12)
    row_cursor += 1
    sched_df = pd.DataFrame(sched["rows"])
    start = row_cursor
    row_cursor = write_df(ws10, sched_df, start_row=row_cursor) + 2
    if name == "Deferred Revenue":
        line = LineChart()
        line.title = "Deferred Revenue Roll-Forward"
        line.y_axis.title = "$"
        data = Reference(ws10, min_col=2, max_col=5, min_row=start, max_row=start + len(sched_df))
        cats = Reference(ws10, min_col=1, min_row=start + 1, max_row=start + len(sched_df))
        line.add_data(data, titles_from_data=True)
        line.set_categories(cats)
        line.width, line.height = 20, 10
        chart_anchor = f"G{start}"
if chart_anchor:
    ws10.add_chart(line, chart_anchor)

# ---- Tab 11: Close Checklist -------------------------------------------------
ws11 = wb.create_sheet("Close Checklist")
close = load("close_metrics_results.json")
ws11["A1"] = f"Close Checklist — {close['closeChecklistCompletionPct']}% complete"
ws11["A1"].font = Font(bold=True, size=13, color=DARK)
cl_df = pd.DataFrame(close["closeChecklist"])
end11 = write_df(ws11, cl_df, start_row=3)
col = cl_df.columns.get_loc("complete") + 1
letter = get_column_letter(col)
ws11.conditional_formatting.add(f"{letter}4:{letter}{end11 - 1}",
                                 CellIsRule(operator="equal", formula=["TRUE"], fill=GREEN_FILL))
ws11.conditional_formatting.add(f"{letter}4:{letter}{end11 - 1}",
                                 CellIsRule(operator="equal", formula=["FALSE"], fill=RED_FILL))

metrics_start = end11 + 2
ws11.cell(row=metrics_start, column=1, value="Close-process operational metrics").font = Font(bold=True, size=12)
metric_rows = [
    ("Total journal entries", close["totalEntries"]),
    ("Reversal entries (%)", f"{close['reversalEntries']} ({close['pctReversalEntries']}%)"),
    ("Manual-adjusting entries (%)", f"{close['manualAdjustingEntries']} ({close['pctManualAdjustingEntries']}%)"),
    ("Accounts touched by a manual entry", f"{close['accountsWithAtLeastOneManualEntry']} of {close['totalAccounts']} ({close['pctAccountsTouchedByManualEntry']}%)"),
]
metric_df = pd.DataFrame(metric_rows, columns=["Metric", "Value"])
write_df(ws11, metric_df, start_row=metrics_start + 1)

wb.save("output/GL_Close_Analytics_Workbook.xlsx")
print("Saved output/GL_Close_Analytics_Workbook.xlsx")
