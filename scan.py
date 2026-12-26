"""Score a file with a trained model and save the suspicious payments as alerts.

Bank payments:         python scan.py ibm [file]
Bitcoin transactions:  python scan.py bitcoin [folder]
Files for Tableau:     python scan.py export
"""

import argparse
import csv
import logging
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

import cases
import config
import elliptic_train
import ibm_train
import tableau_dashboard
from ibm_data import load_ibm
from ibm_features import FEATURES, build

log = logging.getLogger(__name__)
NEARBY = 10  # earlier payments to show for each account


def load_bundle(name, command):
    path = config.MODEL_PATH.with_name(name)
    if not path.exists():
        raise SystemExit(f"There is no model yet. Run this command first: python {command}")
    return joblib.load(path)


def nearby(source, target, picks):
    """For each picked row, the latest earlier rows of its two accounts. Rows must be in time order."""
    accounts = np.unique(np.concatenate([source[picks], target[picks]]))
    rows = np.flatnonzero(np.isin(source, accounts) | np.isin(target, accounts))
    pairs = pd.DataFrame({"account": np.concatenate([source[rows], target[rows]]), "row": np.tile(rows, 2)})
    lists = {a: np.unique(r) for a, r in pairs.groupby("account")["row"]}
    result = []
    for pick in picks:
        found = set()
        for account in (source[pick], target[pick]):
            mine = lists[account]
            end = np.searchsorted(mine, pick)
            found.update(mine[max(0, end - NEARBY):end].tolist())
        result.append(sorted(found))
    return result


def bank_reasons(x):
    """Facts about a payment in plain words. They help the analyst, but they are not the model's own logic."""
    facts = [
        (x["cycle"] > 0, f"The money can come back to its first account in {x['cycle']:.0f} steps."),
        (x["scatter_gather"] >= 2, f"{x['scatter_gather'] + 1:.0f} accounts with the same payer paid this receiver."),
        (x["gather_scatter"] >= 5, f"The sender got money from {x['s_fan_in']:.0f} accounts and paid {x['fan_out']:.0f} accounts."),
        (x["fan_out"] >= 10, f"The sender paid {x['fan_out']:.0f} different accounts before."),
        (x["fan_in"] >= 10, f"The receiver got money from {x['fan_in']:.0f} different accounts before."),
        (abs(x["passed_on"]) < 0.1, f"The sender got almost the same amount {x['wait'] / 60:.0f} hours before."),
        (x["vs_usual"] > np.log(5), f"The amount is {np.exp(x['vs_usual']):,.0f} times the usual amount of the sender."),
        (x["s_sent_1d"] >= 20, f"The sender made {x['s_sent_1d']:.0f} payments in one day."),
        (x["changed_currency"] == 1, "The payment changes currency."),
        (x["pair_before"] == 0, "This is the first payment between these two accounts."),
    ]
    return [text for true, text in facts if true]


def scan_ibm(path, bundle, since=None):
    if "rates" not in bundle:
        raise SystemExit("This model is too old for a scan. Run this command first: python ibm_train.py")
    df = load_ibm(path, last_day=None, rates=bundle["rates"], categories=bundle["categories"])
    # Payments before this time trained the model, so their scores would look too good.
    keep = np.flatnonzero(df["time"] >= (since or bundle["test_start"]))
    if not len(keep):
        raise SystemExit("All payments in this file are before the start time. Use --since to select an earlier time")
    log.info("Scoring %d payments", len(keep))
    X = build(df, keep)
    scores = bundle["model"].predict_proba(X)[:, 1]
    hits = np.flatnonzero(scores >= bundle["cutoff"])
    picks = keep[hits]
    if not len(picks):
        return []
    groups = nearby(df["source"].to_numpy(), df["target"].to_numpy(), picks)
    lines, dollars = df["row"].to_numpy(), df["amount"].to_numpy()

    needed = {int(lines[r]) for r in picks} | {int(lines[r]) for group in groups for r in group}
    with open(path, newline="") as file:
        next(file)
        raw = {i: row for i, row in enumerate(csv.reader(file)) if i in needed}

    def payment(r):
        time, from_bank, sender, to_bank, receiver, _, _, paid, currency, form = raw[int(lines[r])][:10]
        return {"happened_at": time.replace("/", "-").replace(" ", "T"), "sender": f"{from_bank}-{sender}",
                "receiver": f"{to_bank}-{receiver}", "amount": float(paid), "currency": currency, "type": form}

    alerts = []
    for hit, pick, group in zip(hits, picks, groups):
        main = payment(pick)
        reasons = [f"Payment type: {main.pop('type')}.", *bank_reasons(dict(zip(FEATURES, X[hit].tolist())))]
        alerts.append({**main, "source": "bank", "ref": str(lines[pick] + 2), "amount_usd": float(dollars[pick]),
                       "score": float(scores[hit]), "reasons": reasons, "related": [payment(r) for r in group]})
    return alerts


