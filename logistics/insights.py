"""Tenant-scoped operational reporting and synthetic model inference."""
import json
import math
import os
import urllib.error
import urllib.request
from datetime import date, timedelta

from django.db.models import Avg, Count, F, Min, Q
from django.db.models.functions import TruncDate
from django.utils import timezone
from drf_spectacular.utils import PolymorphicProxySerializer, extend_schema
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response

from .api import member, parse
from .models import Appointment, Event, Member, Role, Specimen

STAFF = (Role.ADMIN, Role.DISPATCH, Role.QUALITY, Role.LAB)


class Period(serializers.Serializer):
    start = serializers.DateField(required=False)
    end = serializers.DateField(required=False)

    def validate(self, data):
        today = timezone.now().date()
        end = data.get("end", today + timedelta(days=7))
        start = data.get("start", today - timedelta(days=29))
        if not 0 <= (end - start).days <= 365:
            raise ValidationError("Choose an inclusive date range of up to 366 days.")
        if end >= date.max:
            raise ValidationError("Choose an end date below the maximum supported date.")
        return {"start": start, "end": end}


class Forecast(serializers.Serializer):
    weekday = serializers.IntegerField(min_value=0, max_value=6)
    zone = serializers.IntegerField(min_value=0, max_value=2)


class Delay(serializers.Serializer):
    distance = serializers.FloatField(min_value=0, max_value=22)
    active_bookings = serializers.IntegerField(min_value=1, max_value=11)
    hour = serializers.IntegerField(min_value=8, max_value=17)


class Signal(serializers.Serializer):
    value = serializers.FloatField(min_value=-100, max_value=150)
    humidity = serializers.FloatField(min_value=0, max_value=100)


MODELS = {
    "forecast": (Forecast, "estimated_appointments"),
    "delay": (Delay, "estimated_delay_minutes"),
    "anomaly": (Signal, "score"),
}


def rate(numerator, denominator):
    return round(numerator / denominator, 4) if denominator else None


@api_view(["GET"])
def summary(request):
    actor = member(request, *STAFF)
    form = Period(data=request.query_params)
    form.is_valid(raise_exception=True)
    start, end = form.validated_data["start"], form.validated_data["end"]
    visits = Appointment.objects.filter(org=actor.org, slot__start__date__range=(start, end))
    counts = visits.aggregate(booked=Count("id"), collected=Count("id", filter=Q(state="collected")),
                              cancelled=Count("id", filter=Q(state="cancelled")))
    samples = Specimen.objects.filter(appointment__in=visits)
    sample_counts = samples.aggregate(
        specimens=Count("id"), in_transit=Count("id", filter=Q(stage="transporting")),
        received=Count("id", filter=Q(stage__in=["received", "accepted", "rejected"])),
        accepted=Count("id", filter=Q(stage="accepted")), rejected=Count("id", filter=Q(stage="rejected")),
        holds=Count("id", filter=Q(hold=True, stage__in=["transporting", "received"])),
        published=Count("id", filter=Q(published=True)),
    )
    events = Event.objects.filter(org=actor.org, appointment__in=visits)
    durations = samples.annotate(
        handed=Min("appointment__event__at", filter=Q(appointment__event__kind="handover")),
        received=Min("appointment__event__at", filter=Q(appointment__event__kind="receive")),
        released=Min("appointment__event__at", filter=Q(appointment__event__kind="publish")),
    )
    transport = durations.filter(received__gte=F("handed")).aggregate(mean=Avg(F("received") - F("handed")))["mean"]
    turnaround = durations.filter(released__gte=F("received")).aggregate(mean=Avg(F("released") - F("received")))["mean"]
    trend = list(visits.annotate(date=TruncDate("slot__start")).values("date")
                 .annotate(total=Count("id"), collected=Count("id", filter=Q(state="collected"))).order_by("date"))
    services = list(visits.values("service__name").annotate(total=Count("id"),
                    collected=Count("id", filter=Q(state="collected"))).order_by("-total", "service__name")[:25])
    workforce = list(visits.exclude(collector=None).values("collector__user__username")
                     .annotate(assigned=Count("id"), collected=Count("id", filter=Q(state="collected")))
                     .order_by("-assigned", "collector__user__username")[:25])
    return Response({
        "start": start, "end": end, "counts": {**counts, **sample_counts,
            "excursions": events.filter(kind="simulated_excursion").count(),
            "available_collectors": Member.objects.filter(org=actor.org, role=Role.COLLECTOR,
                                                           available=True, user__is_active=True).count()},
        "rates": {"completion": rate(counts["collected"], counts["booked"] - counts["cancelled"]),
                  "rejection": rate(sample_counts["rejected"], sample_counts["accepted"] + sample_counts["rejected"])},
        "timing": {
            "transport_minutes": round(transport.total_seconds() / 60, 2) if transport is not None else None,
            "lab_turnaround_minutes": round(turnaround.total_seconds() / 60, 2) if turnaround is not None else None,
        },
        "trend": trend, "services": services, "workforce": workforce,
    })


class InferenceUnavailable(APIException):
    status_code = 503
    default_detail = "The synthetic model service is unavailable. Start the local intelligence service and try again."


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def infer(kind, inputs):
    origin = os.environ.get("SPECIMENFLOW_INTELLIGENCE_URL", "http://127.0.0.1:8091").rstrip("/")
    request = urllib.request.Request(f"{origin}/{kind}", data=json.dumps(inputs, allow_nan=False).encode(),
                                     headers={"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(request, timeout=3) as response:
            return json.loads(response.read(8192))
    except (OSError, ValueError):
        raise InferenceUnavailable() from None


@extend_schema(request=PolymorphicProxySerializer(component_name="PredictionInput",
    serializers=[Forecast, Delay, Signal], resource_type_field_name=None),
    responses={200: dict}, description="Use fields for the selected synthetic model.")
@api_view(["POST"])
def prediction(request, kind):
    member(request, Role.ADMIN, Role.DISPATCH, Role.QUALITY)
    if kind not in MODELS:
        raise ValidationError("Choose forecast, delay or anomaly.")
    serializer, output = MODELS[kind]
    inputs = parse(serializer, request)
    if not all(math.isfinite(v) for v in inputs.values()):
        raise ValidationError("Model inputs must be finite.")
    result = infer(kind, inputs)
    if not isinstance(result, dict):
        raise InferenceUnavailable()
    value = result.get(output)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise InferenceUnavailable()
    payload = {output: value}
    if kind == "anomaly":
        if not isinstance(result.get("anomaly"), bool):
            raise InferenceUnavailable()
        payload["anomaly"] = result["anomaly"]
    return Response({"model": "synthetic-logistics-v1", "scenario": "synthetic", "prediction": payload})
