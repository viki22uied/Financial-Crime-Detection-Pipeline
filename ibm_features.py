"""Features for the IBM payments. Each one uses only payments from strictly earlier minutes."""

import numpy as np

DAY = 24 * 60
WINDOW = 4 * DAY

GROUPS = {
    "payment": ["log_amount", "format", "currency", "changed_currency", "hour", "to_self"],
    "history": ["s_sent_1d", "s_sent_4d", "s_got_1d", "s_got_4d", "t_got_1d", "t_got_4d", "t_sent_4d",
                "s_log_sent_4d", "s_log_got_4d", "t_log_got_4d", "vs_usual", "pair_before",
                "s_sent_format", "s_got_format", "t_got_format", "t_sent_format"],
    "patterns": ["fan_out", "fan_in", "s_fan_in", "t_fan_out", "gather_scatter", "scatter_gather",
                 "passed_on", "wait", "chain", "back_to_payee", "cycle"],
}
FEATURES = [name for names in GROUPS.values() for name in names]


class Past:
    """Counts and sums of earlier events that share a key."""

    def __init__(self, key, time, value=None):
        self.span = int(time.max(initial=0)) + 2
        joined = key.astype("int64") * self.span + time
        self.order = np.argsort(joined, kind="stable")
        self.joined = joined[self.order]
        self.total = None if value is None else np.concatenate([[0.0], np.cumsum(value[self.order])])

    def range(self, key, time, window=None):
        start = key.astype("int64") * self.span
        time = np.minimum(time, self.span - 1)  # never run on into the next key
        since = np.zeros_like(time) if window is None else np.maximum(time - window, 0)
        # Looking things up in sorted order is many times faster on millions of rows.
        order = np.argsort(start + time)
        first, end = np.empty(len(start), "int64"), np.empty(len(start), "int64")
        first[order] = np.searchsorted(self.joined, (start + since)[order])
        end[order] = np.searchsorted(self.joined, (start + time)[order])
        return first, end

    def count(self, key, time, window=None):
        first, end = self.range(key, time, window)
        return end - first

    def sum(self, key, time, window=None):
        first, end = self.range(key, time, window)
        return np.maximum(self.total[end] - self.total[first], 0)

    def last(self, key, time, window=None):
        """Position of the latest earlier event, or -1."""
        first, end = self.range(key, time, window)
        return np.where(end > first, self.order[np.maximum(end - 1, 0)], -1)


def pair_key(a, b):
    return a.astype("int64") * (int(b.max()) + 1) + b


def columns(df):
    """Yield (name, values) one at a time, so the caller can keep only the rows it needs."""
    minute = ((df["time"] - df["time"].min()).dt.total_seconds().to_numpy() // 60).astype("int64")
    s, t = df["source"].to_numpy("int64"), df["target"].to_numpy("int64")
    amount = df["amount"].to_numpy("float64")
    form = df["format"].cat.codes.to_numpy("int64")
    other = s != t                       # moving money to yourself is not a link between accounts

    yield "log_amount", np.log1p(amount)
    yield "format", form
    yield "currency", df["currency"].cat.codes.to_numpy()
    yield "changed_currency", df["changed_currency"].to_numpy()
    yield "hour", df["time"].dt.hour.to_numpy()
    yield "to_self", ~other

    sent, got = Past(s, minute, amount), Past(t, minute, amount)
    yield "s_sent_1d", sent.count(s, minute, DAY)
    yield "s_sent_4d", sent.count(s, minute, WINDOW)
    yield "s_got_1d", got.count(s, minute, DAY)
    yield "s_got_4d", got.count(s, minute, WINDOW)
    yield "t_got_1d", got.count(t, minute, DAY)
    yield "t_got_4d", got.count(t, minute, WINDOW)
    yield "t_sent_4d", sent.count(t, minute, WINDOW)
    yield "s_log_sent_4d", np.log1p(sent.sum(s, minute, WINDOW))
    yield "s_log_got_4d", np.log1p(got.sum(s, minute, WINDOW))
    yield "t_log_got_4d", np.log1p(got.sum(t, minute, WINDOW))
    times = sent.count(s, minute)
    usual = np.where(times > 0, sent.sum(s, minute) / np.maximum(times, 1), np.nan)
    yield "vs_usual", np.log((amount + 1) / (usual + 1))
    del sent, got, times, usual
    pair = pair_key(s, t)
    yield "pair_before", Past(pair, minute).count(pair, minute)

    # The same counts for one payment format (for example only ACH).
    kinds = int(form.max()) + 1
    sf, tf = s * kinds + form, t * kinds + form
    sent, got = Past(sf[other], minute[other]), Past(tf[other], minute[other])
    yield "s_sent_format", sent.count(sf, minute, WINDOW)
    yield "s_got_format", got.count(sf, minute, WINDOW)
    yield "t_got_format", got.count(tf, minute, WINDOW)
    yield "t_sent_format", sent.count(tf, minute, WINDOW)
    del sent

    # Different people paid or paying: count each pair once, at its first payment.
    rows = np.flatnonzero(other)
    rows = rows[np.unique(pair[rows], return_index=True)[1]]
    paid, payers = Past(s[rows], minute[rows]), Past(t[rows], minute[rows])
    s_in, s_out = payers.count(s, minute), paid.count(s, minute)
    yield "fan_out", s_out
    yield "fan_in", payers.count(t, minute)
    yield "s_fan_in", s_in
    yield "t_fan_out", paid.count(t, minute)
    yield "gather_scatter", np.minimum(s_in, s_out)
    del paid, payers, s_in, s_out, rows

    # Follow the money back: the latest earlier payment of the same format into the sender.
    # ponytail: follows one payment per step, so it misses rings where another payment
    # arrived in between. Search every branch if cycle recall matters more than speed.
    places = np.flatnonzero(other)
    before = got.last(sf, minute, WINDOW)
    before = np.where(before >= 0, places[np.maximum(before, 0)], -1)
    del got
    has = before >= 0
    yield "passed_on", np.where(has, np.log((amount + 1) / (amount[before] + 1)), np.nan)
    yield "wait", np.where(has, minute - minute[before], np.nan)

    payer = np.where(has, s[before], -1)  # who funded the sender
    # Payments into this target whose senders were funded by the same account.
    known = has & other
    key = pair_key(t, payer + 1)
    yield "scatter_gather", np.where(known, Past(key[known], minute[known]).count(key, minute, WINDOW), 0)

    chain, cycle = np.zeros(len(s), "int8"), np.zeros(len(s), "int8")
    step = before.copy()
    for hops in range(2, 11):
        alive = step >= 0
        chain += alive
        closes = alive & (cycle == 0) & other
        closes[closes] = s[step[closes]] == t[closes]
        cycle[closes] = hops
        step = np.where(alive, before[step], -1)
    yield "chain", chain
    yield "cycle", cycle
    size = int(max(s.max(), t.max())) + 1
    yield "back_to_payee", Past(s * size + t, minute).count(t * size + s, minute)


def build(df, keep=None):
    """Return a float32 table with one column for each name in FEATURES."""
    keep = np.arange(len(df)) if keep is None else keep
    X = np.empty((len(keep), len(FEATURES)), dtype="float32", order="F")
    place = {name: i for i, name in enumerate(FEATURES)}
    for name, values in columns(df):
        X[:, place.pop(name)] = values[keep]
    if place:
        raise RuntimeError(f"Features not built: {sorted(place)}")
    return X
