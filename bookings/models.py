import uuid

from django.conf import settings
from django.db import models

from core.fields import EncryptedTextField
from flights.models import Flight


class Booking(models.Model):
    class Status(models.TextChoices):
        CONFIRMED = "CONFIRMED", "Confirmed"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="bookings")
    flight = models.ForeignKey(Flight, on_delete=models.PROTECT, related_name="bookings")
    booking_code = models.CharField(max_length=12, unique=True)
    idempotency_key = models.UUIDField(default=uuid.uuid4, editable=False)
    request_fingerprint = models.CharField(max_length=64, blank=True, default="")
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.CONFIRMED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=models.Q(total_price__gte=0), name="booking_total_nonnegative"),
            models.UniqueConstraint(
                fields=["owner", "idempotency_key"],
                name="booking_owner_idempotency_unique",
            ),
        ]
        indexes = [
            models.Index(fields=["owner", "status", "created_at"]),
            models.Index(fields=["flight", "status"]),
        ]

    def __str__(self):
        return self.booking_code


class Passenger(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="passengers")
    full_name = EncryptedTextField(max_length=100)

    def __str__(self):
        return self.full_name
