"""
Generates a synthetic but realistic general ledger for FY2025 (2025-01-01 to
2025-12-31): a chart of accounts, thousands of line-level journal entries
(recurring monthly entries, subledger-driven daily entries, one-off entries,
accruals and reversals), and three kinds of deliberately seeded anomalies
with ground truth recorded at injection time (not reverse-engineered from a
detector later) -- the same "inject known issues, then verify detection
against ground truth" discipline used elsewhere in this portfolio, e.g.
C:/Users/Dell/Documents/custodian-reconciliation-analytics/data/generate_data.py.

No real company's general ledger is involved -- this is synthetic data for a
self-directed project applying real audit/accounting techniques.

Outputs:
  data/chart_of_accounts.csv
  data/journal_entries.csv                     (line-level, one row per debit/credit leg)
  data/injected_anomalies_ground_truth.csv     (written from the same arrays that decided
                                                 what got injected -- not derived from output)
"""
import random
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
random.seed(42)

FY_START = date(2025, 1, 1)
FY_END = date(2025, 12, 31)

# --------------------------------------------------------------------------
# Chart of accounts
# --------------------------------------------------------------------------
COA_ROWS = [
    # code, name, type, normal_balance, statement, is_current, department
    ("1000", "Cash", "Asset", "Debit", "BS", True, None),
    ("1100", "Accounts Receivable", "Asset", "Debit", "BS", True, None),
    ("1200", "Inventory", "Asset", "Debit", "BS", True, None),
    ("1300", "Prepaid Insurance", "Asset", "Debit", "BS", True, None),
    ("1310", "Prepaid Rent", "Asset", "Debit", "BS", True, None),
    ("1500", "Equipment", "Asset", "Debit", "BS", False, None),
    ("1510", "Buildings", "Asset", "Debit", "BS", False, None),
    ("1590", "Accumulated Depreciation", "Asset", "Credit", "BS", False, None),
    ("2000", "Accounts Payable", "Liability", "Credit", "BS", True, None),
    ("2100", "Accrued Payroll", "Liability", "Credit", "BS", True, None),
    ("2110", "Accrued Utilities", "Liability", "Credit", "BS", True, None),
    ("2120", "Accrued Interest Payable", "Liability", "Credit", "BS", True, None),
    ("2200", "Deferred Revenue", "Liability", "Credit", "BS", True, None),
    ("2300", "Income Tax Payable", "Liability", "Credit", "BS", True, None),
    ("2400", "Notes Payable", "Liability", "Credit", "BS", False, None),
    ("3000", "Common Stock", "Equity", "Credit", "BS", False, None),
    ("3100", "Retained Earnings", "Equity", "Credit", "BS", False, None),
    ("4000", "Product Revenue", "Revenue", "Credit", "IS", False, None),
    ("4100", "Service Revenue", "Revenue", "Credit", "IS", False, None),
    ("5000", "Cost of Goods Sold", "Expense", "Debit", "IS", False, None),
    ("6000", "Payroll Expense - Sales", "Expense", "Debit", "IS", False, "Sales"),
    ("6010", "Payroll Expense - Engineering", "Expense", "Debit", "IS", False, "Engineering"),
    ("6020", "Payroll Expense - G&A", "Expense", "Debit", "IS", False, "G&A"),
    ("6030", "Payroll Expense - IT", "Expense", "Debit", "IS", False, "IT"),
    ("6100", "Rent Expense", "Expense", "Debit", "IS", False, "Facilities"),
    ("6200", "Utilities Expense", "Expense", "Debit", "IS", False, "Facilities"),
    ("6300", "Depreciation Expense", "Expense", "Debit", "IS", False, "Facilities"),
    ("6400", "Insurance Expense", "Expense", "Debit", "IS", False, "G&A"),
    ("6500", "Marketing Expense", "Expense", "Debit", "IS", False, "Sales"),
    ("6600", "R&D Expense", "Expense", "Debit", "IS", False, "Engineering"),
    ("6700", "Office Supplies Expense", "Expense", "Debit", "IS", False, "G&A"),
    ("6800", "Interest Expense", "Expense", "Debit", "IS", False, "Finance"),
    ("6900", "Income Tax Expense", "Expense", "Debit", "IS", False, "Finance"),
]
COA = pd.DataFrame(COA_ROWS, columns=[
    "account_code", "account_name", "account_type", "normal_balance",
    "statement", "is_current", "department",
])
ACCT_NAME = dict(zip(COA.account_code, COA.account_name))