def scan_bitcoin(folder, bundle, since=None):
    X, step, _ = elliptic_train.load_elliptic(folder)
    keep = step >= (since or elliptic_train.VALIDATION_END + 1)
    X, step = X[keep], step[keep]
    if X.empty:
        raise SystemExit("All transactions are before the start time step. Use --since to select an earlier step")
    log.info("Scoring %d transactions", len(X))
    scores = bundle["model"].predict_proba(X[bundle["features"]])[:, 1]
    hits = np.flatnonzero(scores >= bundle["cutoff"])
    links = pd.read_csv(Path(folder) / "txs_edgelist.csv")
    ids = set(X.index[hits])
    links = links[links["txId1"].isin(ids) | links["txId2"].isin(ids)]
    linked = {}
    for a, b in links.itertuples(index=False):
        for one in {a, b} & ids:
            linked.setdefault(one, []).append({"sender": f"Transaction {a}", "receiver": f"Transaction {b}"})

    alerts = []
    for hit in hits:
        x, tx = X.iloc[hit], X.index[hit]
        total = x.get("total_BTC", np.nan)
        reasons = [f"Links in: {x['links_in']:.0f}. Links out: {x['links_out']:.0f}.",
                   f"Transactions in its connected group: {x['group_size']:,.0f}."]
        if x.get("num_output_addresses", 0) >= 10:
            reasons.append(f"It pays {x['num_output_addresses']:.0f} addresses.")
        alerts.append({"source": "bitcoin", "ref": str(tx), "happened_at": f"Time step {step[hit]}",
                       "amount": None if np.isnan(total) else float(total), "currency": "Bitcoin",
                       "score": float(scores[hit]), "reasons": reasons, "related": linked.get(tx, [])[:2 * NEARBY]})
    return alerts


def sample_alerts(scored):
    """Alerts from the main pipeline. Without a model, the rules select them."""
    alerts = []
    for source, part in scored.groupby("datasetSource"):
        part = part.sort_values("timestamp", kind="stable").reset_index(drop=True)
        by_model = part["ModelFlag"].notna().all()
        flagged = part["ModelFlag"].astype(bool) if by_model else part["RiskScore"] >= config.RISK_HIGH_MIN
        picks = np.flatnonzero(flagged)
        if not len(picks):
            continue

        def payment(r):
            row = part.iloc[r]
            return {"happened_at": row["timestamp"].isoformat(timespec="minutes"), "sender": row["sourceAccount"],
                    "receiver": row["targetAccount"], "amount": float(row["amount"]), "currency": "US Dollar"}

        groups = nearby(part["sourceAccount"].to_numpy(str), part["targetAccount"].to_numpy(str), picks)
        for pick, group in zip(picks, groups):
            row, main = part.iloc[pick], payment(pick)
            facts = [f"Rule: {fact}." for fact in row["Reasons"].split(", ") if fact]
            alerts.append({**main, "source": source, "ref": row["messageId"], "amount_usd": main["amount"],
                           "score": float(row["ModelScore"] if by_model else row["RiskScore"] / 100),
                           "reasons": facts, "related": [payment(r) for r in group]})
    return alerts


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["ibm", "bitcoin", "export"])
    parser.add_argument("path", nargs="?", type=Path)
    parser.add_argument("--since", help="first date (ibm) or first time step (bitcoin) to scan")
    args = parser.parse_args()
    if args.what == "ibm":
        alerts = scan_ibm(args.path or ibm_train.FOLDER / "HI-Small_Trans.csv",
                          load_bundle("ibm_model.joblib", "ibm_train.py"),
                          pd.Timestamp(args.since) if args.since else None)
    elif args.what == "bitcoin":
        alerts = scan_bitcoin(args.path or elliptic_train.FOLDER, load_bundle("elliptic_model.joblib", "elliptic_train.py"),
                              int(args.since) if args.since else None)
    if args.what != "export":
        print(f"{len(alerts)} suspicious, {cases.save(alerts)} new alerts")
    cases.export_tables()
    print(f"Tableau dashboard: {tableau_dashboard.build()}")


if __name__ == "__main__":
    main()
