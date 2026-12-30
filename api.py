"""Flask API: score payments and find rings."""

import json

import pandas as pd
from flask import Flask, Response, g, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Histogram, generate_latest
from werkzeug.exceptions import HTTPException

import cases
import config
from fraud_detector import load_model, score
from graph_engine import crime_rings
from security import Security

MAX_ROWS = 5000
FIELDS = ["sourceAccount", "targetAccount", "amount", "timestamp"]


def read_payments():
    body = request.get_json(silent=True)
    rows = body.get("transactions") if isinstance(body, dict) else None
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
        raise ValueError("Send a list called 'transactions'")
    if len(rows) > MAX_ROWS:
        raise ValueError(f"Send at most {MAX_ROWS} transactions")
    df = pd.DataFrame(rows)
    missing = [f for f in FIELDS if f not in df]
    if missing:
        raise ValueError(f"Missing fields: {', '.join(missing)}")
    df = df[FIELDS + (["messageId"] if "messageId" in df else [])]
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce", utc=True, format="mixed").dt.tz_localize(None)
    if df[FIELDS].isna().any().any() or not df["amount"].between(0, 1e15, inclusive="neither").all():
        raise ValueError("Each transaction needs two accounts, an amount above 0 and a valid timestamp")
    for name in ("sourceAccount", "targetAccount"):
        df[name] = df[name].astype(str).str.strip().str.upper()
    return df


def create_app(security=None, bundle=None):
    app = Flask(__name__, static_url_path="")
    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
    security = security or Security()
    bundle = bundle or load_model()
    limiter = Limiter(get_remote_address, app=app, default_limits=["60/minute"], storage_uri="memory://")
    registry = CollectorRegistry()
    scored = Counter("payments_scored", "Payments scored", ["level"], registry=registry)
    latency = Histogram("scoring_seconds", "Time to score one request", registry=registry)

    @app.errorhandler(ValueError)
    def bad_input(error):
        return jsonify({"error": str(error)}), 400

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify({"error": error.description}), error.code

    @app.after_request
    def protect(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'")
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/")
    def screen():
        return app.send_static_file("index.html")

    @app.get("/api/v1/health")
    @limiter.exempt
    def health():
        return jsonify({"status": "healthy", "model_loaded": bundle is not None,
                        "login_ready": bool(security.password_hash)})

    @app.get("/metrics")
    @limiter.exempt
    def metrics():
        return Response(generate_latest(registry), content_type=CONTENT_TYPE_LATEST)

    @app.post("/api/v1/auth/login")
    @limiter.limit("5/minute")
    def login():
        body = request.get_json(silent=True)
        body = body if isinstance(body, dict) else {}
        token = security.login(body.get("username"), body.get("password"))
        if token is None:
            return jsonify({"error": "Wrong username or password"}), 401
        return jsonify({"token": token, "token_type": "Bearer"})

    @app.post("/api/v1/fraud/detect-batch")
    @security.required
    def detect():
        payments = read_payments()
        with latency.time():
            result, _ = score(payments, bundle)
        for level, count in result["RiskLevel"].value_counts().items():
            scored.labels(level).inc(count)
        return Response('{"results": %s}' % result.to_json(orient="records", date_format="iso"),
                        content_type="application/json")

    @app.post("/api/v1/rings/detect")
    @security.required
    def rings():
        payments = read_payments()
        _, cycles = score(payments)
        found = crime_rings(payments, cycles)
        return jsonify({"ring_count": len(found), "rings": found})

    @app.get("/api/v1/alerts")
    @limiter.limit("300/minute")
    @security.required
    def alerts():
        page = request.args.get("page", 1, type=int)
        if not 1 <= page <= 1_000_000:
            raise ValueError("The page must be 1 or more")
        found = cases.find(request.args.get("status"), request.args.get("source"),
                           request.args.get("q", "").strip(), page, request.args.get("risk"))
        return jsonify({**found, "counts": cases.counts()})

    @app.get("/api/v1/alerts/<alert_id>")
    @limiter.limit("300/minute")
    @security.required
    def alert(alert_id):
        found = cases.get(alert_id)
        return jsonify(found) if found else (jsonify({"error": "There is no alert with this ID"}), 404)

    @app.post("/api/v1/alerts/<alert_id>/decision")
    @limiter.limit("300/minute")
    @security.required
    def decision(alert_id):
        body = request.get_json(silent=True)
        body = body if isinstance(body, dict) else {}
        if not cases.decide(alert_id, g.user, body.get("status"), body.get("note")):
            return jsonify({"error": "There is no alert with this ID"}), 404
        return jsonify(cases.get(alert_id))

    @app.get("/api/v1/summary")
    @security.required
    def summary():
        path = config.OUTPUT_DIR / "summary.json"
        if not path.exists():
            return jsonify({"error": "Run process_v4.py first"}), 404
        return jsonify(json.loads(path.read_text()))

    return app
