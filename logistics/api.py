import csv
import hashlib
import json
import math
import uuid
from datetime import timedelta

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import F
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.exceptions import NotAuthenticated, PermissionDenied, ValidationError, APIException
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from .models import Appointment, Command, Device, Event, Member, Notification, Organization, Reading, Role, Service, Slot, Specimen
from .routing import route


class Conflict(APIException):
    status_code = 409
    default_detail = "The record cannot be changed in its current state."


class LoginThrottle(AnonRateThrottle):
    rate = "12/min"


class Login(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)


class Booking(serializers.Serializer):
    service = serializers.IntegerField(min_value=1)
    slot = serializers.IntegerField(min_value=1)
    x = serializers.IntegerField(min_value=0, max_value=99)
    y = serializers.IntegerField(min_value=0, max_value=99)


class Operation(serializers.Serializer):
    action = serializers.ChoiceField(choices=[
        "consent", "assign", "collect", "handover", "receive", "accept", "reject",
        "release", "draft", "publish", "cancel", "reschedule",
    ])
    collector = serializers.IntegerField(required=False, min_value=1)
    device = serializers.IntegerField(required=False, min_value=1)
    slot = serializers.IntegerField(required=False, min_value=1)
    barcode = serializers.RegexField(r"^SF-[A-Z0-9]{6,28}$", required=False)
    verified = serializers.BooleanField(required=False)
    note = serializers.CharField(required=False, max_length=300, allow_blank=True)


class Telemetry(serializers.Serializer):
    device = serializers.IntegerField(min_value=1)
    sample = serializers.UUIDField()
    value = serializers.FloatField(min_value=-100, max_value=150)
    humidity = serializers.FloatField(min_value=0, max_value=100)

    def validate(self, values):
        if not all(math.isfinite(values[field]) for field in ("value", "humidity")):
            raise serializers.ValidationError("Telemetry values must be finite.")
        return values


class DirectoryInput(serializers.Serializer):
    kind = serializers.ChoiceField(choices=["slot", "device", "service", "account"])
    name = serializers.CharField(required=False, max_length=80)
    role = serializers.ChoiceField(choices=Role.values, required=False)
    password = serializers.CharField(required=False, min_length=14, max_length=128, trim_whitespace=False, write_only=True)
    start = serializers.DateTimeField(required=False)
    capacity = serializers.IntegerField(required=False, min_value=1, max_value=100)


def parse(serializer, request):
    schema = serializer(data=request.data)
    schema.is_valid(raise_exception=True)
    return schema.validated_data


def member(request, *roles):
    account = Member.objects.filter(user=request.user).select_related("org").first()
    if account is None or roles and account.role not in roles:
        raise PermissionDenied()
    return account


def event(actor, kind, appointment=None, detail=""):
    Event.objects.create(org=actor.org, actor=actor, kind=kind, appointment=appointment, detail=detail)


def locked_org(actor):
    Organization.objects.select_for_update().get(pk=actor.org_id)


def viewable(actor):
    result = Appointment.objects.filter(org=actor.org).select_related("slot", "service", "collector__user", "specimen")
    if actor.role == Role.PATIENT:
        return result.filter(patient=actor)
    if actor.role == Role.COLLECTOR:
        return result.filter(collector=actor)
    if actor.role == Role.LAB:
        return result.filter(specimen__isnull=False)
    return result


def row(item, actor):
    sample = getattr(item, "specimen", None)
    return {
        "id": item.pk, "service": item.service.name, "start": item.slot.start, "state": item.state,
        "collector": item.collector.user.username if item.collector else None,
        "consent": item.consent, "x": item.x, "y": item.y,
        "barcode": sample.barcode if sample and actor.role != Role.PATIENT else None,
        "stage": sample.stage if sample else None, "hold": sample.hold if sample and actor.role != Role.PATIENT else False,
        "result": sample.result if sample and (sample.published and actor.role == Role.PATIENT or actor.role in
                                               (Role.LAB, Role.QUALITY, Role.ADMIN)) else None,
        "published": sample.published if sample else False,
    }


def idempotency_key(request):
    key = request.headers.get("Idempotency-Key")
    if not key:
        return None
    try:
        return uuid.UUID(key)
    except ValueError as error:
        raise ValidationError("Idempotency-Key must be a UUID.") from error


def claim(request, actor):
    key = idempotency_key(request)
    if not key:
        return None, "", None
    digest = hashlib.sha256(json.dumps([request.path, request.data], sort_keys=True).encode()).hexdigest()
    previous = Command.objects.filter(actor=actor, key=key).first()
    if previous and previous.digest != digest:
        raise Conflict("The idempotency key was used for a different request.")
    return key, digest, previous


