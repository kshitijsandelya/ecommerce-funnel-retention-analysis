"""Execute every .sql file in sql/ against the SQLite DB, print a preview and
save each result to exports/sql_results/<query_name>.csv (ready for Power BI).

Run:  python src/run_sql.py            (all queries)
      python src/run_sql.py 02         (only queries whose filename starts with 02)
"""
import sqlite3
import sys

import pandas as pd

from config import DB_PATH, EXPORT_DIR, SQL_DIR

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 20)


def main(prefix: str = "") -> None:
    out = EXPORT_DIR / "sql_results"
    out.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    for path in sorted(SQL_DIR.glob(f"{prefix}*.sql")):
        df = pd.read_sql(path.read_text(), con)
        df.to_csv(out / f"{path.stem}.csv", index=False)
        print(f"\n=== {path.name}  ({len(df)} rows) ===")
        print(df.head(12).to_string(index=False))
    con.close()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