PREPARERS = {
    "payroll": "M. Alvarez",          # Payroll Manager
    "ar_clerks": ["J. Kim", "R. Chen"],
    "ap_clerks": ["S. Osei", "D. Ferraro"],
    "staff_accountant": "T. Nguyen",  # recurring/standard entries, deferred rev
    "controller": "K. Whitfield",     # manual adjusting entries
    "senior_accountant": "A. Bianchi",  # manual adjusting / reversals
}

DEPT_ACCOUNTS = {"Sales": "6000", "Engineering": "6010", "G&A": "6020", "IT": "6030"}
DEPT_SPLIT = {"Sales": 0.30, "Engineering": 0.40, "G&A": 0.20, "IT": 0.10}

entries = []          # list of line-level dict rows
ground_truth = []     # list of dict rows describing injected anomalies
_entry_counter = 0


def new_entry_id():
    global _entry_counter
    _entry_counter += 1
    return f"JE-{_entry_counter:06d}"


def business_days(start, end):
    days, d = [], start
    while d <= end:
        if d.weekday() < 5:
            days.append(d)
        d += timedelta(days=1)
    return days


BIZ_DAYS = business_days(FY_START, FY_END)
BIZ_DAYS_BY_MONTH = {}
for d in BIZ_DAYS:
    BIZ_DAYS_BY_MONTH.setdefault((d.year, d.month), []).append(d)


def first_biz_day(year, month):
    return BIZ_DAYS_BY_MONTH[(year, month)][0]


def last_biz_day(year, month):
    return BIZ_DAYS_BY_MONTH[(year, month)][-1]


def normal_timestamp(d):
    """Weekday business-hours timestamp with ~1.5% natural early/late noise
    (07:xx or 18:xx-18:59) so timing detection isn't measured against a
    perfectly clean population."""
    if rng.random() < 0.015:
        hour = int(rng.choice([7, 18]))
    else:
        hour = int(rng.integers(8, 18))
    minute = int(rng.integers(0, 60))
    second = int(rng.integers(0, 60))
    return datetime(d.year, d.month, d.day, hour, minute, second)


def add_entry(entry_date, lines, preparer, description, source, ts=None, is_reversal=False):
    """lines: list of (account_code, debit, credit) tuples. Every entry must balance."""
    eid = new_entry_id()
    if ts is None:
        ts = normal_timestamp(entry_date)
    total_d = round(sum(l[1] for l in lines), 2)
    total_c = round(sum(l[2] for l in lines), 2)
    assert abs(total_d - total_c) < 0.005, f"Unbalanced entry {eid}: {total_d} vs {total_c}"
    for i, (acct, debit, credit) in enumerate(lines, 1):
        entries.append(dict(
            entry_id=eid, line_id=f"{eid}-{i}", date=entry_date.isoformat(),
            entry_timestamp=ts.strftime("%Y-%m-%d %H:%M:%S"),
            account_code=acct, account_name=ACCT_NAME[acct],
            debit=round(debit, 2), credit=round(credit, 2),
            preparer=preparer, description=description,
            entry_source=source, is_reversal=is_reversal,
        ))
    return eid


def rand_amount(lo, hi):
    """Realistic non-round dollar amount (random cents) log-spread between lo and hi."""
    lo_log, hi_log = np.log10(lo), np.log10(hi)
    v = 10 ** rng.uniform(lo_log, hi_log)
    return round(v + rng.uniform(0, 0.99), 2)