def completed(actor, token, response, status=200):
    key, digest, previous = token
    if key and not previous:
        Command.objects.create(actor=actor, key=key, digest=digest, response=response, status=status)
    return Response(response, status=status)


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    Organization.objects.exists()
    return Response({"status": "up", "data": "synthetic"})


@api_view(["GET"])
@permission_classes([AllowAny])
@ensure_csrf_cookie
def csrf(request):
    return Response({"ready": True})


@extend_schema(request=Login, responses={200: dict})
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([LoginThrottle])
def sign_in(request):
    SessionAuthentication().enforce_csrf(request)
    data = parse(Login, request)
    user = authenticate(request, **data)
    if not user or not Member.objects.filter(user=user).exists():
        raise NotAuthenticated("Check your username and password.")
    login(request, user)
    return Response({"username": user.username})


@api_view(["GET"])
def session(request):
    actor = member(request)
    return Response({"username": actor.user.username, "role": actor.role, "organization": actor.org.name})


@api_view(["POST"])
def sign_out(request):
    logout(request)
    return Response(status=204)


def verify_slot(actor, slot_id):
    slot = get_object_or_404(Slot, org=actor.org, pk=slot_id)
    if slot.start <= timezone.now():
        raise Conflict("Select a future appointment slot.")
    if Appointment.objects.filter(slot=slot).exclude(state="cancelled").count() >= slot.capacity:
        raise Conflict("This appointment slot has reached capacity.")
    return slot


@extend_schema(methods=["POST"], request=Booking, responses={201: dict})
@api_view(["GET", "POST"])
def appointments(request):
    actor = member(request)
    if request.method == "GET":
        return Response([row(item, actor) for item in viewable(actor).order_by("-slot__start")[:200]])
    member(request, Role.PATIENT)
    data = parse(Booking, request)
    with transaction.atomic():
        locked_org(actor)
        token = claim(request, actor)
        if token[2]:
            return Response(token[2].response, status=token[2].status)
        slot = verify_slot(actor, data["slot"])
        service = get_object_or_404(Service, pk=data["service"], org=actor.org, active=True)
        item = Appointment.objects.create(org=actor.org, patient=actor, service=service, slot=slot, x=data["x"], y=data["y"])
        event(actor, "booked", item)
        return completed(actor, token, {"id": item.pk}, 201)


def detail(actor, item):
    events = Event.objects.filter(appointment=item).order_by("id")
    if actor.role == Role.PATIENT:
        events = events.filter(kind__in=["booked", "consent", "assign", "collect", "publish", "cancel", "reschedule"])
    return {"appointment": row(item, actor),
            "timeline": list(events.values("kind", "at", "detail") if actor.role != Role.PATIENT else events.values("kind", "at"))}


def require(actor, roles, condition=True):
    if actor.role not in roles:
        raise PermissionDenied()
    if not condition:
        raise Conflict()


def assign(actor, appointment, selected):
    require(actor, [Role.DISPATCH], appointment.state in ["booked", "assigned"] and appointment.slot.start > timezone.now())
    available = Member.objects.filter(org=actor.org, role=Role.COLLECTOR, available=True, user__is_active=True)
    busy = Appointment.objects.filter(org=actor.org, slot=appointment.slot).exclude(state="cancelled").exclude(pk=appointment.pk)
    available = available.exclude(pk__in=busy.values("collector_id").filter(collector__isnull=False))
    if selected is not None:
        available = available.filter(pk=selected)
    loads = Appointment.objects.filter(org=actor.org, state="assigned")
    collectors = list(available.order_by("pk"))
    if not collectors:
        raise Conflict("No collector is available for this time slot.")
    employee = min(collectors, key=lambda candidate: loads.filter(collector=candidate).count())
    appointment.collector, appointment.state = employee, "assigned"
    appointment.save(update_fields=["collector", "state"])


