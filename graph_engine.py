"""Find money that travels in a circle, and accounts that pass money on."""

from bisect import bisect_right
from collections import defaultdict

import networkx as nx
import numpy as np
import pandas as pd

import config

HOUR = 3600.0


def seconds(df):
    return (df["timestamp"] - pd.Timestamp("1970-01-01")).dt.total_seconds().to_numpy()


def find_cycles(df, max_hours=None, max_size=None, min_kept=None):
    """Return the row positions of each circle, in order of time.

    A circle starts and ends at the same account, uses 3 or more accounts,
    moves forward in time, and each step passes on at least `min_kept` of the
    step before it. Looking at time and amount avoids flagging ordinary
    customers who just happen to be connected.
    """
    max_time = (max_hours or config.RING_MAX_HOURS) * HOUR
    max_size = max_size or config.RING_MAX_SIZE
    min_kept = min_kept or config.RING_MIN_KEPT
    time, amount = seconds(df), df["amount"].to_numpy(float)
    source, target = df["sourceAccount"].tolist(), df["targetAccount"].tolist()

    sent = defaultdict(list)
    for row in np.argsort(time, kind="stable"):
        sent[source[row]].append(int(row))
    sent_times = {a: [time[r] for r in rows] for a, rows in sent.items()}

    cycles = []
    for first in range(len(df)):
        if source[first] == target[first]:
            continue
        end = time[first] + max_time
        stack = [(first,)]
        while stack:
            path = stack.pop()
            last = path[-1]
            account = target[last]
            rows = sent.get(account, [])
            for row in rows[bisect_right(sent_times.get(account, []), time[last]):]:
                if time[row] > end:
                    break
                if not min_kept <= amount[row] / amount[last] <= 1.02:
                    continue
                if target[row] == source[first]:
                    if len(path) >= 2:
                        cycles.append(path + (row,))
                elif len(path) + 1 < max_size and target[row] not in {source[r] for r in path} | {account}:
                    stack.append(path + (row,))
    return cycles


def crime_rings(df, cycles):
    """Join circles that share accounts into rings."""
    source = df["sourceAccount"].tolist()
    graph = nx.Graph()
    for cycle in cycles:
        nx.add_cycle(graph, [source[r] for r in cycle])
    owner = {a: i for i, group in enumerate(nx.connected_components(graph)) for a in group}
    rings = defaultdict(lambda: {"accounts": set(), "rows": set()})
    for cycle in cycles:
        ring = rings[owner[source[cycle[0]]]]
        ring["accounts"].update(source[r] for r in cycle)
        ring["rows"].update(cycle)
    amounts = df["amount"].to_numpy(float)
    result = [{"accounts": sorted(r["accounts"]), "transactions": len(r["rows"]),
               "total_amount": float(amounts[list(r["rows"])].sum()), "rows": sorted(r["rows"])}
              for r in rings.values()]
    return sorted(result, key=lambda r: -r["total_amount"])


def account_metrics(df):
    """Numbers for each account, for Tableau."""
    edges = df.groupby(["sourceAccount", "targetAccount"])["amount"].agg(["sum", "count"]).reset_index()
    graph = nx.from_pandas_edgelist(edges, "sourceAccount", "targetAccount", ["sum", "count"], nx.DiGraph)
    rank = nx.pagerank(graph, weight="sum")
    middle = nx.betweenness_centrality(graph, k=min(200, len(graph)), seed=0)
    table = pd.DataFrame({
        "accountId": list(graph),
        "pagerank": [rank[a] for a in graph],
        "betweenness_centrality": [middle[a] for a in graph],
        "in_degree": [d for _, d in graph.in_degree()],
        "out_degree": [d for _, d in graph.out_degree()],
    }).set_index("accountId")
    table["total_sent"] = df.groupby("sourceAccount")["amount"].sum()
    table["total_received"] = df.groupby("targetAccount")["amount"].sum()
    return table.fillna(0.0).reset_index()
