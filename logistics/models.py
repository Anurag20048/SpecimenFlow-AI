import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class Role(models.TextChoices):
    PATIENT = "patient", "Patient"
    COLLECTOR = "collector", "Phlebotomist"
    DISPATCH = "dispatch", "Dispatch coordinator"
    LAB = "lab", "Laboratory technician"
    QUALITY = "quality", "Quality assurance"
    ADMIN = "admin", "Administrator"


def identifier():
    return uuid.uuid4().hex


class Organization(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=100)


class Member(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    org = models.ForeignKey(Organization, on_delete=models.PROTECT)
    role = models.CharField(max_length=12, choices=Role.choices)
    available = models.BooleanField(default=True)


class Service(models.Model):
    org = models.ForeignKey(Organization, on_delete=models.PROTECT)
    name = models.CharField(max_length=80)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["org", "name"], name="unique_service")]


class Slot(models.Model):
    org = models.ForeignKey(Organization, on_delete=models.PROTECT)
    start = models.DateTimeField()
    capacity = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["org", "start"], name="unique_slot"),
            models.CheckConstraint(condition=Q(capacity__gte=1), name="positive_slot_capacity"),
        ]


class Appointment(models.Model):
    id = models.CharField(primary_key=True, max_length=32, default=identifier, editable=False)
    org = models.ForeignKey(Organization, on_delete=models.PROTECT)
    patient = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="bookings")
    collector = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="assignments", null=True)
    service = models.ForeignKey(Service, on_delete=models.PROTECT)
    slot = models.ForeignKey(Slot, on_delete=models.PROTECT)
    x = models.PositiveSmallIntegerField()
    y = models.PositiveSmallIntegerField()
    state = models.CharField(default="booked", max_length=20)
    consent = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["org", "state"])]
        constraints = [models.UniqueConstraint(fields=["collector", "slot"],
            condition=Q(collector__isnull=False) & ~Q(state="cancelled"), name="collector_one_per_slot")]


class Device(models.Model):
    org = models.ForeignKey(Organization, on_delete=models.PROTECT)
    name = models.SlugField(max_length=60)
    active = models.BooleanField(default=True)
    last_seen = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["org", "name"], name="unique_device")]


class Specimen(models.Model):
    appointment = models.OneToOneField(Appointment, on_delete=models.PROTECT)
    barcode = models.CharField(max_length=35, unique=True, default=identifier)
    device = models.ForeignKey(Device, on_delete=models.PROTECT, null=True)
    stage = models.CharField(default="collected", max_length=18)
    hold = models.BooleanField(default=False)
    collected = models.DateTimeField(auto_now_add=True)
    result = models.CharField(max_length=300, blank=True)
    published = models.BooleanField(default=False)


class Event(models.Model):
    org = models.ForeignKey(Organization, on_delete=models.PROTECT)
    actor = models.ForeignKey(Member, on_delete=models.PROTECT)
    appointment = models.ForeignKey(Appointment, on_delete=models.PROTECT, null=True)
    kind = models.CharField(max_length=32)
    detail = models.CharField(max_length=300, blank=True)
    at = models.DateTimeField(auto_now_add=True)


class Reading(models.Model):
    device = models.ForeignKey(Device, on_delete=models.PROTECT)
    sample = models.UUIDField()
    value = models.FloatField()
    humidity = models.FloatField()
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["device", "sample"], name="unique_device_sample")]


class Notification(models.Model):
    recipient = models.ForeignKey(Member, on_delete=models.PROTECT)
    appointment = models.ForeignKey(Appointment, on_delete=models.PROTECT)
    text = models.CharField(max_length=140)
    read = models.BooleanField(default=False)
    at = models.DateTimeField(auto_now_add=True)


class Command(models.Model):
    actor = models.ForeignKey(Member, on_delete=models.PROTECT)
    key = models.UUIDField()
    digest = models.CharField(max_length=64)
    response = models.JSONField()
    status = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["actor", "key"], name="unique_actor_command")]
