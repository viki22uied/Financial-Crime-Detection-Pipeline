# Elliptic++ stage: design

## Reason

The IBM data is simulated. This stage uses real Bitcoin transactions with real labels.

## Data

The data is the transactions part of [Elliptic++](https://github.com/git-disl/EllipticPlusPlus)
(Elmougy and Liu, 2023).

- It has 203,769 transactions and 234,355 links between them, in 49 time steps.
- 4,545 transactions are illicit, 42,019 are licit and 157,205 have no label.
- Each transaction has 183 features. The source does not tell the meaning of most of them.

The Elliptic++ repository does not give a licence. The initial Elliptic data has the licence
CC BY-NC-ND 4.0. Keep the files in `data/raw/elliptic`. Do not commit the data or the model.

## Rules

- Time steps 1 to 29 are for training, and 30 to 34 are for validation. Time steps 35 to 49
  are for the test. The paper uses the same test part.
- Validation selects the model and the cut-off. The code uses the test part one time, at the end.
- Transactions with no label are not in the training or in the results. They stay in the graph.
- The time step is not a feature.
- Some features use other transactions in the same time step. Thus, the score is for a
  completed time step. It is not a real-time score.

## Features

- The 183 features from the source, without the time step
- Graph features that I make from the links: links in, links out, and the size of the
  connected group

No feature uses a label.

## Models

Compare random forest and gradient boosting (scikit-learn) on validation.

## Results to report

- Precision, recall, F1 and average precision
- The number of illicit transactions in the top 100 and top 1,000 alerts
- The F1 for each time step. A dark market closed at time step 43, and published models
  become much weaker after it.
- The effect of my graph features, measured on validation

The best published result for transactions has a precision of 98.6% and a recall of 72.7%.
This gives an F1 of approximately 84%.

## Not in this stage

The wallet data is not in this stage. Its labels come from the transaction labels, so it is
not an independent test. It also adds approximately 700 MB of files.