def split_exact(total, weights_dict):
    """Splits `total` across the keys of weights_dict proportionally, rounded
    to cents, with the last key absorbing the rounding remainder so the parts
    always sum EXACTLY to round(total, 2) (avoids float-rounding drift that
    would otherwise leave an entry a cent or two out of balance)."""
    total = round(total, 2)
    keys = list(weights_dict.keys())
    parts = {}
    running = 0.0
    for k in keys[:-1]:
        parts[k] = round(total * weights_dict[k], 2)
        running += parts[k]
    parts[keys[-1]] = round(total - running, 2)
    return parts


# --------------------------------------------------------------------------
# 1. Opening balances (2025-01-01) -- seeds the balance sheet so accrual
#    roll-forwards have a real, non-zero beginning balance.
# --------------------------------------------------------------------------
OPEN_CASH, OPEN_AR, OPEN_INV = 650_000.00, 420_000.00, 480_000.00
OPEN_PPD_INS, OPEN_PPD_RENT = 120_000.00, 60_000.00
OPEN_EQUIP, OPEN_BLDG, OPEN_ACC_DEP = 900_000.00, 2_500_000.00, 300_000.00
OPEN_AP = 220_000.00
OPEN_ACCR_PAYROLL, OPEN_ACCR_UTIL, OPEN_ACCR_INT = 110_000.00, 16_000.00, 4_000.00
OPEN_DEFERRED_REV = 300_000.00
OPEN_NOTES_PAYABLE = 800_000.00
OPEN_COMMON_STOCK = 1_500_000.00

debit_total = OPEN_CASH + OPEN_AR + OPEN_INV + OPEN_PPD_INS + OPEN_PPD_RENT + OPEN_EQUIP + OPEN_BLDG
credit_known = (OPEN_ACC_DEP + OPEN_AP + OPEN_ACCR_PAYROLL + OPEN_ACCR_UTIL + OPEN_ACCR_INT
                + OPEN_DEFERRED_REV + OPEN_NOTES_PAYABLE + OPEN_COMMON_STOCK)
OPEN_RETAINED_EARNINGS = round(debit_total - credit_known, 2)

add_entry(
    FY_START,
    [
        ("1000", OPEN_CASH, 0), ("1100", OPEN_AR, 0), ("1200", OPEN_INV, 0),
        ("1300", OPEN_PPD_INS, 0), ("1310", OPEN_PPD_RENT, 0),
        ("1500", OPEN_EQUIP, 0), ("1510", OPEN_BLDG, 0),
        ("1590", 0, OPEN_ACC_DEP), ("2000", 0, OPEN_AP),
        ("2100", 0, OPEN_ACCR_PAYROLL), ("2110", 0, OPEN_ACCR_UTIL), ("2120", 0, OPEN_ACCR_INT),
        ("2200", 0, OPEN_DEFERRED_REV), ("2400", 0, OPEN_NOTES_PAYABLE),
        ("3000", 0, OPEN_COMMON_STOCK), ("3100", 0, OPEN_RETAINED_EARNINGS),
    ],
    PREPARERS["controller"], "FY2025 opening balances", "Recurring-Standard",
    ts=datetime(2025, 1, 1, 9, 0, 0),
)

# Reversal of the prior-year accrued interest on the first business day of
# FY2025. NOTE: Accrued Payroll and Accrued Utilities are deliberately NOT
# reversed here -- the monthly recurring-entry loop below reverses each of
# those two opening balances itself in January (it seeds
# prior_payroll_accrual / prior_util_accrual from the opening balance and
# reverses that amount as its first action), so a second standalone reversal
# here would double-reverse them.
fbd = first_biz_day(2025, 1)
add_entry(fbd, [("2120", OPEN_ACCR_INT, 0), ("6800", 0, OPEN_ACCR_INT)],
          PREPARERS["staff_accountant"], "Reversal of FY2024 year-end accrued interest", "Recurring-Standard",
          is_reversal=True)

# --------------------------------------------------------------------------
# 2. Monthly recurring entries: depreciation, insurance amortization, rent,
#    payroll accrual + reversal + actual semi-monthly cash payroll,
#    utilities accrual + reversal + actual bill + payment, interest accrual
#    + payment, quarterly income tax accrual + payment, misc adjusting.
# --------------------------------------------------------------------------
prior_payroll_accrual = OPEN_ACCR_PAYROLL
prior_util_accrual = OPEN_ACCR_UTIL

