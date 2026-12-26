import numpy as np
import pandas as pd
import pytest

from elliptic_train import GRAPH, TRAIN_END, VALIDATION_END, load_elliptic, run


def write(folder, features, classes, links):
    pd.DataFrame(features).to_csv(folder / "txs_features.csv", index=False)
    pd.DataFrame(classes).to_csv(folder / "txs_classes.csv", index=False)
    pd.DataFrame(links, columns=["txId1", "txId2"]).to_csv(folder / "txs_edgelist.csv", index=False)


def test_loader_and_graph_features(tmp_path):
    ids = [10, 11, 12, 13]
    write(tmp_path, {"txId": ids, "Time step": [1, 1, 1, 2], "a": [1.0, 2.0, None, 4.0]},
          {"txId": ids[::-1], "class": [3, 2, 2, 1]}, [(10, 11), (10, 12)])  # classes in another sequence
    X, step, y = load_elliptic(tmp_path)
    assert y.tolist() == [1, 0, 0, -1] and step.tolist() == [1, 1, 1, 2]
    assert "Time step" not in X
    assert X[GRAPH].to_numpy().tolist() == [[0, 2, 3], [1, 0, 3], [1, 0, 3], [0, 0, 1]]
    write(tmp_path, {"txId": ids, "Time step": 1, "a": 1.0}, {"txId": ids, "class": 1}, [(10, 99)])
    with pytest.raises(ValueError):
        load_elliptic(tmp_path)


def test_elliptic_training(tmp_path):
    rng = np.random.default_rng(0)
    n = 4900
    step = np.repeat(np.arange(1, 50), n // 49)
    kind = rng.choice([1, 2, 3], n, p=[0.1, 0.5, 0.4])
    write(tmp_path, {"txId": np.arange(n), "Time step": step, "a": (kind == 1) * 3 + rng.normal(0, 0.5, n),
                     "b": rng.normal(size=n)}, {"txId": np.arange(n), "class": kind}, [(0, 1)])
    bundle = run(tmp_path)
    metrics, test = bundle["metrics"], (step > VALIDATION_END) & (kind != 3)
    assert TRAIN_END < VALIDATION_END and metrics["test_rows"] == test.sum()  # no unknown labels
    assert metrics["test"]["f1"] > 0.95 and list(metrics["test_by_time_step"]) == list(range(35, 50))
