import re
from datetime import date

import pdfplumber

# Month name on the statement → month number Python's date() needs.
MONTHS = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}

# ( ) around the amount = capture only the amount, not the whole line.
pattern_previous_bal = r"Previous Account Balance (-?\$[\d,]+\.\d{2})"
# "Total Account Balance" is always printed; "NEW BALANCE" turns into
# "CREDIT BALANCE" when you've overpaid.
pattern_total_bal = r"Total Account Balance (-?\$[\d,]+\.\d{2})"
p = r"STATEMENT FROM ([A-Z]{3}) (\d{2})(?:, \d{4})? TO ([A-Z]{3}) (\d{2}), (\d{4})"

pdf = pdfplumber.open("Credit/Visa Statement-7637 2026-12-10.pdf")

# The full text of the page as ONE string (not split into lines),
# so re.search can find the pattern even in the middle of a glued line.
text = pdf.pages[0].extract_text(x_tolerance=1.5)

previous_balance = re.search(pattern_previous_bal, text).group(1)
total_balance = re.search(pattern_total_bal, text).group(1)
print("previous:", previous_balance)
print("total:   ", total_balance)
