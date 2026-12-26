"""Settings. Every value can be changed in a .env file."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
RAW_DIR = DATA_DIR / "raw"
OUTPUT_DIR = DATA_DIR / "output"
HYPER_DIR = DATA_DIR / "hyper_files"
CASES_DB = DATA_DIR / "cases.db"
MODEL_PATH = Path(os.getenv("MODEL_PATH", "models/fraud_model.joblib"))

# A ring is money that comes back to the first account within this time,
# where each step passes on a similar amount.
RING_MAX_HOURS = float(os.getenv("RING_MAX_HOURS", "72"))
RING_MAX_SIZE = int(os.getenv("RING_MAX_SIZE", "6"))
RING_MIN_KEPT = float(os.getenv("RING_MIN_KEPT", "0.8"))

RISK_CRITICAL_MIN = int(os.getenv("RISK_CRITICAL_MIN", "80"))
RISK_HIGH_MIN = int(os.getenv("RISK_HIGH_MIN", "60"))
RISK_MEDIUM_MIN = int(os.getenv("RISK_MEDIUM_MIN", "30"))
