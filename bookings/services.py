import secrets
import string

from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from bookings.models import Booking, Passenger
from core.audit import record_event
from flights.models import Flight


def _booking_code():
    alphabet = string.ascii_uppercase + "23456789"
    return "".join(secrets.choice(alphabet) for _ in range(10))


@transaction.atomic
def create_booking(*, owner, flight_id, passengers):
    if not 1 <= len(passengers) <= 6:
        raise ValidationError({"passengers": "A booking must include one to six passengers."})
    for name in passengers:
        if not isinstance(name, str) or not 2 <= len(name.strip()) <= 100:
            raise ValidationError({"passengers": "Passenger names must be 2 to 100 characters."})
        if any(ord(character) < 32 for character in name):
            raise ValidationError({"passengers": "Passenger names cannot contain control characters."})
    try:
        flight = Flight.objects.select_for_update().get(pk=flight_id)
    except Flight.DoesNotExist as exc:
        raise ValidationError({"flight": "Selected flight is not available."}) from exc
    if flight.depart_time <= timezone.now():
        raise ValidationError({"flight": "This flight is no longer bookable."})
    seat_count = len(passengers)
    updated = Flight.objects.filter(pk=flight.pk, seats_available__gte=seat_count).update(
        seats_available=F("seats_available") - seat_count
    )
    if not updated:
        raise ValidationError({"passengers": "There are not enough seats for this booking."})
    flight.refresh_from_db(fields=["seats_available"])
    booking = Booking.objects.create(
        owner=owner,
        flight=flight,
        booking_code=_booking_code(),
        total_price=flight.price * seat_count,
    )
    Passenger.objects.bulk_create([Passenger(booking=booking, full_name=name) for name in passengers])
    record_event(actor=owner, action="booking_created", target=booking)
    return booking


@transaction.atomic
def cancel_booking(*, booking):
    current = Booking.objects.select_for_update().select_related("flight").get(pk=booking.pk)
    if current.status != Booking.Status.CONFIRMED:
        raise ValidationError({"detail": "This booking can no longer be cancelled."})
    passenger_count = current.passengers.count()
    updated = Booking.objects.filter(pk=current.pk, status=Booking.Status.CONFIRMED).update(
        status=Booking.Status.CANCELLED,
        updated_at=timezone.now(),
    )
    if not updated:
        raise ValidationError({"detail": "This booking can no longer be cancelled."})
    Flight.objects.filter(pk=current.flight_id).update(
        seats_available=F("seats_available") + passenger_count
    )
    current.refresh_from_db()
    record_event(actor=current.owner, action="booking_cancelled", target=current)
    return current
