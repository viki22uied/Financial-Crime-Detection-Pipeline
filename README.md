# Financial Crime Detection Pipeline & Tableau Integration

This software finds suspicious payments and helps a person to examine them. It gives a score to each payment, makes alerts, and keeps a record of each decision. It also saves the results for Tableau.

I made it for a Financial Crime Detection hackathon.

## Features

- **Ring detection**: finds money that leaves an account and comes back through 2 or more other accounts. It examines the time sequence and the amounts. Thus, it does not flag customers only because they have a connection.
- **Fraud model**: uses gradient boosting (scikit-learn). The test uses later payments that the model did not see.
- **Rule scores**: give a score from 0 to 100 and the reasons. You can compare this score with the model.
- **IBM test**: trains and tests a second model on 5 million simulated bank payments. IBM made this data.
- **Bitcoin test**: trains and tests a third model on real Bitcoin transactions (Elliptic++).
- **Two file types**: reads online payments and mobile money.
- **Work screen**: a web page that shows the alerts, the facts and the related payments. An analyst can start work, escalate or dismiss an alert.
- **Record**: keeps the user, the time and the note for each decision. The software does not change or delete these lines.
- **Tableau dashboard**: a workbook with one page for all readers and one search page for the analyst. The software also saves `.hyper` and `.csv` files.
- **API**: has a token login, rate limits and Prometheus metrics.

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
    F --> H[Alerts]
    I[IBM and Bitcoin models] --> H
    H --> J[Work screen and API]
    H --> G
