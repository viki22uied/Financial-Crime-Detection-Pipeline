import re
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
import pandas as pd
import pytest

import cases
import config
import tableau_dashboard
from api import create_app
from ibm_train import run
from scan import nearby, scan_ibm
from security import Security
from test_ibm import HEADER


@pytest.fixture(autouse=True)
def folders(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CASES_DB", tmp_path / "cases.db")
    monkeypatch.setattr(config, "OUTPUT_DIR", tmp_path / "output")
    monkeypatch.setattr(config, "HYPER_DIR", tmp_path / "hyper")


def alert(ref, score=0.9, sender="A", receiver="B"):
    return {"source": "bank", "ref": ref, "happened_at": "2022-09-01T10:00", "sender": sender, "receiver": receiver,
            "amount": 10.0, "currency": "Euro", "amount_usd": 11.0, "score": score, "reasons": ["One."], "related": []}


def test_alerts_keep_their_decisions_after_a_new_scan():
    assert cases.save([alert("1"), alert("2", 0.7), alert("3", sender="C", receiver="D")]) == 3
    first = cases.find(text="a")["alerts"][0]
    assert first["ref"] == "1" and first["level"] == "CRITICAL"
    assert [a["status"] for a in cases.get(first["id"])["same_accounts"]] == ["new"]
    high = cases.find(risk="HIGH")
    assert [a["ref"] for a in high["alerts"]] == ["2"] and high["total"] == 1
    assert high["levels"] == {"CRITICAL": 2, "HIGH": 1}
    for status, note in (("closed", "x"), ("dismissed", "  "), ("escalated", None)):
        with pytest.raises(ValueError):
            cases.decide(first["id"], "ann", status, note)
    assert cases.get(first["id"])["history"] == []
    assert cases.decide(first["id"], "ann", "escalated", "Looks like a ring")
    assert not cases.decide("none", "ann", "new")
    assert cases.save([alert("1", 0.65)]) == 0
    again = cases.get(first["id"])
    assert (again["status"], again["level"]) == ("escalated", "HIGH")
    assert (again["history"][0]["user"], again["history"][0]["note"]) == ("ann", "Looks like a ring")
    assert cases.counts()["status"] == {"new": 2, "investigating": 0, "escalated": 1, "dismissed": 0}
    cases.export_tables()
    assert len(pd.read_csv(config.OUTPUT_DIR / "alerts.csv")) == 3
    assert (config.HYPER_DIR / "alert_history.hyper").exists()


def test_alert_api():
    import bcrypt
    security = Security("s" * 40, "ann", bcrypt.hashpw(b"long password", bcrypt.gensalt(4)).decode())
    client = create_app(security, {"model": None}).test_client()
    cases.save([alert("1", sender="<b>")])
    assert client.get("/").status_code == 200 and "default-src 'self'" in client.get("/").headers["Content-Security-Policy"]
    assert client.get("/api/v1/alerts").status_code == 401
    login = {"Authorization": f"Bearer {security.login('ann', 'long password')}"}
    key = client.get("/api/v1/alerts?status=new", headers=login).json["alerts"][0]["id"]
    url = f"/api/v1/alerts/{key}/decision"
    assert client.post(url, json={"status": "dismissed"}).status_code == 401
    assert client.post(url, json={"status": "dismissed"}, headers=login).status_code == 400
    done = client.post(url, json={"status": "dismissed", "note": "Known customer", "user": "bob"}, headers=login)
    assert done.json["history"][0]["user"] == "ann"  # the user comes from the token
    assert client.get("/api/v1/alerts/none", headers=login).status_code == 404
    assert client.get("/api/v1/alerts?page=0", headers=login).status_code == 400


def test_nearby_uses_only_earlier_rows():
    source, target = np.array([1, 2, 5, 1, 1]), np.array([2, 3, 6, 9, 2])
    assert nearby(source, target, [3, 1]) == [[0], [0]]


def test_scan_of_a_new_file_without_labels(tmp_path):
    rng = np.random.default_rng(0)
    lines = []
    for minute in np.sort(rng.integers(0, 9 * 1440, 6000)):
        bad = int(rng.random() < 0.05)
        when = pd.Timestamp("2022-09-01") + pd.Timedelta(minutes=int(minute))
        money = f"{rng.uniform(5000, 9000) if bad else rng.uniform(1, 5500):.2f},US Dollar"
        a, b = rng.integers(0, 300, 2)
        lines.append(f"{when:%Y/%m/%d %H:%M},01,A{a},02,B{b},{money},{money},{'ACH' if bad else 'Wire'},{bad}")
    (tmp_path / "train.csv").write_text(HEADER + "\n".join(lines) + "\n")
    (tmp_path / "patterns.txt").write_text("")
    bundle = run(tmp_path / "train.csv", tmp_path / "patterns.txt")
    new = [HEADER.rsplit(",", 1)[0]] + [line[:-2].replace("2022/", "2024/") for line in lines]
    (tmp_path / "new.csv").write_text("\n".join(new) + "\n")
    alerts = scan_ibm(tmp_path / "new.csv", bundle)
    truth = {i + 2 for i, line in enumerate(lines) if line.endswith(",1")}
    found = {int(a["ref"]) for a in alerts}
    assert len(found & truth) > 0.9 * len(truth) and len(found - truth) < 0.1 * len(found)
    assert alerts[0]["sender"].startswith("01-A") and alerts[0]["happened_at"].startswith("2024-")
    (tmp_path / "odd.csv").write_text("\n".join(new).replace("Wire", "Gold"))
    with pytest.raises(ValueError, match="Gold"):
        scan_ibm(tmp_path / "odd.csv", bundle)


def test_the_tableau_dashboard_uses_only_known_fields():
    cases.save([alert("1"), alert("2", 0.7)])
    cases.export_tables()
    with zipfile.ZipFile(tableau_dashboard.build()) as file:
        assert "Data/Extracts/alerts.hyper" in file.namelist()
        book = ET.fromstring(file.read("command_center.twb"))
    assert set(tableau_dashboard.FIELDS) == set(cases.tables()["alerts"].columns)
    names = {sheet.get("name") for sheet in book.iter("worksheet")}
    assert names == {zone.get("name") for zone in book.iter("zone")} - {None}
    for sheet in book.iter("worksheet"):
        known = {c.get("name") for c in sheet.iter("column-instance")}
        used = re.findall(r"\[federated\.alerts\]\.(\[[^\]]+\])", ET.tostring(sheet, "unicode"))
        assert used and set(used) <= known
    pages = {page.get("name") for page in book.iter("dashboard")}
    for action in book.find("actions"):
        source = action.find("source")
        assert source.get("dashboard") in pages and source.get("worksheet") in names
        # An action must name its field, or it hides alerts and the analyst cannot see why.
        assert action.tag != "action" or "All%20alerts" in action.find("link").get("expression")
