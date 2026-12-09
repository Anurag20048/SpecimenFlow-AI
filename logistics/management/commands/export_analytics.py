import csv
import json
import shutil
import tempfile
from collections import Counter
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from analytics.warehouse import build
from logistics.models import Appointment, Event, Member, Organization, Reading, Role, Service, Specimen


def write_csv(path, columns, rows):
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


class Command(BaseCommand):
    help = "Export a tenant-scoped synthetic event snapshot and Power BI-compatible tables."

    def add_arguments(self, parser):
        parser.add_argument("organization")
        parser.add_argument("destination", type=Path)

    def handle(self, *args, **options):
        destination = options["destination"].resolve()
        if destination.exists():
            raise CommandError("Choose a new output directory.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=".analytics-", dir=destination.parent))
        try:
            records = self.export(options["organization"], staging)
            build(staging, records, options["organization"])
            if destination.exists():
                raise CommandError("The output directory was created by another process.")
            staging.rename(destination)
        except Exception:
            shutil.rmtree(staging)
            raise
        self.stdout.write(str(destination))

    @transaction.atomic
    def export(self, slug, staging):
        org = Organization.objects.select_for_update().filter(slug=slug).first()
        if org is None:
            raise CommandError("Organization does not exist.")
        for layer in ["bronze", "silver", "gold"]:
            (staging / layer).mkdir()
        with (staging / "bronze/events.jsonl").open("w", encoding="utf-8") as output:
            for event in Event.objects.filter(org=org).order_by("id").values("id", "kind", "at").iterator():
                event["at"] = event["at"].isoformat()
                output.write(json.dumps(event) + "\n")
        appointments = list(Appointment.objects.filter(org=org).order_by("id").values_list("id", "slot__start", "state"))
        samples = list(Specimen.objects.filter(appointment__org=org).order_by("id").values_list(
            "appointment_id", "stage", "hold", "published"))
        write_csv(staging / "silver/appointments.csv", ["appointment_id", "scheduled_utc", "status"], appointments)
        write_csv(staging / "silver/specimens.csv", ["appointment_id", "stage", "quality_hold", "published"], samples)
        states = Counter(row[2] for row in appointments)
        categories = Counter(row[1] for row in samples)
        write_csv(staging / "gold/appointment_state.csv", ["state", "count"], sorted(states.items()))
        write_csv(staging / "gold/specimen_stage.csv", ["stage", "count"], sorted(categories.items()))
        (staging / "gold/checks.json").write_text(json.dumps(
            {"appointments": len(appointments), "specimens": len(samples), "events": Event.objects.filter(org=org).count()},
            indent=2) + "\n", encoding="utf-8")

        return {
            "services": list(Service.objects.filter(org=org).order_by("id").values_list("id", "name")),
            "collectors": list(Member.objects.filter(org=org, role=Role.COLLECTOR).order_by("id").values_list("id", "available")),
            "appointments": list(Appointment.objects.filter(org=org).order_by("id").values_list(
                "id", "slot__start", "state", "service_id", "collector_id")),
            "specimens": samples,
            "events": list(Event.objects.filter(org=org).order_by("id").values_list("id", "appointment_id", "kind", "at")),
            "readings": list(Reading.objects.filter(device__org=org).order_by("id").values_list(
                "id", "device_id", "at", "value", "humidity")),
        }
