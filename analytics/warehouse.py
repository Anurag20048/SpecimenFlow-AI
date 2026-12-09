"""Build an isolated, reproducible analytics snapshot from normalized source rows."""
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import duckdb
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell

TABLES = {
    "services": ("service_id BIGINT PRIMARY KEY, service_name VARCHAR NOT NULL", ("service_id", "service_name")),
    "collectors": ("collector_id BIGINT PRIMARY KEY, active BOOLEAN NOT NULL", ("collector_id", "active")),
    "appointments": ("""appointment_id VARCHAR PRIMARY KEY, scheduled_utc TIMESTAMPTZ NOT NULL,
        status VARCHAR NOT NULL, service_id BIGINT NOT NULL, collector_id BIGINT""",
        ("appointment_id", "scheduled_utc", "status", "service_id", "collector_id")),
    "specimens": ("""appointment_id VARCHAR PRIMARY KEY, stage VARCHAR NOT NULL, quality_hold BOOLEAN NOT NULL,
        published BOOLEAN NOT NULL""", ("appointment_id", "stage", "quality_hold", "published")),
    "events": ("""event_id BIGINT PRIMARY KEY, appointment_id VARCHAR, kind VARCHAR NOT NULL,
        occurred_at TIMESTAMPTZ NOT NULL""", ("event_id", "appointment_id", "kind", "occurred_at")),
    "readings": ("""reading_id BIGINT PRIMARY KEY, device_id BIGINT NOT NULL, occurred_at TIMESTAMPTZ NOT NULL,
        simulated_value DOUBLE NOT NULL, simulated_humidity DOUBLE NOT NULL""",
        ("reading_id", "device_id", "occurred_at", "simulated_value", "simulated_humidity")),
}
GOLD = (
    "dim_date", "dim_service", "dim_collector", "fact_appointments",
    "fact_specimens", "fact_specimen_events", "fact_telemetry",
)


def serial(value):
    return value.isoformat() if hasattr(value, "isoformat") else value


def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(tuple(csv_cell(value) for value in row) for row in rows)


def csv_cell(value):
    # Prevent a service name starting with a formula trigger from executing in a spreadsheet.
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return serial(value)


def excel_cell(sheet, value):
    if isinstance(value, str):
        cell = WriteOnlyCell(sheet, value=value)
        cell.data_type = "s"
        return cell
    return serial(value)


def build(root, records, organization):
    workbook = Workbook(write_only=True)
    with duckdb.connect(str(root / "specimenflow.duckdb"), config={"threads": 2}) as db:
        db.execute("SET TimeZone='UTC'")
        counts = {}
        rejected = []
        known_services = {row[0] for row in records["services"]}
        known_collectors = {row[0] for row in records["collectors"]}
        known_visits = set()
        for name, (schema, columns) in TABLES.items():
            db.execute(f"CREATE TABLE silver_{name} ({schema})")
            seen = set()
            valid = []
            with (root / "bronze" / f"{name}.jsonl").open("w", encoding="utf-8") as raw:
                for row in records[name]:
                    raw.write(json.dumps(dict(zip(columns, map(serial, row)))) + "\n")
                    if row[0] in seen:
                        rejected.append({"table": name, "id": row[0], "reason": "duplicate key"})
                        continue
                    seen.add(row[0])
                    if name == "appointments" and (row[3] not in known_services or
                            (row[4] is not None and row[4] not in known_collectors)):
                        rejected.append({"table": name, "id": row[0], "reason": "unknown directory reference"})
                        continue
                    if name in ("specimens", "events"):
                        visit = row[0] if name == "specimens" else row[1]
                        if visit is not None and visit not in known_visits:
                            rejected.append({"table": name, "id": row[0], "reason": "unknown appointment"})
                            continue
                    if name == "appointments":
                        known_visits.add(row[0])
                    valid.append(row)
            if valid:
                db.executemany(f"INSERT INTO silver_{name} VALUES ({', '.join('?' for _ in columns)})", valid)
            counts[name] = len(valid)
        db.execute(Path(__file__).with_name("warehouse.sql").read_text(encoding="utf-8"))
        for name in GOLD:
            query = db.execute(f"SELECT * FROM {name} ORDER BY ALL")
            header = [column[0] for column in query.description]
            rows = query.fetchall()
            write_csv(root / "gold" / f"{name}.csv", header, rows)
            sheet = workbook.create_sheet(name)
            sheet.append(header)
            for row in rows:
                sheet.append(tuple(excel_cell(sheet, value) for value in row))
        workbook.save(root / "gold" / "specimenflow-analytics.xlsx")
        with (root / "silver" / "quarantine.jsonl").open("w", encoding="utf-8") as output:
            for entry in rejected:
                output.write(json.dumps(entry) + "\n")
        (root / "gold" / "warehouse_manifest.json").write_text(json.dumps({
            "organization": organization,
            "built_at_utc": datetime.now(timezone.utc).isoformat(),
            "silver_counts": counts, "quarantined": len(rejected), "gold_tables": list(GOLD),
        }, indent=2) + "\n", encoding="utf-8")
