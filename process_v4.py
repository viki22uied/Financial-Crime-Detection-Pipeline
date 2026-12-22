#!/usr/bin/env python3
"""Main pipeline: load the CSV files, find rings, score payments, export for Tableau."""

import json
import logging

import pandas as pd

import config
from data_loader import load
from fraud_detector import load_model, score
from graph_engine import account_metrics, crime_rings
from hyper_export import export

log = logging.getLogger(__name__)


def run():
    table = load(config.RAW_DIR)
    payments = table[table["targetAccount"].notna()]
    if payments.empty:
        raise ValueError("No payments between two accounts were found")
    bundle = load_model()
    if bundle is None:
        log.warning("No trained model yet. Run: python fraud_detector.py. Using the rules only.")

    # Accounts from different sources are not linked, so score each one alone.
    scored, rings = [], []
    for source, part in payments.groupby("datasetSource"):
        part = part.reset_index(drop=True)
        result, cycles = score(part, bundle)
        scored.append(result)
        rings += [{"datasetSource": source, **{k: v for k, v in ring.items() if k != "rows"}}
                  for ring in crime_rings(part, cycles)]
    scored = pd.concat(scored, ignore_index=True)
    others = table[table["targetAccount"].isna()].reset_index(drop=True)

    accounts = account_metrics(payments)
    members = {a for ring in rings for a in ring["accounts"]}
    accounts["in_crime_ring"] = accounts["accountId"].isin(members)

    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    tables = {"transactions": scored, "accounts": accounts}
    if len(others):
        tables["other_records"] = others
    hyper = []
    for name, df in tables.items():
        df.to_csv(config.OUTPUT_DIR / f"{name}.csv", index=False)
        if export(df, config.HYPER_DIR / f"{name}.hyper", name):
            hyper.append(name)
    (config.OUTPUT_DIR / "rings.json").write_text(json.dumps(rings, indent=2))

    summary = {"payments": len(scored), "other_records": len(others), "accounts": len(accounts),
               "rings": len(rings), "hyper_files": hyper,
               "risk_levels": scored["RiskLevel"].value_counts().to_dict(),
               "model_flags": int(scored["ModelFlag"].sum()) if bundle else None}
    (config.OUTPUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    print(json.dumps(run(), indent=2))


if __name__ == "__main__":
    main()
