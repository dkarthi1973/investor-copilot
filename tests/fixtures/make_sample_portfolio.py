"""Rebuild tests/fixtures/sample_portfolio.xlsx:  python tests/fixtures/make_sample_portfolio.py

Quantities and prices are made up. Never copy real holdings into the fixtures. The layout mimics the two broker
exports: ICICI Direct headers on row 1, Zerodha Coin with banner rows and a blank first column.
The expected counts and totals are asserted in tests/test_engine.py.
"""
from pathlib import Path

from openpyxl import Workbook

OUT = Path(__file__).with_name("sample_portfolio.xlsx")

# code, company, ISIN, qty, average cost, current price
STOCKS = [
    ("PRILI", "PRICOL LIMITED", "INE726V01018", 100, 400, 500),
    ("MOTSUM", "SAMVARDHANA MOTHERSON INT LTD", "INE775A01035", 200, 90, "150.50"),
    ("MOTSU", "MOTHERSON SUMI WIRING IND LTD", "INE0FS801015", 300, 42, 40),
    ("MININD", "UNO Minda Limited", "INE405E01023", 20, 600, "1,050.25"),
    ("CRAAUT", "CRAFTSMAN AUTOMATION LIMITED", "INE00LO01017", 2, 3000, 8000),
    ("LGBALA", "L G BALKRISHNAN & BROS LTD", "INE337A01034", 5, 1200, 1400),
    ("EXIIND", "EXIDE INDUSTRIES LTD", "INE302A01020", 50, 180, 380),
    ("AMARAJ", "AMARA RAJA ENERGY & MOBILITY", "INE885A01032", 8, 800, 900),
    ("MANDEV", "WARDWIZARD INNOVATION AND MOBI", "INE945P01024", 40, 50, 3),          # deep loss
]

# scheme, category, units, average NAV, current NAV   (ISINs are placeholders)
FUNDS = [
    ("PARAG PARIKH FLEXI CAP FUND - DIRECT PLAN", "Equity - Flexi Cap", 1000, 60, 90),
    ("CANARA ROBECO LARGE CAP FUND - DIRECT PLAN", "Equity - Large Cap", 800, 55, 75),
    ("AXIS LARGE CAP FUND - DIRECT PLAN", "Equity - Large Cap", 500, 50, 70),
    ("MIRAE ASSET LARGE & MIDCAP FUND - DIRECT PLAN", "Equity - Large & Mid Cap", 300, 120, 180),
    ("HDFC MID CAP FUND - DIRECT PLAN", "Equity - Mid Cap", 200, 180, 230),
    ("MOTILAL OSWAL MIDCAP FUND - DIRECT PLAN", "Equity - Mid Cap", 400, 100, 120),
    ("KOTAK SMALL CAP FUND - DIRECT PLAN", "Equity - Small Cap", 100, 250, 320),
    ("TATA DIGITAL INDIA FUND - DIRECT PLAN", "Equity - Sectoral/Thematic", 900, 45, 50),
    ("AXIS NIFTY INDIA DEFENCE INDEX FUND - DIRECT PLAN", "", 1000, 10, 10),
    ("MOTILAL OSWAL NIFTY INDIA DEFENCE INDEX FUND - DIRECT PLAN", "Others - Index Funds/ETFs", 500, 13, 12),
    ("MOTILAL OSWAL NASDAQ 100 FUND OF FUND - DIRECT PLAN", "Others - Fund of Funds", 300, 30, 65),
    ("KOTAK US SPECIFIC EQUITY PASSIVE FOF - DIRECT PLAN", "Others - Fund of Funds", 600, 11, 25),
]


def build() -> None:
    wb = Workbook()
    eq = wb.active
    eq.title = "ICICI Stocks"
    eq.append(["Stock Symbol", "Company Name", "ISIN Code", "Qty", "Average Cost Price", "Current Market Price",
               "% Change over prev close"])
    for row in STOCKS:
        eq.append([*row, 0])

    mf = wb.create_sheet("Coin")
    mf.append(["", "Mutual fund holdings statement (made-up test data)"])
    mf.append([])
    mf.append(["", "Symbol", "ISIN", "Instrument Type", "Quantity Available", "Average Price",
               "Previous Closing Price"])
    for i, (name, category, units, avg, nav) in enumerate(FUNDS, 1):
        mf.append(["", name, f"INF000TEST{i:02d}", category, units, avg, nav])
    wb.save(OUT)


if __name__ == "__main__":
    build()
    print(OUT)