for month in range(1, 13):
    fbd = first_biz_day(2025, month)
    lbd = last_biz_day(2025, month)

    # Depreciation
    add_entry(lbd, [("6300", 15000.00, 0), ("1590", 0, 15000.00)],
              PREPARERS["staff_accountant"], f"Monthly straight-line depreciation - {lbd:%B %Y}",
              "Recurring-Standard")

    # Insurance amortization ($24,000 opening / 12 months)
    add_entry(lbd, [("6400", 10000.00, 0), ("1300", 0, 10000.00)],
              PREPARERS["staff_accountant"], f"Monthly amortization of prepaid insurance - {lbd:%B %Y}",
              "Recurring-Standard")

    # Rent (paid directly from cash each month; Prepaid Rent is a flat
    # last-month deposit held for the life of the lease, untouched)
    add_entry(fbd, [("6100", 60000.00, 0), ("1000", 0, 60000.00)],
              PREPARERS["staff_accountant"], f"Monthly office rent - {fbd:%B %Y}",
              "Recurring-Standard")

    # Payroll accrual (unpaid days worked at month end) + prior month reversal
    reversal_split = split_exact(prior_payroll_accrual, DEPT_SPLIT)
    add_entry(fbd, [("2100", prior_payroll_accrual, 0)] +
              [(DEPT_ACCOUNTS[dpt], 0, amt) for dpt, amt in reversal_split.items()],
              PREPARERS["payroll"], f"Reversal of {(month - 2) % 12 + 1:02d}/2024-2025 accrued payroll" if month == 1
              else f"Reversal of prior month accrued payroll", "Recurring-Standard", is_reversal=True)
    this_month_accrual = round(rng.uniform(55000, 72000), 2)
    accrual_split = split_exact(this_month_accrual, DEPT_SPLIT)
    add_entry(lbd, [(DEPT_ACCOUNTS[dpt], amt, 0) for dpt, amt in accrual_split.items()] +
              [("2100", 0, this_month_accrual)],
              PREPARERS["payroll"], f"Accrued payroll for unpaid days - {lbd:%B %Y}", "Manual-Adjusting")
    prior_payroll_accrual = this_month_accrual

    # Actual semi-monthly cash payroll (mid-month and month end)
    mid_month_days = [d for d in BIZ_DAYS_BY_MONTH[(2025, month)] if 13 <= d.day <= 17]
    pay_day_1 = mid_month_days[0] if mid_month_days else fbd
    for pay_day in (pay_day_1, lbd):
        period_total = round(rng.uniform(270000, 310000), 2)
        pay_split = split_exact(period_total, DEPT_SPLIT)
        add_entry(pay_day, [(DEPT_ACCOUNTS[dpt], amt, 0) for dpt, amt in pay_split.items()] +
                  [("1000", 0, period_total)],
                  PREPARERS["payroll"], f"Semi-monthly payroll run - {pay_day.isoformat()}", "Recurring-Standard")

    # Utilities accrual + reversal
    add_entry(fbd, [("2110", prior_util_accrual, 0), ("6200", 0, prior_util_accrual)],
              PREPARERS["staff_accountant"], "Reversal of prior month accrued utilities", "Recurring-Standard",
              is_reversal=True)
    this_util_accrual = round(rng.uniform(13000, 18000), 2)
    add_entry(lbd, [("6200", this_util_accrual, 0), ("2110", 0, this_util_accrual)],
              PREPARERS["staff_accountant"], f"Accrued utilities - {lbd:%B %Y}", "Manual-Adjusting")
    prior_util_accrual = this_util_accrual

    # Actual utility bill (differs slightly from the estimate) + payment ~20 days later
    bill_day = [d for d in BIZ_DAYS_BY_MONTH[(2025, month)] if 8 <= d.day <= 12]
    bill_day = bill_day[0] if bill_day else fbd
    actual_bill = round(this_util_accrual * rng.uniform(0.90, 1.10), 2)
    add_entry(bill_day, [("6200", actual_bill, 0), ("2000", 0, actual_bill)],
              random.choice(PREPARERS["ap_clerks"]), f"Utility invoice received - {bill_day:%B %Y}",
              "Subledger-AP")
    pay_days = [d for d in BIZ_DAYS_BY_MONTH[(2025, month)] if d.day >= 26]
    pay_day = pay_days[0] if pay_days else lbd
    add_entry(pay_day, [("2000", actual_bill, 0), ("1000", 0, actual_bill)],
              random.choice(PREPARERS["ap_clerks"]), "Utility invoice payment", "Subledger-AP")

    # Interest accrual (on $200,000 notes payable @ 6% annual) + payment next month
    interest_amt = round(OPEN_NOTES_PAYABLE * 0.06 / 12, 2)
    add_entry(lbd, [("6800", interest_amt, 0), ("2120", 0, interest_amt)],
              PREPARERS["controller"], f"Accrued interest on notes payable - {lbd:%B %Y}", "Manual-Adjusting")
    early_days = BIZ_DAYS_BY_MONTH[(2025, month)][:3]
    add_entry(early_days[0], [("2120", interest_amt, 0), ("1000", 0, interest_amt)],
              PREPARERS["controller"], "Interest payment on notes payable", "Recurring-Standard")

    # Misc adjusting / reclass entries (real close-process texture)
    for _ in range(2):
        d = random.choice(BIZ_DAYS_BY_MONTH[(2025, month)])
        amt = rand_amount(500, 5000)
        pair = random.choice([("6700", "6500"), ("6600", "6700"), ("6500", "6600")])
        add_entry(d, [(pair[0], amt, 0), (pair[1], 0, amt)],
                  random.choice([PREPARERS["controller"], PREPARERS["senior_accountant"]]),
                  "Reclassification of expense between accounts", "Manual-Adjusting")

