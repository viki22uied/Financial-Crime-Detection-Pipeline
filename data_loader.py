"""Load four kinds of CSV files and put them in one table."""

import hashlib
import logging
from pathlib import Path

import pandas as pd

log = logging.getLogger(__name__)
START = pd.Timestamp("2024-01-01")
COLUMNS = ["messageId", "timestamp", "sourceAccount", "targetAccount", "amount",
           "type", "isFraud", "datasetSource"]


def identify(columns, filename):
    """Recognise a file by its columns. The name only separates the two payment types."""
    columns = set(columns)
    if {"step", "amount", "nameOrig", "nameDest"} <= columns:
        name = filename.lower()
        return "mobile_money" if "mobile" in name or "momo" in name else "online_payments"
    if {"date", "amount", "entity"} <= columns:
        return "fincen_mortgage"
    if "LIMIT_BAL" in columns:
        return "credit_card"
    return None


def clean(df, source, filename):
    """Turn one file into the shared columns. Bad rows are dropped and counted."""
    out = pd.DataFrame(index=df.index)
    if source in ("online_payments", "mobile_money"):
        out["timestamp"] = START + pd.to_timedelta(pd.to_numeric(df["step"], errors="coerce"), unit="h")
        for new, old in (("sourceAccount", "nameOrig"), ("targetAccount", "nameDest")):
            out[new] = df[old].astype("string").str.strip().str.upper().replace("", pd.NA)
        out["amount"] = pd.to_numeric(df["amount"], errors="coerce")
        out["type"] = df["type"].astype("string").str.upper() if "type" in df else "TRANSFER"
        out["isFraud"] = pd.to_numeric(df["isFraud"], errors="coerce") if "isFraud" in df else pd.NA
        needed = ["timestamp", "sourceAccount", "targetAccount", "amount"]
    elif source == "fincen_mortgage":
        # Reports about one company. There is no second account and no label.
        out["timestamp"] = pd.to_datetime(df["date"], errors="coerce")
        out["sourceAccount"] = df["entity"].astype("string").str.strip().str.upper()
        out["targetAccount"] = pd.NA
        out["amount"] = pd.to_numeric(df["amount"], errors="coerce")
        out["type"], out["isFraud"] = "MORTGAGE_REPORT", pd.NA
        needed = ["timestamp", "sourceAccount", "amount"]
    else:
        # Credit limits. Not paying a card is not fraud, so there is no label.
        ids = df["ID"] if "ID" in df else pd.Series(df.index, index=df.index)
        out["timestamp"] = pd.NaT
        out["sourceAccount"] = "CARD_" + ids.astype("string")
        out["targetAccount"] = pd.NA
        out["amount"] = pd.to_numeric(df["LIMIT_BAL"], errors="coerce")
        out["type"], out["isFraud"] = "CREDIT_LIMIT", pd.NA
        needed = ["sourceAccount", "amount"]

    good = out[needed].notna().all(axis=1) & (out["amount"] > 0)
    if (~good).any():
        log.warning("%s: dropped %d bad rows", filename, (~good).sum())
    out = out[good].copy()
    out["isFraud"] = out["isFraud"].astype("Int64")
    out["datasetSource"] = source
    out["messageId"] = [hashlib.sha256(f"{filename}:{i}".encode()).hexdigest()[:16] for i in out.index]
    return out[COLUMNS]


def load(raw_dir):
    parts = []
    for path in sorted(Path(raw_dir).glob("*.csv")):
        df = pd.read_csv(path)
        source = identify(df.columns, path.name)
        if source is None:
            log.warning("%s: unknown columns, skipped", path.name)
            continue
        df = df.drop_duplicates()
        parts.append(clean(df, source, path.name))
        log.info("%s: %d rows as %s", path.name, len(parts[-1]), source)
    if not parts:
        raise FileNotFoundError(f"No usable CSV files in {raw_dir}")
    table = pd.concat(parts, ignore_index=True)
    table["timestamp"] = pd.to_datetime(table["timestamp"])
    return table
