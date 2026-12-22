"""Train, test and use the fraud model.

Train:  python fraud_detector.py
"""

import json
import logging

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, precision_recall_curve, precision_score, recall_score

import config
from data_loader import load
from features import FEATURES, build, rule_scores

log = logging.getLogger(__name__)


def labelled_payments(table):
    good = table["targetAccount"].notna() & table["isFraud"].notna()
    return table[good].sort_values("timestamp", kind="stable").reset_index(drop=True)


def split_by_time(df):
    """First 60% of the days to train, next 20% to pick the cut-off, last 20% to test.

    Features are built for each part on its own, so the training part never
    sees later payments.
    """
    start, length = df["timestamp"].min(), df["timestamp"].max() - df["timestamp"].min()
    first, second = start + 0.6 * length, start + 0.8 * length
    t = df["timestamp"]
    return df[t <= first], df[(t > first) & (t <= second)], df[t > second]


def best_cutoff(y, scores):
    precision, recall, cutoffs = precision_recall_curve(y, scores)
    f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-9)
    return float(cutoffs[f1[:-1].argmax()])


def report(y, scores, cutoff):
    flagged = scores >= cutoff
    return {"precision": round(float(precision_score(y, flagged, zero_division=0)), 3),
            "recall": round(float(recall_score(y, flagged, zero_division=0)), 3),
            "average_precision": round(float(average_precision_score(y, scores)), 3)}


def train(table):
    parts = split_by_time(labelled_payments(table))
    data = [(build(p)[0], p["isFraud"].to_numpy(int)) for p in parts]
    if any(y.sum() < 10 for _, y in data):
        raise ValueError("Each part needs at least 10 fraud rows")
    (X_train, y_train), (X_val, y_val), (X_test, y_test) = data
    model = HistGradientBoostingClassifier(
        learning_rate=0.05, max_iter=200, max_leaf_nodes=15, l2_regularization=1.0,
        early_stopping=False, random_state=0).fit(X_train, y_train)
    cutoff = best_cutoff(y_val, model.predict_proba(X_val)[:, 1])
    rules_val, rules_test = rule_scores(X_val)[0], rule_scores(X_test)[0]
    metrics = {
        "test_rows": len(y_test), "test_fraud_rows": int(y_test.sum()),
        "model": report(y_test, model.predict_proba(X_test)[:, 1], cutoff),
        "rules": report(y_test, rules_test, best_cutoff(y_val, rules_val)),
        "circles_only": report(y_test, X_test["in_ring"], 0.5),
    }
    return {"model": model, "cutoff": cutoff, "features": FEATURES, "metrics": metrics}


def load_model(path=None):
    """Return the saved model, or None. It never invents one."""
    path = path or config.MODEL_PATH
    return joblib.load(path) if path.exists() else None


def level(score):
    if score >= config.RISK_CRITICAL_MIN:
        return "CRITICAL"
    if score >= config.RISK_HIGH_MIN:
        return "HIGH"
    return "MEDIUM" if score >= config.RISK_MEDIUM_MIN else "LOW"


def score(payments, bundle=None):
    """Add the scores to a table of payments. Returns (table, circles)."""
    payments = payments.reset_index(drop=True)
    X, cycles = build(payments)
    result = payments.copy()
    result["RiskScore"], result["Reasons"] = rule_scores(X)
    result["RiskLevel"] = result["RiskScore"].map(level)
    result["in_crime_ring"] = X["in_ring"].astype(bool)
    result["ModelScore"] = np.nan
    result["ModelFlag"] = pd.Series(pd.NA, index=result.index, dtype="boolean")
    if bundle:
        chance = bundle["model"].predict_proba(X[bundle["features"]])[:, 1]
        result["ModelScore"] = chance
        result["ModelFlag"] = pd.array(chance >= bundle["cutoff"], dtype="boolean")
    return result, cycles


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    bundle = train(load(config.RAW_DIR))
    config.MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, config.MODEL_PATH)
    config.MODEL_PATH.with_name("metrics.json").write_text(json.dumps(bundle["metrics"], indent=2))
    print(json.dumps(bundle["metrics"], indent=2))


if __name__ == "__main__":
    main()
