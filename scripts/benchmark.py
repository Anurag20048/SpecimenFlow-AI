"""Measure booking throughput via Django's real test client and a temporary SQLite file."""
import json
import math
import os
import platform
import secrets
import sys
import tempfile
import time
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

with tempfile.TemporaryDirectory() as directory:
    os.environ.update(DJANGO_SETTINGS_MODULE="logistics.settings", SPECIMENFLOW_DB=str(Path(directory) / "bench.db"),
                      SPECIMENFLOW_SECRET=secrets.token_urlsafe(40))
    import django

    django.setup()
    from django.core.management import call_command
    from django.utils import timezone
    from rest_framework.test import APIClient
    from logistics.models import Appointment, Member, Role, Service, Slot

    call_command("migrate", verbosity=0)
    os.environ["SPECIMENFLOW_DEMO_PASSWORD"] = secrets.token_urlsafe(16)
    call_command("seed_demo")
    patient = Member.objects.get(role=Role.PATIENT)
    service = Service.objects.filter(org=patient.org).first()
    client = APIClient()
    client.force_login(patient.user)
    results = []

    for count in [100, 1000]:
        before = Appointment.objects.count()
        durations = []
        started = time.perf_counter()
        for index in range(count):
            if index % 100 == 0:
                slot = Slot.objects.create(org=patient.org, capacity=100,
                    start=timezone.now() + timedelta(days=3, seconds=index))
            tick = time.perf_counter()
            response = client.post("/api/appointments", {"service": service.pk, "slot": slot.pk,
                                   "x": index % 100, "y": index % 100}, format="json")
            if response.status_code != 201:
                raise RuntimeError(response.data)
            durations.append((time.perf_counter() - tick) * 1000)
        elapsed = time.perf_counter() - started
        assert Appointment.objects.count() - before == count
        durations.sort()
        results.append({"bookings": count, "seconds": round(elapsed, 3), "per_second": round(count / elapsed, 2),
                        "p95_ms": round(durations[math.ceil(count * .95) - 1], 2), "failed": 0})

    report = {"environment": platform.platform(), "python": platform.python_version(),
              "mode": "Sequential Django in-process requests and file-backed SQLite", "results": results}
    (ROOT / "docs/benchmark.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
