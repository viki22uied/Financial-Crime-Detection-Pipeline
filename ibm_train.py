"""Train and test on the IBM payments.

Run:  python ibm_train.py
"""

import json
import logging
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, f1_score

import config
from fraud_detector import best_cutoff, report
from ibm_data import load_ibm
from ibm_features import FEATURES, GROUPS, build

log = logging.getLogger(__name__)
FOLDER = config.RAW_DIR / "ibm"
HONEST_KEPT = 0.2  # share of honest training payments used, so training fits in 8 GB of memory


def split_points(time):
    """Row numbers where validation and test start: 60% and 80%, never inside one minute."""
    return [int(np.searchsorted(time, time[int(len(time) * share)])) for share in (0.6, 0.8)]


def read_patterns(patterns_path, payments_path):
    """Return {row in the payments file: pattern name}. Not all laundering has a pattern."""
    names, name = {}, None
    for line in Path(patterns_path).read_text().splitlines():
        if line.startswith("BEGIN"):
            name = line.split(" - ")[1].split(":")[0].strip()
        elif line and not line.startswith("END"):
            names[line] = name
    with open(payments_path) as file:
        next(file)
        return {row: names[line.rstrip()] for row, line in enumerate(file) if line.rstrip() in names}


def fit(X, y, features=FEATURES):
    model = HistGradientBoostingClassifier(
        learning_rate=0.05, max_iter=300, max_leaf_nodes=31, min_samples_leaf=50, l2_regularization=10.0,
        max_features=0.4, early_stopping=False, random_state=0,
        categorical_features=[i for i, name in enumerate(features) if name in ("format", "currency")])
    return model.fit(X, y)


def quality(y, scores, cutoff):
    return {**report(y, scores, cutoff), "f1": round(float(f1_score(y, scores >= cutoff)), 3)}


def caught_at_top(y, scores, sizes=(100, 1000)):
    """How many of the highest scored payments are laundering."""
    best = np.argsort(-scores, kind="stable")
    return {f"top_{n}": int(y[best[:n]].sum()) for n in sizes}


def caught_by_pattern(rows, y, flagged, patterns):
    result = {}
    for row, hit in zip(rows[y == 1], flagged[y == 1]):
        entry = result.setdefault(patterns.get(int(row), "NO PATTERN"), {"laundering": 0, "caught": 0})
        entry["laundering"] += 1
        entry["caught"] += int(hit)
    return dict(sorted(result.items()))


def run(payments_path, patterns_path):
    df = load_ibm(payments_path)
    y, rows = df["isFraud"].to_numpy(), df["row"].to_numpy()
    first, second = split_points(df["time"].to_numpy())
    sample = np.random.default_rng(0).random(first) < HONEST_KEPT
    keep = np.concatenate([np.flatnonzero((y[:first] == 1) | sample), np.arange(first, len(df))])
    # A new file must get the same codes and rates, and scans start after the validation part.
    saved = {"rates": df.attrs["rates"], "test_start": df["time"].iloc[second],
             "categories": {"paid_currency": list(df["currency"].cat.categories),
                            "format": list(df["format"].cat.categories)}}
    log.info("Building features for %d payments", len(df))
    X = build(df, keep)
    del df
    test_size = len(y) - second
    y, rows, val, test = y[keep], rows[keep], len(keep) - (len(y) - first), len(keep) - test_size
    X_train, X_val, X_test = X[:val], X[val:test], X[test:]
    y_train, y_val, y_test = y[:val], y[val:test], y[test:]

    log.info("Training on %d payments", val)
    # What each group adds is measured on validation, so the test part stays unused until the end.
    groups, names = {}, []
    for group, added in GROUPS.items():
        names = names + added
        places = [FEATURES.index(name) for name in names]
        model = fit(X_train[:, places], y_train, names)
        scores = model.predict_proba(X_val[:, places])[:, 1]
        cutoff = best_cutoff(y_val, scores)  # the last round has every feature, and is the final model
        groups[f"+ {group}"] = {"average_precision": round(float(average_precision_score(y_val, scores)), 3),
                                "f1": quality(y_val, scores, cutoff)["f1"]}
        log.info("%s %s", group, groups[f"+ {group}"])

    scores = model.predict_proba(X_test)[:, 1]
    metrics = {
        "test_rows": len(y_test), "test_laundering_rows": int(y_test.sum()),
        "test": quality(y_test, scores, cutoff),
        "test_laundering_caught": caught_at_top(y_test, scores),
        "test_by_pattern": caught_by_pattern(rows[test:], y_test, scores >= cutoff,
                                             read_patterns(patterns_path, payments_path)),
        "validation_by_feature_group": groups,
    }
    return {"model": model, "cutoff": cutoff, "features": FEATURES, "metrics": metrics, **saved}


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    bundle = run(FOLDER / "HI-Small_Trans.csv", FOLDER / "HI-Small_Patterns.txt")
    folder = config.MODEL_PATH.parent
    folder.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, folder / "ibm_model.joblib")
    text = json.dumps(bundle["metrics"], indent=2)
    (folder / "ibm_metrics.json").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
