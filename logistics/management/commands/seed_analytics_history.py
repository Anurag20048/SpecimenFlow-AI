"""Generate repeatable historical synthetic records for reporting demonstrations."""
from datetime import datetime, timedelta
from hashlib import sha256

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from logistics.models import Appointment, Event, Member, Organization, Role, Service, Slot, Specimen


class Command(BaseCommand):
    help = "Populate 14 days of historical synthetic analytics for the demo workspace."

    def add_arguments(self, parser):
        parser.add_argument("--anchor", type=datetime.fromisoformat,
                            help="ISO timestamp to anchor the synthetic history. Default is today at 09:00 UTC.")

    @transaction.atomic
    def handle(self, **options):
        org = Organization.objects.select_for_update().filter(slug="synthetic-lab").first()
        if not org:
            raise CommandError("Initialize the synthetic workspace first.")
        roles = {row.role: row for row in Member.objects.filter(org=org).order_by("-id")}
        services = list(Service.objects.filter(org=org, active=True).order_by("id"))
        if not services or not all(role in roles for role in Role.values):
            raise CommandError("Run the demo seed command to create services and demo accounts.")
        anchor = options["anchor"] or timezone.now()
        if timezone.is_naive(anchor):
            anchor = timezone.make_aware(anchor)
        anchor = anchor.replace(hour=9, minute=0, second=0, microsecond=0)
        if anchor > timezone.now() + timedelta(days=1):
            raise CommandError("Choose a historical anchor.")
        created_count = 0
        for day in range(1, 15):
            for sequence in range(2 + day % 5):
                visit_at = anchor - timedelta(days=day) + timedelta(minutes=35 * sequence)
                key = sha256(f"sf-history:{org.id}:{visit_at.isoformat()}".encode()).hexdigest()[:32]
                if Appointment.objects.filter(pk=key).exists():
                    continue
                slot, _ = Slot.objects.get_or_create(org=org, start=visit_at, defaults={"capacity": 2})
                if Appointment.objects.filter(slot=slot).exclude(state="cancelled").count() >= slot.capacity:
                    continue
                ordinal = day * 6 + sequence
                status = "cancelled" if ordinal % 8 == 0 else "booked" if ordinal % 9 == 0 else "collected"
                collector = roles[Role.COLLECTOR] if status == "collected" else None
                if collector and Appointment.objects.filter(collector=collector, slot=slot).exclude(state="cancelled").exists():
                    continue
                visit = Appointment.objects.create(id=key, org=org, patient=roles[Role.PATIENT],
                    collector=collector, service=services[ordinal % len(services)], slot=slot,
                    x=ordinal % 40, y=(ordinal * 3) % 40, state=status, consent=collector is not None)
                created_count += 1
                self.record(org, visit, roles[Role.PATIENT], "booked", visit_at - timedelta(days=2))
                if status == "cancelled":
                    self.record(org, visit, roles[Role.PATIENT], "cancel", visit_at - timedelta(hours=4))
                    continue
                if not collector:
                    continue
                collected = visit_at + timedelta(minutes=ordinal % 18)
                handed = collected + timedelta(minutes=8)
                received = handed + timedelta(minutes=20 + ordinal % 35)
                published = received + timedelta(minutes=25 + ordinal % 65)
                rejected = ordinal % 11 == 0
                sample = Specimen.objects.create(appointment=visit, stage="rejected" if rejected else "accepted",
                    published=not rejected, result="" if rejected else "Historical synthetic result")
                Specimen.objects.filter(pk=sample.pk).update(collected=collected)
                for role, action, timestamp in [
                    (Role.PATIENT, "consent", visit_at - timedelta(days=1)),
                    (Role.DISPATCH, "assign", visit_at - timedelta(hours=4)),
                    (Role.COLLECTOR, "collect", collected),
                    (Role.COLLECTOR, "handover", handed),
                    (Role.LAB, "receive", received),
                    (Role.LAB, "reject" if rejected else "accept", received + timedelta(minutes=4)),
                ]:
                    self.record(org, visit, roles[role], action, timestamp)
                if rejected:
                    self.record(org, visit, roles[Role.QUALITY], "simulated_excursion", handed + timedelta(minutes=6))
                else:
                    self.record(org, visit, roles[Role.QUALITY], "publish", published)
        self.stdout.write(f"Created {created_count} historical synthetic appointments.")

    @staticmethod
    def record(org, visit, actor, kind, timestamp):
        row = Event.objects.create(org=org, appointment=visit, actor=actor, kind=kind)
        Event.objects.filter(pk=row.pk).update(at=timestamp)
