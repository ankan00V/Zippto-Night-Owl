# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

"""Build the cleaned DuckDB warehouse from data/raw. Usage: python src/pipeline.py"""
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "zippto.duckdb"


def build(path=DB):
    if not (ROOT / "data/raw/orders.csv").exists():
        raise SystemExit("data/raw/orders.csv is missing. Unzip the competition dataset into data/raw first.")
    if path != ":memory:":
        Path(path).unlink(missing_ok=True)
    con = duckdb.connect(str(path))
    con.execute(f"SET file_search_path = '{ROOT}'")
    for f in ("01_clean.sql", "02_margin.sql", "03_data_quality.sql"):
        con.execute((ROOT / "sql" / f).read_text())
    return con


if __name__ == "__main__":
    con = build()
    for q in sorted((ROOT / "sql/questions").glob("q*.sql")):
        print(f"\n{q.stem}\n{con.sql(q.read_text()).df().to_string(index=False)}")