# Quarterly income tax accrual + payment
for q_end_month, accrual_amt in [(3, 420000), (6, 460000), (9, 500000), (12, 540000)]:
    lbd = last_biz_day(2025, q_end_month)
    add_entry(lbd, [("6900", float(accrual_amt), 0), ("2300", 0, float(accrual_amt))],
              PREPARERS["controller"], f"Q{q_end_month // 3} FY2025 income tax accrual", "Manual-Adjusting")
    if q_end_month != 12:  # Q4 accrual remains payable at year end, paid in FY2026
        pay_month = q_end_month + 1
        pay_days = [d for d in BIZ_DAYS_BY_MONTH[(2025, pay_month)] if d.day >= 13]
        pay_day = pay_days[0] if pay_days else first_biz_day(2025, pay_month)
        add_entry(pay_day, [("2300", float(accrual_amt), 0), ("1000", 0, float(accrual_amt))],
                  PREPARERS["controller"], f"Payment of Q{q_end_month // 3} income tax", "Recurring-Standard")

# --------------------------------------------------------------------------
# 3. Deferred revenue: opening balance amortized as a synthetic 6-month
#    contract, plus new service contracts sold through the year, each
#    recognized ratably; one aggregate recognition entry posted monthly.
# --------------------------------------------------------------------------
contracts = [{"amount": OPEN_DEFERRED_REV, "term": 6, "start": date(2024, 12, 1)}]
for month in range(1, 13):
    n_new = int(rng.integers(1, 4))
    for _ in range(n_new):
        d = random.choice(BIZ_DAYS_BY_MONTH[(2025, month)])
        amt = round(rng.uniform(60000, 240000), 2)
        term = int(random.choice([6, 12]))
        contracts.append({"amount": amt, "term": term, "start": d})
        # Paid upfront in cash (that's why it creates deferred revenue rather
        # than a receivable).
        add_entry(d, [("1000", amt, 0), ("2200", 0, amt)],
                  random.choice(PREPARERS["ar_clerks"]), "New service contract sold (deferred revenue)",
                  "Subledger-AR")

