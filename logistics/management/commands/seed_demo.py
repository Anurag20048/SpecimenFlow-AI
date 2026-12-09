import os
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from logistics.models import Device, Member, Organization, Role, Service, Slot


class Command(BaseCommand):
    help = "Initialize a synthetic workspace and optional role-specific demo accounts."

    @transaction.atomic
    def handle(self, **options):
        password = os.environ.get("SPECIMENFLOW_DEMO_PASSWORD")
        org, _ = Organization.objects.get_or_create(slug="synthetic-lab", defaults={"name": "Synthetic Lab"})
        for role in Role.values:
            if Member.objects.filter(org=org, user__username=role, role=role).exists():
                continue
            if not password or not 14 <= len(password) <= 128:
                raise CommandError("Set SPECIMENFLOW_DEMO_PASSWORD (14–128 characters).")
            if User.objects.filter(username=role).exists():
                raise CommandError(f"The demo username {role} is already reserved.")
            user = User.objects.create_user(role, password=password)
            Member.objects.create(user=user, org=org, role=role)
        for name in ["Synthetic routine panel", "Synthetic follow-up panel"]:
            Service.objects.get_or_create(org=org, name=name)
        Device.objects.get_or_create(org=org, name="demo-sensor")
        tomorrow = (timezone.now() + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
        for hour in range(6):
            Slot.objects.get_or_create(org=org, start=tomorrow + timedelta(hours=hour), defaults={"capacity": 5})
        self.stdout.write("Demo workspace ready. Accounts: " + ", ".join(Role.values))