```

## Results

### IBM data

IBM made this simulated data. The model trains on the first 60% of the payments. To save memory, training uses all laundering payments but only 20% of the honest payments. The next 20% sets the cut-off. The test uses the last 20%. This part has 1,015,751 payments, and 1,143 of them are laundering.

| Precision | Recall | F1 | Average precision |
|---|---|---|---|
| 0.677 | 0.444 | 0.537 | 0.536 |

- **Top alerts**: all of the top 100 alerts are laundering (100 of 100). In the top 1,000 alerts, 556 are laundering.
- **Published result**: the best F1 in the [IBM paper](https://arxiv.org/abs/2306.16424) is 0.63. My result is lower. The comparison is not exact, because I removed the payments after 10 September 2022.
- **Limit**: the model finds 73% of the laundering that is part of a known pattern. It finds only 2% of the other laundering.

| Pattern | Laundering payments | Found | Recall |
|---|---|---|---|
| Bipartite | 52 | 30 | 58% |
| Cycle | 65 | 55 | 85% |
| Fan-in | 71 | 38 | 54% |
| Fan-out | 74 | 57 | 77% |
| Gather-scatter | 147 | 108 | 73% |
| No pattern | 459 | 9 | 2% |
| Random | 45 | 37 | 82% |
| Scatter-gather | 123 | 99 | 80% |
| Stack | 107 | 75 | 70% |

This table shows the effect of each feature group on the validation part:

| Features | F1 | Average precision |
|---|---|---|
| Payment details | 0.160 | 0.073 |
| + Account history | 0.543 | 0.525 |
| + Laundering patterns | 0.587 | 0.572 |

### Bitcoin data

This test uses real Bitcoin transactions from [Elliptic++](https://github.com/git-disl/EllipticPlusPlus). The model trains on time steps 1 to 29. Time steps 30 to 34 select the model and the cut-off. The test uses time steps 35 to 49. This part has 16,670 transactions with a label, and 1,083 of them are illicit.

| Precision | Recall | F1 | Average precision |
|---|---|---|---|
| 0.845 | 0.722 | 0.779 | 0.789 |

- **Top alerts**: all of the top 100 alerts are illicit (100 of 100). In the top 1,000 alerts, 790 are illicit.
- **Published result**: the best model in the [Elliptic++ paper](https://arxiv.org/abs/2306.06108) has an F1 of approximately 0.84. My result is lower. The paper trains on time steps 1 to 34, but I keep steps 30 to 34 for validation.
- **Limit**: a dark market closed at time step 43. After this change, the model finds almost no illicit transactions. A model for real use must train again frequently on new labels.
- **Graph features**: I added the links in, the links out and the group size. They did not improve the result on validation.
- **Score time**: some features use other transactions in the same time step. Thus, this is not a real-time score.

| Time steps | Illicit transactions | Found | Recall |
|---|---|---|---|
| 35 to 42 | 914 | 779 | 85% |
| 43 to 49 | 169 | 3 | 2% |

### Sample data

These results are for the **sample data that I made**. The model trains on the first 60% of the days. The next 20% sets the cut-off. The test uses the last 20%. This part has 7,372 payments, and 191 of them are fraud.

| Method | Precision | Recall | Average precision |
|---|---|---|---|
| **Fraud model** | 0.969 | 0.806 | 0.970 |
| Rules | 0.840 | 0.880 | 0.832 |
| Circles only | 0.865 | 0.770 | 0.671 |

Real fraud is much more difficult to find. Do not expect these results on real data. The code uses the fraud label only to train and test. It does not use the label in a score.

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

The results are in `data/output` and `data/hyper_files`. The sample has approximately 37,000 payments, and the pipeline runs for approximately 5 seconds. The pipeline keeps all data in memory. If a file is very large, use a sample of it.

### IBM data

1. Download `HI-Small_Trans.csv` and `HI-Small_Patterns.txt` from [Kaggle](https://www.kaggle.com/datasets/ealtman2019/ibm-transactions-for-anti-money-laundering-aml). The licence is CDLA-Sharing-1.0.
2. Put the two files in `data/raw/ibm`.
3. Run this command:

```bash
python ibm_train.py
```

The run takes approximately 3 minutes on a laptop with 8 GB of memory. The script saves the model and all results in `models/`. The command `python scan.py ibm` uses this model.

### Bitcoin data

1. Download `txs_features.csv`, `txs_classes.csv` and `txs_edgelist.csv` from the [Google Drive folder](https://drive.google.com/drive/folders/1MRPXz79Lu_JGLlJ21MDfML44dKN9R08l) of the Elliptic++ authors.
2. Put the three files in `data/raw/elliptic`.
3. Run this command:

```bash
python elliptic_train.py
```

The run takes approximately 1 minute. Elliptic++ gives no licence. The initial Elliptic data has the licence CC BY-NC-ND 4.0, so do not use the data for commercial work.

### Your own files

| File | Needed columns |
|---|---|
| Online payments or mobile money | `step` (hours), `amount`, `nameOrig`, `nameDest`, and `isFraud` to train |

## Work screen

1. Make a file with the name `.env`. Copy the text of `.env.example` into it.
2. Run `python security.py` and type a password. Put the two lines that it prints into `.env`, in place of the two empty lines.
3. Make alerts. Use one or more of these commands:

```bash
python process_v4.py            # sample data
python scan.py ibm              # IBM bank payments, approximately 2 minutes
python scan.py bitcoin          # Bitcoin transactions, approximately 30 seconds
```

4. Run `python main.py`, then open http://localhost:5000. The username is `analyst`.

To scan your own bank file, run `python scan.py ibm your_file.csv`. The file must have the same columns as the IBM file, but it does not need the label column. The model learned from simulated data, so do not use it for real decisions before you train and test it on your own data.

A scan starts after the training part of the data. Use `--since` to select a different start. If you scan the same file again, the software updates the scores and keeps your decisions.

The software does not send reports to an authority. It has only one user account. The facts on the screen help the analyst, but they do not show how the model made its score.

## Tableau

The software makes a Tableau workbook with two pages:

- **Overview** is for all readers. It shows how serious the alerts are, where they come from and when the payments were made. Select a risk bar or a source bar to open its alerts on the second page.
- **Find alerts** is for the analyst. The search box finds a part of an account, transaction or alert number, a currency, or a word from the facts. Select a row to see the facts about the payment and the other alerts of the same accounts.

### Publish the dashboard

1. Make alerts, as shown in [Work screen](#work-screen).
2. Run `python scan.py export`. This command makes the file `data/output/command_center.twbx`.
3. In Tableau Cloud, select **New > Upload Workbook** and select the file.
4. Select **Show sheets as tabs**, then select **Upload**.

The workbook contains a copy of the alerts, so it does not update automatically. After new decisions, do steps 2 to 4 again and replace the workbook. The dashboard only shows the alerts. Use the work screen to escalate or dismiss an alert.

I tested the workbook in Tableau Cloud on a computer screen. I did not test it in Tableau Desktop or on a phone.

### Make your own sheets

Open the files in `data/hyper_files` with Tableau Desktop (**Connect > To a File > More**).

| File | Contents |
|---|---|
| `alerts.hyper` | One row for each alert, with its score, status and reasons |
| `alert_history.hyper` | One row for each decision |
| `transactions.hyper` | The sample payments with `RiskScore`, `RiskLevel`, `in_crime_ring` and `ModelScore` |
| `accounts.hyper` | One row for each account in the sample |

For the total of amounts in `alerts.hyper`, use `amount_usd`, because `amount` has many currencies. The Bitcoin alerts have no value in `amount_usd` and no date.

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
| `GET /api/v1/alerts` | Alert list. Filters: `status`, `source`, `q` and `page` |
| `GET /api/v1/alerts/<id>` | One alert with its related payments and record |
| `POST /api/v1/alerts/<id>/decision` | Change the status with `status` and `note` |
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

The API knows only the payments that you send. Send all recent payments of an account together.

## Docker

Make the `.env` file as shown above. Then run this command:

```bash
docker compose up --build
```

Docker makes sample data if there is no data. Then it trains the model and runs the pipeline. Then it starts the API and Prometheus (http://localhost:9090).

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
| `ibm_data.py`, `ibm_features.py`, `ibm_train.py` | Read the IBM payments, make features, train and test |
| `elliptic_train.py` | Read the Bitcoin transactions, make graph features, train and test |
| `hyper_export.py` | Tableau files |
| `tableau_dashboard.py` | Tableau workbook |
| `scan.py` | Scores a file with a trained model and makes alerts |
| `cases.py` | Keeps the alerts and the record of decisions |
| `api.py`, `main.py`, `security.py` | API |
| `static/` | Work screen |
| `archive/` | Old hackathon code. The pipeline does not use it |