for month in range(1, 13):
    lbd = last_biz_day(2025, month)
    total_recognized = 0.0
    for c in contracts:
        months_elapsed = (lbd.year - c["start"].year) * 12 + (lbd.month - c["start"].month)
        if 0 <= months_elapsed < c["term"]:
            total_recognized += round(c["amount"] / c["term"], 2)
    total_recognized = round(total_recognized, 2)
    if total_recognized > 0:
        add_entry(lbd, [("2200", total_recognized, 0), ("4100", 0, total_recognized)],
                  PREPARERS["staff_accountant"], f"Monthly deferred revenue recognition - {lbd:%B %Y}",
                  "Recurring-Standard")

# --------------------------------------------------------------------------
# 4. One-off entries
# --------------------------------------------------------------------------
add_entry(date(2025, 3, 17), [("1500", 225000.00, 0), ("1000", 0, 225000.00)],
          PREPARERS["controller"], "Purchase of office equipment", "Manual-Adjusting")
add_entry(date(2025, 6, 2), [("1000", 250000.00, 0), ("3000", 0, 250000.00)],
          PREPARERS["controller"], "Additional common stock issuance", "Manual-Adjusting")

# --------------------------------------------------------------------------
# 5. Daily subledger activity: sales + COGS, AR collections, AP vendor bills
#    + payments -- this is where the entry count runs into the thousands.
# --------------------------------------------------------------------------
sale_records = []  # (date, amount) for AR collection batching
ap_bill_records = []  # (date, amount) for AP payment batching
cogs_since_last_purchase = 0.0
next_reorder_threshold = rand_amount(12000, 45000)

for d in BIZ_DAYS:
    n_sales = int(rng.integers(8, 16))
    for _ in range(n_sales):
        amt = rand_amount(35, 65000)
        is_product = rng.random() < 0.70
        rev_acct = "4000" if is_product else "4100"
        preparer = random.choice(PREPARERS["ar_clerks"])
        add_entry(d, [("1100", amt, 0), (rev_acct, 0, amt)], preparer,
                  "Customer invoice - product sale" if is_product else "Customer invoice - service sale",
                  "Subledger-AR")
        sale_records.append((d, amt))
        if is_product:
            cogs = round(amt * rng.uniform(0.55, 0.65), 2)
            add_entry(d, [("5000", cogs, 0), ("1200", 0, cogs)], preparer,
                      "Cost of goods sold on product sale", "Subledger-AR")
            cogs_since_last_purchase += cogs

    # Inventory replenishment: reorder from a supplier once cumulative COGS
    # consumed since the last purchase order crosses a (randomized) reorder
    # threshold -- a real, simple periodic-review inventory-replenishment
    # pattern; without this, Inventory would run negative as COGS depletes
    # it. Threshold and order-size multiplier are both randomized so
    # purchase-order amounts span a realistic range of magnitudes rather
    # than clustering near a single leading digit.
    if cogs_since_last_purchase >= next_reorder_threshold:
        purchase_amt = round(cogs_since_last_purchase * rng.uniform(1.0, 1.35), 2)
        add_entry(d, [("1200", purchase_amt, 0), ("2000", 0, purchase_amt)],
                  random.choice(PREPARERS["ap_clerks"]), "Inventory purchase order - supplier restock",
                  "Subledger-AP")
        ap_bill_records.append((d, purchase_amt))
        cogs_since_last_purchase = 0.0
        next_reorder_threshold = rand_amount(12000, 45000)

    # A handful of AP vendor bills most days
    n_bills = int(rng.integers(0, 3))
    for _ in range(n_bills):
        amt = rand_amount(25, 30000)
        acct = random.choice(["6500", "6600", "6700"])
        add_entry(d, [(acct, amt, 0), ("2000", 0, amt)], random.choice(PREPARERS["ap_clerks"]),
                  "Vendor invoice received", "Subledger-AP")
        ap_bill_records.append((d, amt))

