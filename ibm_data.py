"""Load the IBM anti-money-laundering files (HI-Small) in a form that fits in memory."""

import logging
from pathlib import Path

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)
# 59% of the payments after this day are laundering (normally 0.1%), so the date would give the answer away.
LAST_DAY = pd.Timestamp("2022-09-10")
COLUMNS = ["time", "from_bank", "from_account", "to_bank", "to_account", "received", "received_currency",
           "paid", "paid_currency", "format", "isFraud"]
TEXT = ["from_bank", "from_account", "to_bank", "to_account", "received_currency", "paid_currency", "format"]


def usd_rates(df):
    """Dollars for one unit of each currency, from the payments that change currency."""
    names = sorted(set(df["paid_currency"].cat.categories) | set(df["received_currency"].cat.categories))
    rates = {"US Dollar": 1.0}
    for name in names:
        if name in rates:
            continue
        out = df[(df["paid_currency"] == name) & (df["received_currency"] == "US Dollar")]
        back = df[(df["paid_currency"] == "US Dollar") & (df["received_currency"] == name)]
        ratios = np.concatenate([out["received"] / out["paid"], back["paid"] / back["received"]])
        ratios = ratios[np.isfinite(ratios) & (ratios > 0)]
        if not len(ratios):
            raise ValueError(f"No exchange rate to US Dollar for {name}")
        rates[name] = float(np.median(ratios))
    return rates


def load_ibm(path, last_day=LAST_DAY, rates=None, categories=None):
    """Return payments in time order, with accounts as whole numbers.

    `row` is the line position in the file, so results can be traced back.
    `rates` and `categories` come from a trained model, so a new file gets the same codes.
    The label column can be absent. Then `isFraud` is -1.
    """
    types = {**{c: "category" for c in TEXT}, "received": "float64", "paid": "float64", "isFraud": "int8"}
    width = len(pd.read_csv(Path(path), nrows=0).columns)
    if width not in (len(COLUMNS) - 1, len(COLUMNS)):
        raise ValueError(f"The file must have {len(COLUMNS) - 1} columns and an optional label, but it has {width}")
    df = pd.read_csv(Path(path), header=0, names=COLUMNS[:width], dtype=types)
    if "isFraud" not in df:
        df["isFraud"] = np.int8(-1)
    df["time"] = pd.to_datetime(df["time"], format="%Y/%m/%d %H:%M")

    for column, known in (categories or {}).items():
        new = set(df[column].cat.categories) - set(known)
        if new:
            raise ValueError(f"The model does not know these values of {column}: {', '.join(sorted(new))}")
        df[column] = df[column].cat.set_categories(known)
    rates = rates or usd_rates(df)
    amount = df["paid"] * df["paid_currency"].map(rates).astype("float64")

    # The same account number can exist at two banks, so an account is bank + number.
    banks = pd.api.types.union_categoricals([df["from_bank"], df["to_bank"]]).codes.astype("int64")
    numbers = pd.api.types.union_categoricals([df["from_account"], df["to_account"]]).codes.astype("int64")
    accounts = pd.factorize(banks * (numbers.max() + 1) + numbers)[0].astype("int32")

    out = pd.DataFrame({
        "row": np.arange(len(df), dtype="int32"),
        "time": df["time"],
        "source": accounts[:len(df)],
        "target": accounts[len(df):],
        "amount": amount,
        "currency": df["paid_currency"],
        "format": df["format"],
        "changed_currency": df["paid_currency"].astype(str) != df["received_currency"].astype(str),
        "isFraud": df["isFraud"],
    })
    late = out["time"] >= last_day + pd.Timedelta(days=1) if last_day is not None else out["time"].isna()
    good = out["amount"] > 0
    log.info("%d payments, removed %d late (%d laundering) and %d without an amount", len(out),
             late.sum(), out.loc[late, "isFraud"].sum(), (~good & ~late).sum())
    out = out[good & ~late].sort_values("time", kind="stable").reset_index(drop=True)
    out.attrs["rates"] = rates
    return out
