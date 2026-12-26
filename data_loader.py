"""Load payment CSV files and put them in one table."""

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
    return None


def clean(df, source, filename):
    """Turn one file into the shared columns. Bad rows are dropped and counted."""
    out = pd.DataFrame(index=df.index)
    out["timestamp"] = START + pd.to_timedelta(pd.to_numeric(df["step"], errors="coerce"), unit="h")
    for new, old in (("sourceAccount", "nameOrig"), ("targetAccount", "nameDest")):
        out[new] = df[old].astype("string").str.strip().str.upper().replace("", pd.NA)
    out["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    out["type"] = df["type"].astype("string").str.upper() if "type" in df else "TRANSFER"
    out["isFraud"] = pd.to_numeric(df["isFraud"], errors="coerce") if "isFraud" in df else pd.NA

    good = out[["timestamp", "sourceAccount", "targetAccount", "amount"]].notna().all(axis=1) & (out["amount"] > 0)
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
    return pd.concat(parts, ignore_index=True)
