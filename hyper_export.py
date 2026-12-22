"""Save tables as .hyper files that Tableau can open."""

import logging
from pathlib import Path

import pandas as pd

log = logging.getLogger(__name__)


def export(df, path, table):
    """Write one table. Returns False if the Tableau package is not installed."""
    try:
        from tableauhyperapi import (Connection, CreateMode, HyperProcess, Inserter, SqlType,
                                     TableDefinition, Telemetry)
    except ImportError:
        log.warning("tableauhyperapi is not installed, so %s was not made. Use the CSV file.", path)
        return False

    def kind(column):
        if pd.api.types.is_bool_dtype(column):
            return SqlType.bool(), bool
        if pd.api.types.is_integer_dtype(column):
            return SqlType.big_int(), int
        if pd.api.types.is_float_dtype(column):
            return SqlType.double(), float
        if pd.api.types.is_datetime64_any_dtype(column):
            return SqlType.timestamp(), lambda v: v.floor("us").to_pydatetime()
        return SqlType.text(), str

    kinds = {c: kind(df[c]) for c in df.columns}
    columns = [[None if pd.isna(v) else convert(v) for v in df[c]] for c, (_, convert) in kinds.items()]
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU, parameters={"log_config": ""}) as hyper, \
            Connection(hyper.endpoint, str(path), CreateMode.CREATE_AND_REPLACE) as connection:
        definition = TableDefinition(table, [TableDefinition.Column(c, t) for c, (t, _) in kinds.items()])
        connection.catalog.create_table(definition)
        with Inserter(connection, definition) as inserter:
            inserter.add_rows(zip(*columns))
            inserter.execute()
    return True
