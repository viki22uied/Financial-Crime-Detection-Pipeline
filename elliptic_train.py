"""Train and test on the Elliptic++ Bitcoin transactions.

Run:  python elliptic_train.py
"""

import json
import logging
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import average_precision_score

import config
from fraud_detector import best_cutoff
from ibm_train import caught_at_top, quality

log = logging.getLogger(__name__)
FOLDER = config.RAW_DIR / "elliptic"
TRAIN_END, VALIDATION_END = 29, 34  # the paper also starts the test at time step 35
GRAPH = ["links_in", "links_out", "group_size"]


def load_elliptic(folder):
    """Return (features, time step, label). The label is 1 illicit, 0 licit, -1 unknown."""
    folder = Path(folder)
    names = pd.read_csv(folder / "txs_features.csv", nrows=0).columns
    X = pd.read_csv(folder / "txs_features.csv", dtype={name: "float32" for name in names[1:]}).set_index("txId")
    if (folder / "txs_classes.csv").exists():
        classes = pd.read_csv(folder / "txs_classes.csv").set_index("txId")["class"].reindex(X.index)
    else:
        classes = pd.Series(3, index=X.index)  # new data has no labels
    if classes.isna().any():
        raise ValueError(f"{classes.isna().sum()} transactions are not in txs_classes.csv")
    step = X.pop("Time step").to_numpy("int64")
    links = pd.read_csv(folder / "txs_edgelist.csv")
    graph = graph_features(X.index, links["txId1"], links["txId2"])
    X = pd.concat([X, pd.DataFrame(graph, index=X.index, columns=GRAPH)], axis=1)
    return X, step, classes.map({1: 1, 2: 0, 3: -1}).to_numpy("int64")


def graph_features(ids, sources, targets):
    """Links in, links out and the size of the connected group of each transaction."""
    a, b = ids.get_indexer(sources), ids.get_indexer(targets)
    if (a < 0).any() or (b < 0).any():
        raise ValueError("The link file has transactions that are not in the feature file")
    n = len(ids)
    group = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(n, n)), directed=False)[1]
    return np.column_stack([np.bincount(b, minlength=n), np.bincount(a, minlength=n),
                            np.bincount(group)[group]]).astype("float32")


def models():
    return {
        "random forest": RandomForestClassifier(300, n_jobs=-1, random_state=0),
        "random forest, equal classes": RandomForestClassifier(
            300, min_samples_leaf=3, class_weight="balanced_subsample", n_jobs=-1, random_state=0),
        "gradient boosting": HistGradientBoostingClassifier(
            learning_rate=0.05, max_iter=300, max_leaf_nodes=31, l2_regularization=10.0, max_features=0.4,
            early_stopping=False, random_state=0),
    }


def by_time_step(step, y, scores, cutoff):
    return {int(s): {"illicit": int(y[step == s].sum()), **quality(y[step == s], scores[step == s], cutoff)}
            for s in np.unique(step)}


def select(X, step, y):
    """Fit each model on the training steps and select the best one on the validation steps."""
    train = (y >= 0) & (step <= TRAIN_END)
    val = (y >= 0) & (step > TRAIN_END) & (step <= VALIDATION_END)
    source = [name for name in X.columns if name not in GRAPH]
    results, best = {}, None
    for features, columns in (("source features", source), ("source and graph features", list(X.columns))):
        for name, model in models().items():
            model.fit(X.loc[train, columns], y[train])
            scores = model.predict_proba(X.loc[val, columns])[:, 1]
            cutoff = best_cutoff(y[val], scores)
            ap = average_precision_score(y[val], scores)
            results[f"{name}, {features}"] = quality(y[val], scores, cutoff)
            log.info("%s, %s: %s", name, features, results[f"{name}, {features}"])
            if best is None or ap > best[0]:
                best = ap, f"{name}, {features}", model, columns, cutoff
    return best[1:], results


def run(folder):
    X, step, y = load_elliptic(folder)
    (name, model, columns, cutoff), validation = select(X, step, y)
    test = (y >= 0) & (step > VALIDATION_END)
    scores = model.predict_proba(X.loc[test, columns])[:, 1]
    metrics = {
        "model": name, "test_rows": int(test.sum()), "test_illicit_rows": int(y[test].sum()),
        "test": quality(y[test], scores, cutoff),
        "test_illicit_caught": caught_at_top(y[test], scores),
        "test_by_time_step": by_time_step(step[test], y[test], scores, cutoff),
        "validation": validation,
    }
    return {"model": model, "cutoff": cutoff, "features": columns, "metrics": metrics}


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    bundle = run(FOLDER)
    folder = config.MODEL_PATH.parent
    folder.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, folder / "elliptic_model.joblib")
    text = json.dumps(bundle["metrics"], indent=2)
    (folder / "elliptic_metrics.json").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
