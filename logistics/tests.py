from datetime import timedelta
from uuid import uuid4

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Appointment, Device, Event, Member, Organization, Reading, Role, Service, Slot, Specimen
from .routing import route


class WorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = Organization.objects.create(slug="demo", name="Demo")
        cls.users = {}
        for role in Role:
            user = User.objects.create_user(role.value, password="SyntheticDemoOnly2026!")
            cls.users[role] = user
            Member.objects.create(user=user, org=cls.org, role=role)
        cls.service = Service.objects.create(org=cls.org, name="Synthetic Panel")
        cls.slot = Slot.objects.create(org=cls.org, start=timezone.now() + timedelta(hours=6), capacity=1)
        cls.sensor = Device.objects.create(org=cls.org, name="sensor-test")

    def auth(self, role):
        self.client = APIClient()
        self.client.force_login(self.users[role])

    def post(self, path, payload, expected, **headers):
        response = self.client.post("/api/" + path, payload, format="json", **headers)
        self.assertEqual(response.status_code, expected, response.data)
        return response.data

    def book(self):
        self.auth(Role.PATIENT)
        return self.post("appointments", dict(slot=self.slot.pk, service=self.service.pk, x=4, y=14), 201)["id"]

    def shipment(self):
        case = self.book()
        path = "appointments/" + case
        self.post(path, {"action": "consent"}, 200)
        self.auth(Role.DISPATCH)
        self.post(path, {"action": "assign"}, 200)
        self.auth(Role.COLLECTOR)
        token = str(uuid4())
        self.post(path, {"action": "collect", "verified": True}, 200, HTTP_IDEMPOTENCY_KEY=token)
        self.post(path, {"action": "collect", "verified": True}, 200, HTTP_IDEMPOTENCY_KEY=token)
        self.assertEqual(Specimen.objects.filter(appointment_id=case).count(), 1)
        self.post(path, {"action": "collect", "verified": False}, 409, HTTP_IDEMPOTENCY_KEY=token)
        self.post(path, {"action": "handover", "device": self.sensor.pk}, 200)
        return case, Specimen.objects.get(appointment_id=case).barcode

    def test_end_to_end_quality_hold_and_result(self):
        case, barcode = self.shipment()
        path = "appointments/" + case
        self.auth(Role.QUALITY)
        self.assertEqual(self.client.get("/api/telemetry").data["missing"], ["sensor-test"])
        normal = dict(device=self.sensor.pk, sample=str(uuid4()), value=50, humidity=42)
        self.post("telemetry", normal, 201)
        self.post("telemetry", normal, 200)
        self.assertEqual(Reading.objects.count(), 1)
        self.assertFalse(Specimen.objects.get(appointment_id=case).hold)
        self.post("telemetry", {**normal, "sample": str(uuid4()), "value": 90}, 201)
        self.assertTrue(Specimen.objects.get(appointment_id=case).hold)
        self.auth(Role.LAB)
        self.post(path, {"action": "receive", "barcode": "SF-BADCODE"}, 409)
        self.post(path, {"action": "receive", "barcode": barcode}, 200)
        self.post(path, {"action": "release", "note": "Unauthorized"}, 403)
        self.post(path, {"action": "accept"}, 409)
        self.auth(Role.QUALITY)
        self.post(path, {"action": "release"}, 409)
        self.post(path, {"action": "release", "note": "Reviewed fictional sensor history."}, 200)
        self.auth(Role.LAB)
        self.post(path, {"action": "accept"}, 200)
        self.post(path, {"action": "draft", "note": "Synthetic result A"}, 200)
        self.auth(Role.PATIENT)
        self.assertIsNone(self.client.get("/api/" + path).data["appointment"]["result"])
        self.auth(Role.QUALITY)
        self.post(path, {"action": "publish"}, 200)
        self.auth(Role.PATIENT)
        self.assertEqual(self.client.get("/api/" + path).data["appointment"]["result"], "Synthetic result A")
        self.assertEqual(len(self.client.get("/api/notifications").data), 1)
        self.assertEqual(Event.objects.filter(appointment_id=case, kind="collect").count(), 1)
        self.auth(Role.QUALITY)
        timing = self.client.get("/api/analytics").data["timing"]
        self.assertGreaterEqual(timing["transport_minutes"], 0)
        self.assertGreaterEqual(timing["lab_turnaround_minutes"], 0)

    def test_capacity_cancellation_and_scope(self):
        case = self.book()
        self.post("appointments", dict(slot=self.slot.pk, service=self.service.pk, x=16, y=14), 409)
        org = Organization.objects.create(slug="other", name="Other")
        other = User.objects.create_user("other-admin")
        Member.objects.create(user=other, org=org, role=Role.ADMIN)
        self.client.force_login(other)
        self.assertEqual(self.client.get("/api/appointments/" + case).status_code, 404)
        self.assertEqual(self.client.get("/api/overview").data["appointments"], 0)
        self.auth(Role.PATIENT)
        self.post("appointments/" + case, {"action": "cancel"}, 200)
        self.assertNotEqual(self.book(), case)

    def test_collector_slot_conflict(self):
        case = self.book()
        Slot.objects.filter(pk=self.slot.pk).update(capacity=2)
        second = self.book()
        self.auth(Role.DISPATCH)
        self.post("appointments/" + case, {"action": "assign"}, 200)
        self.post("appointments/" + second, {"action": "assign"}, 409)
        self.assertIsNone(Appointment.objects.get(pk=second).collector)

    def test_csrf_and_session_login(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.get("/api/csrf")
        token = self.client.cookies["csrftoken"].value
        login = {"username": "patient", "password": "SyntheticDemoOnly2026!"}
        self.post("login", login, 403)
        self.post("login", login, 200, HTTP_X_CSRFTOKEN=token)
        self.assertEqual(self.client.get("/api/session").data["role"], "patient")


    def test_staff_analytics_reconciles_and_is_tenant_scoped(self):
        self.shipment()
        self.auth(Role.PATIENT)
        self.assertEqual(self.client.get("/api/analytics").status_code, 403)
        self.auth(Role.DISPATCH)
        data = self.client.get("/api/analytics").data
        self.assertEqual(data["counts"]["booked"], 1)
        self.assertEqual(data["counts"]["collected"], 1)
        self.assertEqual(data["counts"]["in_transit"], 1)
        self.assertEqual(data["rates"]["completion"], 1)
        self.assertEqual(data["services"][0]["total"], 1)
        self.assertEqual(self.client.get("/api/analytics?start=2026-01-03&end=2026-01-01").status_code, 400)
        org = Organization.objects.create(slug="analytics-other", name="Other")
        other = User.objects.create_user("analytics-other")
        Member.objects.create(user=other, org=org, role=Role.ADMIN)
        self.client.force_login(other)
        self.assertEqual(self.client.get("/api/analytics").data["counts"]["booked"], 0)

    def test_predict_proxy_validates_scope_and_upstream_output(self):
        from unittest.mock import patch

        inputs = {"weekday": 1, "zone": 0}
        self.auth(Role.PATIENT)
        self.post("analytics/predict/forecast", inputs, 403)
        self.auth(Role.DISPATCH)
        with patch("logistics.insights.infer", return_value={"estimated_appointments": 18.5}) as model:
            result = self.post("analytics/predict/forecast", inputs, 200)
            self.assertEqual(result["prediction"]["estimated_appointments"], 18.5)
            self.post("analytics/predict/forecast", {"weekday": 9, "zone": 0}, 400)
            model.assert_called_once_with("forecast", inputs)
            model.return_value = {"estimated_appointments": "invalid"}
            self.post("analytics/predict/forecast", inputs, 503)

    def test_export_totals(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from django.core.management import call_command

        self.shipment()
        with TemporaryDirectory() as workdir:
            destination = Path(workdir) / "snapshot"
            call_command("export_analytics", "demo", destination)
            checks = json.loads((destination / "gold/checks.json").read_text(encoding="utf-8"))
            self.assertEqual(checks["appointments"], 1)
            self.assertEqual(checks["specimens"], 1)
            self.assertEqual(checks["events"], 5)
            self.assertEqual(len((destination / "bronze/events.jsonl").read_text().splitlines()), 5)
            import duckdb
            from openpyxl import load_workbook
            with duckdb.connect(str(destination / "specimenflow.duckdb"), read_only=True) as db:
                facts = db.execute("SELECT status, collected_at IS NOT NULL FROM fact_appointments").fetchall()
                self.assertEqual(facts, [("collected", True)])
                self.assertEqual(db.execute("SELECT count(*) FROM fact_specimens").fetchone()[0], 1)
            with (destination / "gold/specimenflow-analytics.xlsx").open("rb") as workbook:
                report = load_workbook(workbook, read_only=True)
                self.assertIn("fact_appointments", report.sheetnames)
                report.close()

class RouteTests(TestCase):
    def test_route_preserves_windows_and_does_not_increase_distance(self):
        stops = [{"id": "far", "start": 1, "x": 30, "y": 30},
                 {"id": "near", "start": 1, "x": 1, "y": 1},
                 {"id": "later", "start": 2, "x": 35, "y": 35}]
        result = route(stops)
        self.assertLess(result["distance"], result["baseline"])
        self.assertEqual([visit["start"] for visit in result["stops"]], [1, 1, 2])
        self.assertEqual(route([])["distance"], 0)
