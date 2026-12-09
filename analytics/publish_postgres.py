"""Publish a synthetic Gold snapshot to a dedicated PostgreSQL reporting schema."""
import argparse
import json
import os
import re
from datetime import datetime
from pathlib import Path

import duckdb
import psycopg
from psycopg import sql

from analytics.warehouse import GOLD

TYPES = {
    "BIGINT": "BIGINT", "INTEGER": "INTEGER", "VARCHAR": "TEXT",
    "BOOLEAN": "BOOLEAN", "DATE": "DATE", "DOUBLE": "DOUBLE PRECISION",
    "TIMESTAMP WITH TIME ZONE": "TIMESTAMPTZ", "TIMESTAMP": "TIMESTAMP",
}


def publish(snapshot, dsn):
    metadata = json.loads((snapshot / "gold/warehouse_manifest.json").read_text(encoding="utf-8"))
    org = metadata["organization"]
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,50}", org):
        raise ValueError("Invalid organization slug.")
    schema = "sf_" + org
    stamp = datetime.fromisoformat(metadata["built_at_utc"])
    if stamp.tzinfo is None:
        raise ValueError("The snapshot timestamp must include its UTC offset.")
    state = sql.Identifier(schema, "snapshot_state")
    with duckdb.connect(str(snapshot / "specimenflow.duckdb"), read_only=True) as source:
        with psycopg.connect(dsn) as destination, destination.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (schema,))
            cursor.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(schema)))
            cursor.execute(sql.SQL("CREATE TABLE IF NOT EXISTS {} (id BOOLEAN PRIMARY KEY CHECK (id), "
                                   "built_at_utc TIMESTAMPTZ NOT NULL)").format(state))
            cursor.execute(sql.SQL("SELECT built_at_utc FROM {} WHERE id").format(state))
            previous = cursor.fetchone()
            if previous and previous[0] >= stamp:
                return schema, False
            for table in GOLD:
                target = sql.Identifier(schema, table)
                definition = source.execute(f"DESCRIBE {table}").fetchall()
                columns = [sql.Identifier(row[0]) for row in definition]
                fields = [sql.SQL("{} {}").format(column, sql.SQL(TYPES[row[1]]))
                          for column, row in zip(columns, definition)]
                cursor.execute(sql.SQL("CREATE TABLE IF NOT EXISTS {} ({})").format(target, sql.SQL(", ").join(fields)))
                cursor.execute(sql.SQL("DELETE FROM {}").format(target))
                source_rows = source.execute(f"SELECT * FROM {table}")
                with cursor.copy(sql.SQL("COPY {} ({}) FROM STDIN").format(target, sql.SQL(", ").join(columns))) as writer:
                    while batch := source_rows.fetchmany(4096):
                        for row in batch:
                            writer.write_row(row)
            cursor.execute(sql.SQL("INSERT INTO {} VALUES (TRUE, %s) ON CONFLICT (id) DO UPDATE "
                                   "SET built_at_utc=EXCLUDED.built_at_utc").format(state), (stamp,))
    return schema, True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    dsn = os.environ.get("SPECIMENFLOW_WAREHOUSE_DSN")
    if not dsn:
        parser.error("Set SPECIMENFLOW_WAREHOUSE_DSN to a reporting database connection string.")
    schema, changed = publish(args.snapshot, dsn)
    print(f"{schema}: {'published' if changed else 'already current'}")


if __name__ == "__main__":
    main()
