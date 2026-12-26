# IBM AML stage: design

## Reason

I made the sample data. Its fraud has the same shape that the ring finder looks for.
Thus, a good score on it does not prove much. This stage uses data that I did not make.

## Data

The data is IBM Transactions for Anti Money Laundering, HI-Small (Kaggle, licence CDLA-Sharing-1.0).
It is simulated bank data. It has approximately 5 million payments.
Approximately 1 payment in 1,000 is laundering.
Keep the files in `data/raw/ibm`. Do not commit them.

## Rules

- After 10 September 2022, 59% of the payments are laundering. The loader removes these
  payments, because the date can show the answer to the model.
- An account is a bank and an account number. The loader changes all amounts to US dollars.
- Each feature uses only payments from before the payment that gets the score.
- The split is 60/20/20 by time. Validation and test payments can use earlier history.
- Validation sets the cut-off. The code uses the test part one time, at the end.

## Features

The features are payment details, account history, fan-in, fan-out, gather-scatter,
scatter-gather and cycles. The code must run on a laptop with 8 GB of memory.

## Results to report

- Precision, recall, F1 and average precision
- The number of laundering payments in the top 100 and top 1,000 alerts
- The recall for each laundering pattern
- The effect of each feature group, measured on validation

The best published F1 on this data is 63% (Altman et al., 2023, Table 2).

## Cleanup

Remove the code for credit card and mortgage files, because the pipeline does not score them.
Use the sample data only for tests and demos.

## Next stage

The next stage is Elliptic++ (real Bitcoin transactions). It gets its own loader and model.
