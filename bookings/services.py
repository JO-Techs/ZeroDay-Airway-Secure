import hashlib
import hmac
import json
import secrets
import string
import uuid

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError
from rest_framework import status

from bookings.models import Booking, Passenger
from accounts.models import Profile
from accounts.security_tokens import checkout_token_digest
from core.audit import record_event
from flights.models import Flight


def _booking_code():
    alphabet = string.ascii_uppercase + "23456789"
    return "".join(secrets.choice(alphabet) for _ in range(10))


class IdempotencyConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This idempotency key was already used for a different booking request."
    default_code = "idempotency_conflict"


def _request_fingerprint(flight_id, passengers):
    payload = json.dumps(
        {"flight": str(flight_id), "passengers": passengers},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _find_idempotent_booking(*, owner, idempotency_key, fingerprint):
    booking = Booking.objects.filter(owner=owner, idempotency_key=idempotency_key).first()
    if booking is not None:
        if booking.request_fingerprint != fingerprint:
            raise IdempotencyConflict()
        return booking
    return None


def _consume_checkout_token(*, owner, checkout_token):
    try:
        token = uuid.UUID(str(checkout_token))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValidationError({"X-Checkout-Token": "A valid checkout token is required."}) from exc

    updated = Profile.objects.filter(
        user=owner,
        checkout_token_hash=checkout_token_digest(token),
        checkout_expires_at__gt=timezone.now(),
    ).update(checkout_token_hash="", checkout_expires_at=None)
    if not updated:
        raise ValidationError({"X-Checkout-Token": "Checkout expired or is active in another tab."})


@transaction.atomic
def create_booking(*, owner, flight_id, passengers, idempotency_key, checkout_token):
    if not 1 <= len(passengers) <= 6:
        raise ValidationError({"passengers": "A booking must include one to six passengers."})
    normalized_passengers = []
    for name in passengers:
        if not isinstance(name, str):
            raise ValidationError({"passengers": "Passenger names must be 2 to 100 characters."})
        name = name.strip()
        if not 2 <= len(name) <= 100:
            raise ValidationError({"passengers": "Passenger names must be 2 to 100 characters."})
        if any(ord(character) < 32 for character in name):
            raise ValidationError({"passengers": "Passenger names cannot contain control characters."})
        normalized_passengers.append(name)
    try:
        idempotency_key = uuid.UUID(str(idempotency_key))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValidationError({"Idempotency-Key": "A valid UUID idempotency key is required."}) from exc
    try:
        checkout_token = uuid.UUID(str(checkout_token))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValidationError({"X-Checkout-Token": "A valid checkout token is required."}) from exc

    fingerprint = _request_fingerprint(flight_id, normalized_passengers)
    existing = _find_idempotent_booking(
        owner=owner,
        idempotency_key=idempotency_key,
        fingerprint=fingerprint,
    )
    if existing is not None:
        return existing, True

    try:
        flight = Flight.objects.select_for_update().get(pk=flight_id)
    except Flight.DoesNotExist as exc:
        raise ValidationError({"flight": "Selected flight is not available."}) from exc
    try:
        with transaction.atomic():
            existing = _find_idempotent_booking(
                owner=owner,
                idempotency_key=idempotency_key,
                fingerprint=fingerprint,
            )
            if existing is not None:
                return existing, True
            if flight.depart_time <= timezone.now():
                raise ValidationError({"flight": "This flight is no longer bookable."})
            _consume_checkout_token(owner=owner, checkout_token=checkout_token)
            seat_count = len(normalized_passengers)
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
                idempotency_key=idempotency_key,
                request_fingerprint=fingerprint,
                total_price=flight.price * seat_count,
            )
            Passenger.objects.bulk_create(
                [Passenger(booking=booking, full_name=name) for name in normalized_passengers]
            )
            record_event(actor=owner, action="booking_created", target=booking)
    except IntegrityError:
        existing = _find_idempotent_booking(
            owner=owner,
            idempotency_key=idempotency_key,
            fingerprint=fingerprint,
        )
        if existing is not None:
            return existing, True
        raise
    return booking, False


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
