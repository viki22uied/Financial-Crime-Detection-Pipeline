import json

import bcrypt
import pandas as pd
import pytest

import config
from api import create_app
from data_loader import clean, identify, load
from features import build, rule_scores
from fraud_detector import score, split_by_time, train
from generate_sample_data import main as make_data
from graph_engine import crime_rings, find_cycles
from security import Security


def payments(*rows):
    df = pd.DataFrame(rows, columns=["sourceAccount", "targetAccount", "amount", "hour"])
    df["timestamp"] = pd.Timestamp("2024-01-01") + pd.to_timedelta(df.pop("hour"), "h")
    return df


CIRCLE = [("A", "B", 1000, 1), ("B", "C", 950, 5), ("C", "A", 900, 9)]


@pytest.fixture(scope="module")
def raw(tmp_path_factory):
    folder = tmp_path_factory.mktemp("raw")
    make_data(folder)
    return folder


@pytest.fixture(scope="module")
def bundle(raw):
    return train(load(raw))


def test_circle_is_found():
    df = payments(*CIRCLE, ("A", "SHOP", 40, 3))
    cycles = find_cycles(df)
    assert cycles == [(0, 1, 2)]
    ring = crime_rings(df, cycles)[0]
    assert ring["accounts"] == ["A", "B", "C"] and ring["total_amount"] == 2850


@pytest.mark.parametrize("rows", [
    [("A", "B", 1000, 1), ("B", "A", 1000, 2)],                          # only two accounts
    [("A", "B", 1000, 9), ("B", "C", 950, 5), ("C", "A", 900, 1)],       # wrong order in time
    [("A", "B", 1000, 1), ("B", "C", 50, 5), ("C", "A", 50, 9)],         # amounts do not match
    [("A", "B", 1000, 1), ("B", "C", 950, 50), ("C", "A", 900, 100)],    # too slow
])
def test_ordinary_payments_are_not_circles(rows):
    assert find_cycles(payments(*rows)) == []


def test_features_ignore_the_label_and_later_payments():
    df = payments(*CIRCLE, ("D", "A", 10, 0))
    first, _ = build(df)
    pd.testing.assert_frame_equal(first, build(df.assign(isFraud=1))[0])
    later = pd.concat([df, payments(("A", "E", 5000, 500))], ignore_index=True)
    pd.testing.assert_frame_equal(first, build(later)[0].iloc[:4])
    assert rule_scores(first)[0].max() >= 50


def test_loader_drops_bad_rows_and_knows_each_file(raw):
    df = pd.DataFrame({"step": [1, 2, "x"], "amount": [10, -5, 3], "nameOrig": [" a ", "b", "c"],
                       "nameDest": ["d", "e", "f"], "isFraud": [0, 1, 0]})
    good = clean(df, "online_payments", "f.csv")
    assert good["sourceAccount"].tolist() == ["A"]
    assert identify(df.columns, "momo.csv") == "mobile_money" and identify(["a"], "x.csv") is None
    table = load(raw)
    assert table["datasetSource"].nunique() == 2 and table["messageId"].is_unique


def test_time_split_does_not_overlap(raw):
    table = load(raw)
    a, b, c = split_by_time(table)
    assert a["timestamp"].max() < b["timestamp"].min() and b["timestamp"].max() < c["timestamp"].min()
    assert len(a) + len(b) + len(c) == len(table)


def test_model_beats_rules_on_later_data(bundle):
    metrics = bundle["metrics"]
    assert metrics["model"]["average_precision"] > metrics["rules"]["average_precision"]
    assert metrics["model"]["average_precision"] > 0.9


def test_score_without_a_model_does_not_make_one_up():
    result, _ = score(payments(*CIRCLE))
    assert result["ModelScore"].isna().all() and result["in_crime_ring"].all()


def test_whole_pipeline(raw, tmp_path, monkeypatch, bundle):
    import process_v4
    monkeypatch.setattr(config, "RAW_DIR", raw)
    monkeypatch.setattr(config, "OUTPUT_DIR", tmp_path / "output")
    monkeypatch.setattr(config, "HYPER_DIR", tmp_path / "hyper")
    monkeypatch.setattr(config, "CASES_DB", tmp_path / "cases.db")
    monkeypatch.setattr(process_v4, "load_model", lambda: bundle)
    summary = process_v4.run()
    assert summary["new_alerts"] == summary["model_flags"] and process_v4.run()["new_alerts"] == 0
    assert summary["rings"] > 0 and summary["model_flags"] > 0
    assert json.loads((tmp_path / "output" / "summary.json").read_text()) == {**summary, "new_alerts": 0}
    from tableauhyperapi import Connection, HyperProcess, Telemetry
    with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU, parameters={"log_config": ""}) as hyper, \
            Connection(hyper.endpoint, str(tmp_path / "hyper" / "transactions.hyper")) as connection:
        assert connection.execute_scalar_query('SELECT COUNT(*) FROM "transactions"') == summary["payments"]


@pytest.fixture
def client(bundle):
    password = bcrypt.hashpw(b"long password", bcrypt.gensalt(4)).decode()
    return create_app(Security("s" * 40, "analyst", password), bundle).test_client()


def login(client):
    token = client.post("/api/v1/auth/login", json={"username": "analyst", "password": "long password"}).json["token"]
    return {"Authorization": f"Bearer {token}"}


def as_json(df):
    return {"transactions": json.loads(df.to_json(orient="records", date_format="iso"))}


def test_api(client):
    body = as_json(payments(*CIRCLE))
    assert client.get("/api/v1/health").json["model_loaded"]
    assert client.post("/api/v1/rings/detect", json=body).status_code == 401
    headers = login(client)
    assert client.post("/api/v1/rings/detect", json=body, headers=headers).json["ring_count"] == 1
    results = client.post("/api/v1/fraud/detect-batch", json=body, headers=headers).json["results"]
    assert len(results) == 3 and 0 <= results[0]["ModelScore"] <= 1
    assert b"payments_scored_total" in client.get("/metrics").data


@pytest.mark.parametrize("body", [None, [], {}, {"transactions": [1]}, {"transactions": [{"amount": 1}]},
                                  {"transactions": [{"sourceAccount": "A", "targetAccount": "B",
                                                     "amount": -1, "timestamp": "2024-01-01"}]}])
def test_api_rejects_bad_input(client, body):
    assert client.post("/api/v1/fraud/detect-batch", json=body, headers=login(client)).status_code == 400


def test_login_is_closed_until_it_is_set_up(client):
    assert client.post("/api/v1/auth/login", json={"username": "analyst", "password": "no"}).status_code == 401
    assert Security("s" * 40, "analyst", None).login("analyst", "") is None
