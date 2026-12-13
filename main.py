"""Read an RBC Visa statement PDF into transactions, and check them against the statement's balances.

Usage:
    .venv\\Scripts\\python main.py "Credit/Visa Statement-7637 2025-01-10.pdf"
"""

import re
import sys
from datetime import date
from decimal import Decimal

import pdfplumber

# --- Settings ---------------------------------------------------------------

DEFAULT_STATEMENT = "Credit/Visa Statement-7637 2025-01-10.pdf"

# Some RBC PDFs store no space characters, only ~2-point gaps between words.
# Letters inside a word have a 0-point gap, so 1.5 splits words without splitting letters.
X_TOLERANCE = 1.5

# Transactions sit in the left column (amounts end at x ≈ 345);
# the sidebar starts at x ≈ 390. Everything right of this line is ignored.
LEFT_COLUMN_RIGHT_EDGE = 375

MONTHS = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}

# --- Patterns ---------------------------------------------------------------

# A dollar amount: $1.68, $1,586.45, -$341.39
AMOUNT = r"-?\$[\d,]+\.\d{2}"

# "OCT 09 OCT 14 THINK SHAWARMA & POUTI OTTAWA ON $1.68"
TRANSACTION_PATTERN = re.compile(
    r"(?P<transaction_date>[A-Z]{3} \d{2}) "
    r"(?P<post_date>[A-Z]{3} \d{2}) "
    r"(?P<description>.+?) "
    r"(?P<amount>" + AMOUNT + r")$"
)

# "STATEMENT FROM OCT 11 TO NOV 10, 2025"
# "STATEMENT FROM DEC 11, 2024 TO JAN 10, 2025"  (start year only shown across New Year)
PERIOD_PATTERN = re.compile(
    r"STATEMENT FROM [A-Z]{3} \d{2}(?:, \d{4})? "
    r"TO (?P<end_month>[A-Z]{3}) (?P<end_day>\d{2}), (?P<end_year>\d{4})"
)

# "Total Account Balance" is always printed; "NEW BALANCE" becomes
# "CREDIT BALANCE" when the card is overpaid, so we don't rely on it.
PREVIOUS_BALANCE_PATTERN = re.compile(r"Previous Account Balance (" + AMOUNT + r")")
TOTAL_BALANCE_PATTERN = re.compile(r"Total Account Balance (" + AMOUNT + r")")


# --- Converting text to values ----------------------------------------------

def to_amount(text: str) -> Decimal:
    """Turn '-$1,586.45' into Decimal('-1586.45')."""
    return Decimal(text.replace("$", "").replace(",", ""))


def to_date(text: str, end_date: date) -> date:
    """Turn 'OCT 09' into a real date, using the statement's end date for the year."""
    month_name, day = text.split()
    d = date(end_date.year, MONTHS[month_name], int(day))

    # A transaction can't happen after the statement was printed,
    # so a date past the end (e.g. DEC on a JAN statement) belongs to last year.
    if d > end_date:
        d = date(d.year - 1, d.month, d.day)
    return d


# --- Reading the statement --------------------------------------------------

def read_end_date(full_text: str) -> date:
    """Find the statement's end date in the 'STATEMENT FROM ... TO ...' line."""
    m = PERIOD_PATTERN.search(full_text)
    if not m:
        raise ValueError("statement period line not found")
    return date(int(m["end_year"]), MONTHS[m["end_month"]], int(m["end_day"]))


def read_balance(pattern: re.Pattern, full_text: str, name: str) -> Decimal:
    """Find one balance (e.g. previous or total) anywhere in the statement text."""
    m = pattern.search(full_text)
    if not m:
        raise ValueError(f"{name} not found")
    return to_amount(m.group(1))


def read_transactions(pdf: pdfplumber.PDF, end_date: date) -> list[dict]:
    """Read every transaction line from the left column of every page."""
    transactions = []
    for page in pdf.pages:
        # (left, top, right, bottom) in points: keep the left column only.
        left_column = page.within_bbox((0, 0, LEFT_COLUMN_RIGHT_EDGE, page.height))
        # extract_text() returns None for an empty area, hence "or ''".
        lines = (left_column.extract_text(x_tolerance=X_TOLERANCE) or "").splitlines()

        for line in lines:
            m = TRANSACTION_PATTERN.match(line)
            if m:
                transactions.append({
                    "transaction_date": to_date(m["transaction_date"], end_date),
                    "post_date": to_date(m["post_date"], end_date),
                    "description": m["description"],
                    "amount": to_amount(m["amount"]),
                })
    return transactions


# --- Main -------------------------------------------------------------------

def main(path: str) -> None:
    with pdfplumber.open(path) as pdf:
        # All pages as one string, for things that can appear anywhere (period, balances).
        full_text = "\n".join(page.extract_text(x_tolerance=X_TOLERANCE) or "" for page in pdf.pages)

        end_date = read_end_date(full_text)
        transactions = read_transactions(pdf, end_date)
        previous_balance = read_balance(PREVIOUS_BALANCE_PATTERN, full_text, "Previous Account Balance")
        total_balance = read_balance(TOTAL_BALANCE_PATTERN, full_text, "Total Account Balance")

    for t in transactions:
        print(f"{t['transaction_date']}  {t['post_date']}  {t['description']:<40} {t['amount']:>10}")

    transactions_total = sum(t["amount"] for t in transactions)
    print()
    print(f"{len(transactions)} transactions")
    print(f"previous balance:   {previous_balance:>10}")
    print(f"transactions total: {transactions_total:>10}")
    print(f"total balance:      {total_balance:>10}")

    # Previous balance + every transaction must equal the new balance.
    difference = total_balance - (previous_balance + transactions_total)
    if difference == 0:
        print("CHECK OK")
    else:
        print(f"CHECK FAILED: off by {difference}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_STATEMENT)
