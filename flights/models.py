import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Flight(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    flight_number = models.CharField(max_length=12)
    origin = models.CharField(max_length=3)
    destination = models.CharField(max_length=3)
    depart_time = models.DateTimeField()
    arrive_time = models.DateTimeField()
    price = models.DecimalField(max_digits=9, decimal_places=2)
    capacity = models.PositiveSmallIntegerField(default=180)
    seats_available = models.PositiveSmallIntegerField(default=180)
    aircraft = models.CharField(max_length=80)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["depart_time"]
        constraints = [
            models.UniqueConstraint(fields=["flight_number", "depart_time"], name="unique_flight_departure"),
            models.CheckConstraint(condition=models.Q(price__gte=0), name="flight_price_nonnegative"),
            models.CheckConstraint(
                condition=models.Q(seats_available__lte=models.F("capacity")),
                name="flight_seats_within_capacity",
            ),
            models.CheckConstraint(
                condition=models.Q(arrive_time__gte=models.F("depart_time")),
                name="flight_arrival_after_departure",
            ),
        ]
        indexes = [
            models.Index(fields=["origin", "destination", "depart_time"]),
            models.Index(fields=["flight_number"]),
        ]

    def __str__(self):
        return f"{self.flight_number}: {self.origin} to {self.destination}"


class Review(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    flight = models.ForeignKey(Flight, on_delete=models.CASCADE, related_name="reviews")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    text = models.CharField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["flight", "owner"], name="unique_review_per_user_flight"),
            models.CheckConstraint(condition=models.Q(rating__gte=1, rating__lte=5), name="review_rating_range"),
        ]
        indexes = [models.Index(fields=["flight", "created_at"])]

    def __str__(self):
        return f"{self.rating}/5 review for {self.flight.flight_number}"