def operate(actor, item, data):
    action = data["action"]
    sample = getattr(item, "specimen", None)
    note = data.get("note", "")
    if action == "assign":
        assign(actor, item, data.get("collector"))
    elif action == "consent":
        require(actor, [Role.PATIENT], item.state in ["booked", "assigned"])
        item.consent = True
        item.save(update_fields=["consent"])
    elif action == "cancel":
        require(actor, [Role.PATIENT], item.state in ["booked", "assigned"])
        item.state, item.collector = "cancelled", None
        item.save(update_fields=["state", "collector"])
    elif action == "reschedule":
        require(actor, [Role.PATIENT], item.state in ["booked", "assigned"])
        if item.slot_id == data.get("slot"):
            raise Conflict("Select a different slot.")
        item.slot, item.collector, item.state = verify_slot(actor, data.get("slot")), None, "booked"
        item.save(update_fields=["slot", "collector", "state"])
    elif action == "collect":
        require(actor, [Role.COLLECTOR], item.state == "assigned" and item.consent and data.get("verified") and not sample)
        barcode = data.get("barcode") or ("SF-" + uuid.uuid4().hex[:20].upper())
        if Specimen.objects.filter(barcode=barcode).exists():
            raise Conflict("This barcode is already registered.")
        sample = Specimen.objects.create(appointment=item, barcode=barcode)
        item.state = "collected"
        item.save(update_fields=["state"])
    elif action == "handover":
        require(actor, [Role.COLLECTOR], sample and sample.stage == "collected")
        device = get_object_or_404(Device, pk=data.get("device"), org=actor.org, active=True)
        if Specimen.objects.filter(device=device, stage="transporting").exists():
            raise Conflict("The device is already paired to an active delivery.")
        sample.device, sample.stage = device, "transporting"
        sample.save(update_fields=["device", "stage"])
    elif action == "receive":
        require(actor, [Role.LAB], sample and sample.stage == "transporting" and data.get("barcode") == sample.barcode)
        sample.stage = "received"
        sample.save(update_fields=["stage"])
    elif action in ["accept", "reject", "release", "draft", "publish"]:
        require(actor, [Role.QUALITY] if action in ["release", "publish"] else [Role.LAB])
        if not sample:
            raise Conflict()
        if action == "release":
            if not sample.hold or sample.stage != "received" or not note:
                raise Conflict("Review a received held specimen and enter a justification.")
            sample.hold = False
        elif action == "accept":
            if sample.stage != "received" or sample.hold:
                raise Conflict("The specimen must be received and free of quality holds.")
            sample.stage = "accepted"
        elif action == "reject":
            if sample.stage != "received" or not note:
                raise Conflict("Enter a reason for rejecting a received specimen.")
            sample.stage = "rejected"
        elif action == "draft":
            if sample.stage != "accepted" or sample.hold or sample.published or not note:
                raise Conflict("Enter a synthetic result for an accepted specimen.")
            sample.result = note
            note = ""
        else:
            if sample.stage != "accepted" or sample.hold or not sample.result or sample.published:
                raise Conflict("An accepted specimen needs a draft result before publication.")
            sample.published = True
            Notification.objects.create(recipient=item.patient, appointment=item, text="Your synthetic report is available.")
        sample.save(update_fields=["stage", "hold", "result", "published"])
    event(actor, action, item, note)


@extend_schema(methods=["POST"], request=Operation, responses={200: dict})
@api_view(["GET", "POST"])
def appointment(request, identifier):
    actor = member(request)
    if request.method == "GET":
        return Response(detail(actor, get_object_or_404(viewable(actor), pk=identifier)))
    data = parse(Operation, request)
    with transaction.atomic():
        locked_org(actor)
        token = claim(request, actor)
        if token[2]:
            return Response(token[2].response, status=token[2].status)
        item = get_object_or_404(viewable(actor), pk=identifier)
        operate(actor, item, data)
        return completed(actor, token, {"id": item.pk, "action": data["action"]})


