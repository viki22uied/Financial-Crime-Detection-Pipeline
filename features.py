"""Numbers that describe one transaction. They never use the fraud label.

Everything here looks only at earlier transactions, except `in_ring`, which
needs the whole batch because a circle is known only when it closes.
"""

from collections import defaultdict, deque

import numpy as np
import pandas as pd

from graph_engine import find_cycles, seconds

DAY = 86400.0
FEATURES = ["log_amount", "hour_sin", "hour_cos", "sent_24h", "received_24h", "log_received_24h",
            "passed_on", "amount_vs_usual", "new_receiver", "receiver_in_24h", "account_age_days", "in_ring"]


def build(df):
    """Return (features in the order of df, circles)."""
    df = df.reset_index(drop=True)
    time, amount = seconds(df), df["amount"].to_numpy(float)
    source, target = df["sourceAccount"].tolist(), df["targetAccount"].tolist()
    cycles = find_cycles(df)
    in_ring = np.zeros(len(df))
    in_ring[[row for cycle in cycles for row in cycle]] = 1

    sent, received = defaultdict(deque), defaultdict(deque)
    count, total, first_seen, pairs = defaultdict(int), defaultdict(float), {}, set()
    rows = np.zeros((len(df), len(FEATURES)))
    for i in np.argsort(time, kind="stable"):
        s, t, now, value = source[i], target[i], time[i], amount[i]
        for queue in (sent[s], received[s], received[t]):
            while queue and queue[0][0] < now - DAY:
                queue.popleft()
        came_in = sum(v for _, v in received[s])
        usual = total[s] / count[s] if count[s] else value
        hour = (now % DAY) / DAY * 2 * np.pi
        rows[i] = [np.log1p(value), np.sin(hour), np.cos(hour), len(sent[s]), len(received[s]),
                   np.log1p(came_in), min(value / came_in, 5) if came_in else 0, min(value / usual, 50),
                   (s, t) not in pairs, len(received[t]), (now - first_seen.get(s, now)) / DAY, in_ring[i]]
        sent[s].append((now, value))
        received[t].append((now, value))
        count[s] += 1
        total[s] += value
        pairs.add((s, t))
        first_seen.setdefault(s, now)
        first_seen.setdefault(t, now)
    return pd.DataFrame(rows, columns=FEATURES, index=df.index), cycles


def rule_scores(X):
    """A simple score from 0 to 100 that anyone can check by hand."""
    points = pd.DataFrame({
        "part of a circle": 50 * (X["in_ring"] == 1),
        "passed on money it just received": 25 * X["passed_on"].between(0.8, 1.02),
        "much larger than usual": 15 * (X["amount_vs_usual"] > 5),
        "many payments in a day": 15 * (X["sent_24h"] >= 5),
        "large amount": 10 * (X["log_amount"] > np.log1p(10_000)),
        "first payment to this account": 5 * (X["new_receiver"] == 1),
    })
    reasons = points.gt(0).apply(lambda row: ", ".join(points.columns[row]), axis=1)
    return points.sum(axis=1).clip(upper=100).astype(int), reasons
