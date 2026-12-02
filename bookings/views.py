import io

from django.contrib import messages
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from rest_framework.exceptions import ValidationError

from bookings.models import Booking
from bookings.services import IdempotencyConflict, cancel_booking, create_booking
from core.audit import record_event
from core.throttles import allow_form_attempt
from flights.models import Flight


def booking_list(request):
    if not request.user.is_authenticated:
        return redirect("login")
    bookings = Booking.objects.filter(owner=request.user).select_related("flight").prefetch_related("passengers")
    return render(request, "bookings/list.html", {"bookings": bookings})


def booking_detail(request, booking_id):
    if not request.user.is_authenticated:
        return redirect("login")
    booking = get_object_or_404(
        Booking.objects.filter(owner=request.user).select_related("flight").prefetch_related("passengers"),
        pk=booking_id,
    )
    return render(request, "bookings/detail.html", {"booking": booking})


@require_POST
def booking_create(request, flight_id):
    if not request.user.is_authenticated:
        return redirect("login")
    flight = get_object_or_404(Flight, pk=flight_id)
    passengers = [name.strip() for name in request.POST.getlist("passenger_name") if name.strip()]
    if not passengers or len(passengers) > 6 or any(len(name) > 100 for name in passengers):
        messages.error(request, "Enter between one and six valid passenger names.")
        return redirect("flight-detail", flight_id=flight.pk)
    if not allow_form_attempt(request, scope="booking", limit=10, window_seconds=3600):
        messages.error(request, "Too many booking attempts. Please try again later.")
        return redirect("flight-detail", flight_id=flight.pk)
    try:
        booking, _ = create_booking(
            owner=request.user,
            flight_id=flight.pk,
            passengers=passengers,
            idempotency_key=request.POST.get("idempotency_key"),
            checkout_token=request.POST.get("checkout_token"),
        )
    except IdempotencyConflict:
        messages.error(request, "Reload the flight page before submitting a changed booking request.")
        return redirect("flight-detail", flight_id=flight.pk)
    except ValidationError:
        messages.error(request, "We couldn't complete this booking. Review availability and try again.")
        return redirect("flight-detail", flight_id=flight.pk)
    return redirect("booking-detail", booking_id=booking.pk)


@require_POST
def booking_cancel(request, booking_id):
    if not request.user.is_authenticated:
        return redirect("login")
    booking = get_object_or_404(Booking.objects.filter(owner=request.user), pk=booking_id)
    try:
        cancel_booking(booking=booking)
    except ValidationError:
        messages.error(request, "This booking can no longer be cancelled.")
    return redirect("booking-detail", booking_id=booking.pk)


def boarding_pass(request, booking_id):
    if not request.user.is_authenticated:
        return redirect("login")
    booking = get_object_or_404(
        Booking.objects.filter(owner=request.user).select_related("flight").prefetch_related("passengers"),
        pk=booking_id,
    )
    names = [p.full_name.replace("\r", " ").replace("\n", " ") for p in booking.passengers.all()]
    lines = [
        "ZERODAY AIRWAYS — BOARDING PASS",
        f"Booking: {booking.booking_code}",
        f"Passenger(s): {', '.join(names)}",
        f"Flight: {booking.flight.flight_number}",
        f"Route: {booking.flight.origin} to {booking.flight.destination}",
        f"Departure (UTC): {booking.flight.depart_time:%Y-%m-%d %H:%M}",
        f"Status: {booking.get_status_display()}",
    ]
    response = FileResponse(
        io.BytesIO("\n".join(lines).encode("utf-8")),
        as_attachment=True,
        filename=f"boarding-pass-{booking.booking_code}.txt",
        content_type="text/plain; charset=utf-8",
    )
    record_event(actor=request.user, action="boarding_pass_downloaded", target=booking)
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response