@extend_schema(methods=["POST"], request=DirectoryInput, responses={201: dict})
@api_view(["GET", "POST"])
def directory(request):
    actor = member(request)
    org = actor.org
    if request.method == "GET":
        slots = Slot.objects.filter(org=org, start__gt=timezone.now()).order_by("start")[:100]
        return Response({
            "slots": [{"id": slot.pk, "start": slot.start, "remaining": slot.capacity -
                       Appointment.objects.filter(slot=slot).exclude(state="cancelled").count()} for slot in slots],
            "services": list(Service.objects.filter(org=org, active=True).values("id", "name")),
            "devices": list(Device.objects.filter(org=org, active=True).values("id", "name")) if actor.role != Role.PATIENT else [],
            "collectors": [{"id": employee.pk, "name": employee.user.username} for employee in
                           Member.objects.filter(org=org, role=Role.COLLECTOR, available=True).select_related("user")]
                          if actor.role in [Role.ADMIN, Role.DISPATCH] else [],
        })
    require(actor, [Role.ADMIN])
    data = parse(DirectoryInput, request)
    kind, name = data["kind"], data.get("name")
    with transaction.atomic():
        locked_org(actor)
        if kind == "slot":
            if not data.get("start") or not data.get("capacity") or data["start"] <= timezone.now():
                raise ValidationError("Enter a future slot and its capacity.")
            record, created = Slot.objects.get_or_create(org=org, start=data["start"], defaults={"capacity": data["capacity"]})
        elif kind == "service" and name:
            record, created = Service.objects.get_or_create(org=org, name=name)
        elif kind == "device" and name:
            slug = serializers.SlugField(max_length=60).run_validation(name)
            record, created = Device.objects.get_or_create(org=org, name=slug)
        elif kind == "account" and name and data.get("role") and data.get("password"):
            username = serializers.RegexField(r"^[a-z0-9][a-z0-9_-]{2,59}$").run_validation(name)
            if User.objects.filter(username=username).exists():
                raise Conflict("This username is already in use.")
            record = User.objects.create_user(username=username, password=data["password"])
            Member.objects.create(user=record, org=org, role=data["role"])
            created = True
        else:
            raise ValidationError("Provide the required directory fields.")
        if not created:
            raise Conflict("That record already exists.")
        event(actor, "directory_" + kind, detail=str(record.pk))
        return Response({"id": record.pk}, status=201)


@extend_schema(methods=["POST"], request=Telemetry, responses={201: dict})
@api_view(["GET", "POST"])
def telemetry(request):
    actor = member(request, Role.QUALITY, Role.ADMIN)
    if request.method == "GET":
        now = timezone.now()
        recent = Reading.objects.filter(device__org=actor.org).order_by("-at")[:100]
        active = Device.objects.filter(org=actor.org, specimen__stage="transporting").distinct()
        stale = [d.name for d in active if d.last_seen is None or now - d.last_seen > timedelta(minutes=5)]
        return Response({"readings": list(recent.values("device__name", "at", "value", "humidity")),
                         "missing": stale,
                         "holds": Specimen.objects.filter(appointment__org=actor.org, hold=True, stage__in=["transporting", "received"]).count()})
    data = parse(Telemetry, request)
    with transaction.atomic():
        locked_org(actor)
        device = get_object_or_404(Device, org=actor.org, pk=data["device"], active=True)
        reading, created = Reading.objects.get_or_create(device=device, sample=data["sample"],
            defaults={"value": data["value"], "humidity": data["humidity"]})
        if not created and (reading.value != data["value"] or reading.humidity != data["humidity"]):
            raise Conflict("This sample ID belongs to a different reading.")
        if created:
            device.last_seen = reading.at
            device.save(update_fields=["last_seen"])
            # Fictional alert band for the simulator only.
            if not 40 <= reading.value <= 60:
                for sample in Specimen.objects.filter(device=device, stage="transporting", hold=False):
                    sample.hold = True
                    sample.save(update_fields=["hold"])
                    event(actor, "simulated_excursion", sample.appointment, "Synthetic reading outside the simulator band.")
        return Response({"id": reading.pk, "duplicate": not created}, status=201 if created else 200)


@api_view(["GET"])
def routes(request):
    actor = member(request, Role.COLLECTOR, Role.DISPATCH, Role.ADMIN)
    visits = viewable(actor).filter(state="assigned").order_by("created")
    return Response(route(list(visits.values("id", "x", "y", start=F("slot__start")))))


@api_view(["GET"])
def notifications(request):
    actor = member(request)
    return Response(list(Notification.objects.filter(recipient=actor).order_by("-at").values("id", "text", "appointment_id", "at")[:100]))


@api_view(["GET"])
def overview(request):
    actor = member(request, Role.ADMIN, Role.DISPATCH, Role.QUALITY, Role.LAB)
    visits = Appointment.objects.filter(org=actor.org)
    return Response({"appointments": visits.count(), "unassigned": visits.filter(state="booked").count(),
        "in_transit": Specimen.objects.filter(appointment__org=actor.org, stage="transporting").count(),
        "holds": Specimen.objects.filter(appointment__org=actor.org, hold=True, stage__in=["transporting", "received"]).count(),
        "published": Specimen.objects.filter(appointment__org=actor.org, published=True).count()})


@api_view(["GET"])
def export(request):
    actor = member(request, Role.ADMIN, Role.DISPATCH, Role.QUALITY)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="specimenflow-operations.csv"'
    writer = csv.writer(response)
    writer.writerow(["workflow_state", "appointment_count"])
    for state in ["booked", "assigned", "collected", "cancelled"]:
        writer.writerow([state, Appointment.objects.filter(org=actor.org, state=state).count()])
    return response
