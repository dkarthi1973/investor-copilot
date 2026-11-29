"""Ingest a consolidated workbook: ICICI Direct equity sheet + Zerodha Coin MF sheet.

Sheets are detected by their HEADER ROW, not by sheet name, so a renamed tab or a
header that starts on row 3 (Zerodha exports have banner rows) still works.
"""
from __future__ import annotations

from datetime import datetime
from itertools import count
from pathlib import Path

import pandas as pd

from .config import symbol_map
from .models import Holding

# canonical field -> accepted header spellings (lower-cased, stripped)
ICICI_COLS = {
    "symbol": ["stock symbol", "symbol"],
    "name": ["company name", "stock name"],
    "isin": ["isin code", "isin"],
    "qty": ["qty", "quantity"],
    "avg_cost": ["average cost price", "avg cost", "average price"],
    "ltp": ["current market price", "ltp", "cmp"],
    "day_change_pct": ["% change over prev close", "day change %"],
}
ZERODHA_MF_COLS = {
    "name": ["symbol", "scheme", "fund"],
    "isin": ["isin"],
    "category": ["instrument type", "category"],
    "qty": ["quantity available", "units", "quantity"],
    "avg_cost": ["average price", "avg. nav", "avg nav"],
    "ltp": ["previous closing price", "nav", "ltp"],
}


def _norm(s) -> str:
    return str(s).strip().lower() if s is not None and str(s) != "nan" else ""


def _find_header(raw: pd.DataFrame, must_have: set[str], scan: int = 20) -> int | None:
    for i in range(min(scan, len(raw))):
        cells = {_norm(c) for c in raw.iloc[i].tolist()}
        if must_have <= cells:
            return i
    return None


def _frame(raw: pd.DataFrame, hdr: int) -> pd.DataFrame:
    df = raw.iloc[hdr + 1:].copy()
    df.columns = [_norm(c) for c in raw.iloc[hdr].tolist()]
    df = df.loc[:, [c for c in df.columns if c]]          # drop blank leading column
    return df.dropna(how="all")


def _pick(df: pd.DataFrame, spec: dict[str, list[str]]) -> dict[str, str]:
    out = {}
    for field, options in spec.items():
        for o in options:
            if o in df.columns:
                out[field] = o
                break
    return out


def _num(v) -> float | None:
    if v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() in ("", "-"):
        return None
    return float(str(v).replace(",", "").replace("₹", "").strip())


def _parse_icici(df: pd.DataFrame) -> list[Holding]:
    cols = _pick(df, ICICI_COLS)
    smap = symbol_map().get("equity", {})
    rows: list[Holding] = []
    for _, r in df.iterrows():
        if not _norm(r.get(cols["isin"])):
            continue
        code = str(r[cols["symbol"]]).strip()
        meta = smap.get(code, {})
        rows.append(Holding(
            asset_class="EQUITY", source="ICICI Direct", symbol=code,
            name=str(r[cols["name"]]).strip(), isin=str(r[cols["isin"]]).strip(),
            category=meta.get("sector", "Unclassified"),
            qty=_num(r[cols["qty"]]) or 0, avg_cost=_num(r[cols["avg_cost"]]) or 0,
            ltp=_num(r[cols["ltp"]]) or 0,
            day_change_pct=_num(r.get(cols.get("day_change_pct"))) if "day_change_pct" in cols else None,
        ))
    return rows


def _parse_zerodha_mf(df: pd.DataFrame) -> list[Holding]:
    cols = _pick(df, ZERODHA_MF_COLS)
    rows: list[Holding] = []
    for _, r in df.iterrows():
        isin = _norm(r.get(cols["isin"]))
        if not isin.startswith("inf"):
            continue
        name = str(r[cols["name"]]).strip()
        rows.append(Holding(
            asset_class="MF", source="Zerodha Coin", symbol=name, name=name,
            isin=isin.upper(), category=str(r.get(cols.get("category", ""), "") or "").strip(),
            qty=_num(r[cols["qty"]]) or 0, avg_cost=_num(r[cols["avg_cost"]]) or 0,
            ltp=_num(r[cols["ltp"]]) or 0,
        ))
    return rows


def save_upload(folder: Path, filename: str, data: bytes) -> Path:
    """Store an uploaded workbook without ever replacing a file already in the folder.

    The same content under the same name is reused; different content gets a time-stamped name.
    """
    folder.mkdir(parents=True, exist_ok=True)
    name = Path(filename.replace("\\", "/")).name                    # never write outside the folder
    stem, suffix = Path(name).stem, Path(name).suffix
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    for i in count():
        extra = "" if i == 0 else f"_{stamp}" if i == 1 else f"_{stamp}_{i}"
        dest = folder / f"{stem}{extra}{suffix}"
        try:
            with dest.open("xb") as f:                                 # "x": fails if the file exists
                f.write(data)
            return dest
        except FileExistsError:
            if dest.read_bytes() == data:
                return dest


def load_workbook(path: str | Path) -> list[Holding]:
    path = Path(path)
    if path.suffix.lower() == ".csv":
        sheets = {"csv": pd.read_csv(path, header=None, dtype=object)}
    else:
        sheets = pd.read_excel(path, sheet_name=None, header=None, dtype=object)

    holdings: list[Holding] = []
    seen: set[str] = set()
    for sheet_name, raw in sheets.items():
        if (h := _find_header(raw, {"stock symbol", "isin code"})) is not None:
            parsed = _parse_icici(_frame(raw, h))
        elif (h := _find_header(raw, {"isin", "quantity available"})) is not None:
            parsed = _parse_zerodha_mf(_frame(raw, h))
        else:
            continue
        for x in parsed:
            if x.isin not in seen:           # same ISIN twice -> keep first (no double count)
                seen.add(x.isin)
                holdings.append(x)
    if not holdings:
        raise ValueError(f"No ICICI equity or Zerodha MF sheet recognised in {path.name}")
    return holdings