# Weekly AR collection batches, bucketed into NON-OVERLAPPING 7-calendar-day
# windows (bucketing by calendar week rather than a sliding window avoids
# double-collecting the same underlying sales against more than one batch).
def bucket_by_week(records, fy_start):
    buckets = {}
    for dd, amt in records:
        wk = (dd - fy_start).days // 7
        buckets.setdefault(wk, []).append(amt)
    return buckets


def next_biz_day_on_or_after(target):
    candidates = [d for d in BIZ_DAYS if d >= target]
    return candidates[0] if candidates else BIZ_DAYS[-1]


sales_by_week = bucket_by_week(sale_records, FY_START)
COLLECTION_LAG_WEEKS = 4
for wk, amounts in sorted(sales_by_week.items()):
    collect_day = next_biz_day_on_or_after(FY_START + timedelta(weeks=wk + COLLECTION_LAG_WEEKS))
    collected = round(sum(amounts) * rng.uniform(0.85, 0.98), 2)
    if collected > 0:
        add_entry(collect_day, [("1000", collected, 0), ("1100", 0, collected)],
                  random.choice(PREPARERS["ar_clerks"]), "Weekly AR collections batch", "Subledger-AR")

# AP payment batches, same non-overlapping weekly bucketing, shorter lag
bills_by_week = bucket_by_week(ap_bill_records, FY_START)
PAYMENT_LAG_WEEKS = 2
for wk, amounts in sorted(bills_by_week.items()):
    pay_day = next_biz_day_on_or_after(FY_START + timedelta(weeks=wk + PAYMENT_LAG_WEEKS))
    paid = round(sum(amounts) * rng.uniform(0.90, 1.0), 2)
    if paid > 0:
        add_entry(pay_day, [("2000", paid, 0), ("1000", 0, paid)],
                  random.choice(PREPARERS["ap_clerks"]), "Weekly AP payment batch", "Subledger-AP")

print(f"Base population generated: {len(set(e['entry_id'] for e in entries))} entries, {len(entries)} lines")

# ==========================================================================
# INJECTED ANOMALIES (ground truth recorded here, at injection time)
# ==========================================================================

# --- (a) Duplicate entries: clone ~26 existing 2-line Subledger entries ----
two_line_entry_ids = list(pd.Series([e["entry_id"] for e in entries
                                      if e["entry_source"] in ("Subledger-AR", "Subledger-AP")]).unique())
dup_source_ids = random.sample(two_line_entry_ids, 26)
duplicate_pairs = []
for orig_eid in dup_source_ids:
    orig_lines = [e for e in entries if e["entry_id"] == orig_eid]
    orig_date = date.fromisoformat(orig_lines[0]["date"])
    orig_ts = datetime.strptime(orig_lines[0]["entry_timestamp"], "%Y-%m-%d %H:%M:%S")
    clone_ts = orig_ts + timedelta(hours=int(rng.integers(2, 7)))
    same_preparer = rng.random() < 0.5
    preparer = orig_lines[0]["preparer"] if same_preparer else random.choice(
        PREPARERS["ar_clerks"] + PREPARERS["ap_clerks"])
    clone_lines = [(l["account_code"], l["debit"], l["credit"]) for l in orig_lines]
    clone_eid = add_entry(orig_date, clone_lines, preparer,
                           orig_lines[0]["description"] + " (re-keyed)", orig_lines[0]["entry_source"],
                           ts=clone_ts)
    duplicate_pairs.append((orig_eid, clone_eid))
    for l in orig_lines:
        group_key = f"{l['account_code']}|{l['debit'] or l['credit']}|{l['date']}"
        ground_truth.append(dict(entry_id=orig_eid, line_id=l["line_id"], anomaly_type="duplicate",
                                  group_key=group_key, role="original"))
    clone_lines_added = [e for e in entries if e["entry_id"] == clone_eid]
    for l in clone_lines_added:
        group_key = f"{l['account_code']}|{l['debit'] or l['credit']}|{l['date']}"
        ground_truth.append(dict(entry_id=clone_eid, line_id=l["line_id"], anomaly_type="duplicate",
                                  group_key=group_key, role="clone"))

