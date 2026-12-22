# Financial Crime Detection Pipeline & Tableau Integration

Finds possible money-laundering rings in payment data, scores every payment, and saves the results for Tableau. It also has an API.

Created for a Financial Crime Detection hackathon.

## Features

- **Ring detection**: finds money that leaves an account and comes back through 2 or more others. It checks the time order and the amounts, so ordinary customers who are just connected are not flagged.
- **Fraud model**: gradient boosting (scikit-learn), tested on later payments it never saw.
- **Rule scores**: a 0 to 100 score with the reasons in plain words, to compare with the model.
- **Four file types**: online payments, mobile money, mortgage reports and credit cards. Only the first two have payments between accounts, so only those are scored.
- **Tableau**: saves `.hyper` and `.csv` files.
- **API**: login with a token, rate limits and Prometheus metrics.

## How It Works

```mermaid
graph TD
    A[CSV files] --> B[Clean and combine]
    B --> C[Find circles of money]
    C --> D[Build features]
    D --> E[Rule score]
    D --> F[Fraud model]
    E --> G[CSV and Tableau files]
    F --> G
    F --> H[API]
```

## Results

Measured on the **made-up sample data**. The model learns from the first 60% of the days. It picks its cut-off on the next 20%. The test uses the last 20%, which has 7,372 payments, and 191 of them are fraud.

| Method | Precision | Recall | Average precision |
|---|---|---|---|
| **Fraud model** | 0.969 | 0.806 | 0.970 |
| Rules | 0.840 | 0.880 | 0.832 |
| Circles only | 0.865 | 0.770 | 0.671 |

Real fraud is much harder to find, so do not expect these numbers on real data. The fraud label is used only to train and test. It is never used in a score.

## Quick Start

You need Python 3.10 or newer.

```bash
git clone https://github.com/viki22uied/Financial-Crime-Detection-Pipeline.git
cd Financial-Crime-Detection-Pipeline
python -m venv .venv
.venv\Scripts\activate          # Mac or Linux: source .venv/bin/activate
pip install -r requirements.txt

python generate_sample_data.py  # or put your own CSV files in data/raw
python fraud_detector.py        # train and test the model
python process_v4.py            # run the pipeline
```

The results are in `data/output` and `data/hyper_files`. The sample has about 37,000 payments and the pipeline takes about 5 seconds. Everything runs in memory, so very large files need a sample first.

### Your own files

| File | Needed columns |
|---|---|
| Online payments or mobile money | `step` (hours), `amount`, `nameOrig`, `nameDest`, and `isFraud` to train |
| Mortgage reports | `date`, `amount`, `entity` |
| Credit cards | `LIMIT_BAL` |

## Tableau

Open Tableau Desktop, choose **Connect > To a File > More**, and open `data/hyper_files/transactions.hyper`. Useful fields are `RiskScore`, `RiskLevel`, `in_crime_ring` and `ModelScore`. `accounts.hyper` has one row for each account.

## API

```bash
cp .env.example .env
python security.py              # copy the two lines it prints into .env
python main.py                  # http://localhost:5000
```

| Route | What it does |
|---|---|
| `POST /api/v1/auth/login` | Get a token with `username` and `password` |
| `POST /api/v1/fraud/detect-batch` | Score a list of payments |
| `POST /api/v1/rings/detect` | Find rings in a list of payments |
| `GET /api/v1/summary` | Summary of the last pipeline run |
| `GET /api/v1/health` | Is it running, and is the model loaded |
| `GET /metrics` | Numbers for Prometheus |

Send the token as `Authorization: Bearer <token>`. Example body:

```json
{"transactions": [
  {"sourceAccount": "A", "targetAccount": "B", "amount": 1000, "timestamp": "2024-01-01T10:00:00Z"},
  {"sourceAccount": "B", "targetAccount": "C", "amount": 950, "timestamp": "2024-01-01T14:00:00Z"},
  {"sourceAccount": "C", "targetAccount": "A", "amount": 900, "timestamp": "2024-01-01T18:00:00Z"}
]}
```

The API only knows the payments you send, so send an account's recent payments together.

## Docker

After making `.env` as above:

```bash
docker compose up --build
```

This makes sample data if there is none, trains the model, runs the pipeline, then starts the API and Prometheus (http://localhost:9090).

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Files

| File | Job |
|---|---|
| `process_v4.py` | Main pipeline |
| `data_loader.py` | Reads and cleans the CSV files |
| `graph_engine.py` | Finds circles and rings |
| `features.py` | Features and rule scores |
| `fraud_detector.py` | Trains, tests and uses the model |
| `hyper_export.py` | Tableau files |
| `api.py`, `main.py`, `security.py` | API |
| `archive/` | Old hackathon code, not used |
