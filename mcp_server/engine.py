"""Small aggregate language. No user SQL, paths, expressions or table names."""
import csv
from io import StringIO
import json
import re
import duckdb
import pandas as pd

NAME = r"[a-z][a-z0-9_]{0,39}"
AGG = {"count": "COUNT", "mean": "AVG", "sum": "SUM", "min": "MIN", "max": "MAX"}


def read(text):
    if len(text.encode()) > 1_048_576 or "\x00" in text:
        raise ValueError("CSV exceeds limits")
    reader = csv.reader(StringIO(text), strict=True)
    names = [s.strip().lower() for s in next(reader, [])]
    if not 1 <= len(names) <= 30 or len(set(names)) != len(names) or any(
            not re.fullmatch(NAME, n) for n in names):
        raise ValueError("Use unique simple column names")
    rows = []
    for row in reader:
        if len(rows) >= 10000 or len(row) != len(names) or any(len(v) > 512 for v in row):
            raise ValueError("Invalid row or too many rows")
        rows.append([v.strip() or None for v in row])
    if not rows:
        raise ValueError("Empty CSV")
    frame = pd.DataFrame(rows, columns=names)
    for col in frame:
        present = frame[col].dropna()
        if len(present) and present.str.fullmatch(r"-?\d{1,14}(?:\.\d{1,10})?").all():
            frame[col] = pd.to_numeric(frame[col])
    return frame


def profile(df):
    return dict(rows=len(df), duplicates=int(df.duplicated().sum()),
                columns={k: dict(dtype=str(df[k].dtype), missing=int(df[k].isna().sum()),
                                 distinct=int(df[k].nunique())) for k in df})


def compile_query(columns, operation, column="", group=""):
    for name in [column, group]:
        if name and (name not in columns or not re.fullmatch(NAME, name)):
            raise ValueError("Unknown column")
    if operation not in AGG or (operation == "count") != (column == ""):
        raise ValueError("Unsupported aggregate")
    arg = f'"{column}"' if column else "*"
    key = f'"{group}" AS category, ' if group else ""
    suffix = " GROUP BY 1 ORDER BY 2 DESC, 1 ASC" if group else ""
    return f"SELECT {key}{AGG[operation]}({arg}) AS value FROM dataset{suffix} LIMIT 51"


def aggregate(df, operation, column="", group=""):
    sql = compile_query(df.columns, operation, column, group)
    if column and not pd.api.types.is_numeric_dtype(df[column]):
        raise ValueError("Choose a numeric measure")
    with duckdb.connect(config={"enable_external_access": False, "threads": 1,
                                "memory_limit": "128MB", "max_temp_directory_size": "0B"}) as db:
        db.register("dataset", df)
        cursor = db.execute(sql)
        rows = [dict(zip([c[0] for c in cursor.description], row)) for row in cursor.fetchall()]
    if len(rows) > 50:
        raise ValueError("Choose a group with at most 50 values")
    json.dumps(rows, allow_nan=False)
    return dict(sql=sql, rows=rows)