# --- (b) Round-dollar-biased manual adjusting entries (~52) ---------------
# All pairs credit a LIABILITY (never an asset like Prepaid Insurance) so an
# unmatched manual-adjustment credit can never push an asset account
# implausibly negative.
ROUND_PAIRS = [("6700", "2000"), ("6600", "2000"), ("6400", "2000"),
               ("6900", "2300"), ("6800", "2120"), ("6500", "2000")]
month_end_ish_days = []
for month in range(1, 13):
    lbd = last_biz_day(2025, month)
    near = [d for d in BIZ_DAYS_BY_MONTH[(2025, month)] if abs((d - lbd).days) <= 3]
    month_end_ish_days.extend(near)

for _ in range(52):
    d = random.choice(month_end_ish_days)
    amt = float(rng.integers(1, 21) * 1000)  # exact multiple of $1,000
    pair = random.choice(ROUND_PAIRS)
    preparer = PREPARERS["controller"] if rng.random() < 0.8 else PREPARERS["senior_accountant"]
    eid = add_entry(d, [(pair[0], amt, 0), (pair[1], 0, amt)], preparer,
                     "Manual adjusting entry (period-end estimate)", "Manual-Adjusting")
    for l in [e for e in entries if e["entry_id"] == eid]:
        ground_truth.append(dict(entry_id=eid, line_id=l["line_id"], anomaly_type="round_dollar",
                                  group_key=None, role="injected"))

# --- (c) Unusual-timing entries (~40): weekend dates or 11pm-5am ----------
all_2025_days = [FY_START + timedelta(days=i) for i in range((FY_END - FY_START).days + 1)]
weekend_days = [d for d in all_2025_days if d.weekday() >= 5]
TIMING_PAIRS = [("6700", "2000"), ("6500", "2000"), ("6600", "2000"), ("6400", "2000")]

for i in range(40):
    pair = random.choice(TIMING_PAIRS)
    amt = rand_amount(300, 6000)
    preparer = random.choice([PREPARERS["controller"], PREPARERS["senior_accountant"]])
    if i % 2 == 0:
        d = random.choice(weekend_days)
        ts = datetime(d.year, d.month, d.day, int(rng.integers(9, 20)), int(rng.integers(0, 60)))
        note = "Weekend manual correcting entry"
    else:
        d = random.choice(BIZ_DAYS)
        hour = int(random.choice([23, 0, 1, 2, 3, 4]))
        ts = datetime(d.year, d.month, d.day, hour, int(rng.integers(0, 60)))
        note = "Late-night manual correcting entry"
    eid = add_entry(d, [(pair[0], amt, 0), (pair[1], 0, amt)], preparer, note, "Manual-Adjusting", ts=ts)
    for l in [e for e in entries if e["entry_id"] == eid]:
        ground_truth.append(dict(entry_id=eid, line_id=l["line_id"], anomaly_type="unusual_timing",
                                  group_key=None, role="injected"))

# --------------------------------------------------------------------------
# Write outputs
# --------------------------------------------------------------------------
je_df = pd.DataFrame(entries)
je_df = je_df.sort_values(["date", "entry_timestamp", "entry_id", "line_id"]).reset_index(drop=True)

gt_df = pd.DataFrame(ground_truth)

COA.to_csv("data/chart_of_accounts.csv", index=False)
je_df.to_csv("data/journal_entries.csv", index=False)
gt_df.to_csv("data/injected_anomalies_ground_truth.csv", index=False)

n_entries = je_df["entry_id"].nunique()
n_lines = len(je_df)
total_debits = round(je_df["debit"].sum(), 2)
total_credits = round(je_df["credit"].sum(), 2)

print(f"FINAL: {n_entries} journal entry headers, {n_lines} lines")
print(f"Total debits: {total_debits:,.2f}  Total credits: {total_credits:,.2f}  Diff: {total_debits - total_credits:,.4f}")
print(f"Injected duplicate pairs: {len(duplicate_pairs)}  |  Ground truth rows: {len(gt_df)}")
print("Wrote data/chart_of_accounts.csv, data/journal_entries.csv, data/injected_anomalies_ground_truth.csv")
