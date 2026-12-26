import numpy as np
import pandas as pd
import pytest

from ibm_data import load_ibm
from ibm_features import FEATURES, build
from ibm_train import caught_at_top, caught_by_pattern, run, split_points

HEADER = ("Timestamp,From Bank,Account,To Bank,Account,Amount Received,Receiving Currency,"
          "Amount Paid,Payment Currency,Payment Format,Is Laundering\n")


@pytest.fixture
def ibm_file(tmp_path):
    path = tmp_path / "trans.csv"
    path.write_text(HEADER + "\n".join([
        "2022/09/02 10:00,010,A1,020,B1,50.00,US Dollar,50.00,US Dollar,ACH,0",
        "2022/09/01 00:20,010,A1,020,A1,200.00,US Dollar,100.00,Euro,Wire,0",   # 1 euro = 2 dollars
        "2022/09/10 23:59,020,A1,010,A1,10.00,Euro,10.00,Euro,ACH,1",
        "2022/09/11 00:00,020,B1,010,A1,10.00,Euro,10.00,Euro,ACH,1",           # too late
    ]) + "\n")
    return path


def test_ibm_loader(ibm_file):
    df = load_ibm(ibm_file)
    assert df["row"].tolist() == [1, 0, 2]                       # time order, late row removed
    assert df["amount"].tolist() == [200.0, 50.0, 20.0]          # all in dollars
    assert df["changed_currency"].tolist() == [True, False, False]
    first, second, third = df.itertuples()
    assert first.source != first.target                          # same number, different banks
    assert first.source == second.source == third.target and first.target == third.source


def payments(*rows):
    df = pd.DataFrame(rows, columns=["source", "target", "amount", "hour"])
    df["time"] = pd.Timestamp("2022-09-01") + pd.to_timedelta(df.pop("hour"), "h")
    return df.assign(format=pd.Categorical(["ACH"] * len(df)), currency=pd.Categorical(["US Dollar"] * len(df)),
                     changed_currency=False)


def table(df):
    return pd.DataFrame(build(df), columns=FEATURES)


def test_cycle_fan_and_scatter_gather():
    X = table(payments((0, 1, 100, 1), (1, 2, 90, 2), (2, 0, 80, 3)))
    assert X["cycle"].tolist() == [0, 0, 3] and X["chain"].tolist() == [0, 1, 2]
    assert X["passed_on"].iloc[1] == pytest.approx(np.log(91 / 101))
    # 0 pays 1, 2 and 3, then each of them pays 4
    X = table(payments((0, 1, 9, 1), (0, 2, 9, 2), (0, 3, 9, 3), (1, 4, 9, 4), (2, 4, 9, 5), (3, 4, 9, 6)))
    assert X["fan_out"].tolist()[:3] == [0, 1, 2] and X["fan_in"].tolist()[3:] == [0, 1, 2]
    assert X["scatter_gather"].tolist() == [0, 0, 0, 0, 1, 2]


def test_features_never_look_ahead():
    rng = np.random.default_rng(0)
    rows = sorted(zip(rng.integers(0, 12, 400), rng.integers(0, 12, 400), rng.uniform(1, 500, 400),
                      rng.integers(0, 200, 400)), key=lambda r: r[3])
    df = payments(*rows)
    cut = int((df["time"] < df["time"].iloc[250]).sum())
    pd.testing.assert_frame_equal(table(df).iloc[:cut], table(df.iloc[:cut]))


def test_features_match_a_slow_count():
    rng = np.random.default_rng(1)
    df = payments(*sorted(zip(rng.integers(0, 8, 200), rng.integers(0, 8, 200), rng.uniform(1, 500, 200),
                              rng.integers(0, 150, 200)), key=lambda r: r[3]))
    X = table(df)
    for i, row in df.iterrows():
        old = df[df["time"] < row["time"]]
        recent = old[old["time"] >= row["time"] - pd.Timedelta(days=4)]
        links = old[old["source"] != old["target"]]
        assert X["s_sent_4d"][i] == (recent["source"] == row["source"]).sum()
        assert X["t_log_got_4d"][i] == pytest.approx(
            np.log1p(recent.loc[recent["target"] == row["target"], "amount"].sum()), abs=1e-4)
        assert X["fan_in"][i] == links.loc[links["target"] == row["target"], "source"].nunique()
        assert X["back_to_payee"][i] == ((old["source"] == row["target"]) & (old["target"] == row["source"])).sum()


def test_split_keeps_each_minute_together():
    time = np.array([0, 1, 2, 3, 4, 5, 5, 5, 8, 9])
    assert split_points(time) == [5, 8]


def test_alert_counts():
    y, scores = np.array([1, 0, 1, 0]), np.array([0.9, 0.8, 0.7, 0.1])
    assert caught_at_top(y, scores, (1, 3)) == {"top_1": 1, "top_3": 2}
    assert caught_by_pattern(np.array([5, 6, 7, 8]), y, scores > 0.75, {5: "CYCLE"}) == {
        "CYCLE": {"laundering": 1, "caught": 1}, "NO PATTERN": {"laundering": 1, "caught": 0}}


def test_ibm_training(tmp_path):
    rng = np.random.default_rng(0)
    lines = []
    for i, minute in enumerate(np.sort(rng.integers(0, 9 * 1440, 6000))):
        bad = int(rng.random() < 0.05)
        when = pd.Timestamp("2022-09-01") + pd.Timedelta(minutes=int(minute))
        money = f"{rng.uniform(5000, 9000) if bad else rng.uniform(1, 5500):.2f},US Dollar"
        a, b = rng.integers(0, 300, 2)
        lines.append(f"{when:%Y/%m/%d %H:%M},01,A{a},02,B{b},{money},{money},{'ACH' if bad else 'Wire'},{bad}")
    (tmp_path / "trans.csv").write_text(HEADER + "\n".join(lines) + "\n")
    bad = [line for line in lines if line.endswith(",1")]
    (tmp_path / "patterns.txt").write_text(
        "BEGIN LAUNDERING ATTEMPT - FAN-OUT:  Max 2-degree\n" + "\n".join(bad) + "\nEND LAUNDERING ATTEMPT - FAN-OUT\n")
    metrics = run(tmp_path / "trans.csv", tmp_path / "patterns.txt")["metrics"]
    assert 1200 <= metrics["test_rows"] < 1210 and metrics["test"]["f1"] > 0.95
    assert metrics["test_by_pattern"]["FAN-OUT"]["laundering"] == metrics["test_laundering_rows"]
