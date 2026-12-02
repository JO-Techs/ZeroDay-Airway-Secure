import re
import uuid
from datetime import date

from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from flights.models import Flight, Review


def _flight_detail_context(flight, review_error=None):
    return {
        "flight": flight,
        "reviews": flight.reviews.all(),
        "review_error": review_error,
        "booking_idempotency_key": uuid.uuid4(),
    }


def flight_search(request):
    flights = Flight.objects.filter(seats_available__gt=0)
    origin = request.GET.get("origin", "")
    destination = request.GET.get("destination", "")
    errors = []
    if origin and not re.fullmatch(r"[A-Za-z]{3}", origin):
        errors.append("Origin must be a three-letter airport code.")
    if destination and not re.fullmatch(r"[A-Za-z]{3}", destination):
        errors.append("Destination must be a three-letter airport code.")
    if origin and destination and origin.upper() == destination.upper():
        errors.append("Origin and destination must differ.")
    if errors:
        flights = Flight.objects.none()
    else:
        if origin:
            flights = flights.filter(origin=origin.upper())
        if destination:
            flights = flights.filter(destination=destination.upper())
        if request.GET.get("date"):
            try:
                date.fromisoformat(request.GET["date"])
            except ValueError:
                errors.append("Departure date must be a valid calendar date.")
                flights = Flight.objects.none()
            else:
                flights = flights.filter(depart_time__date=request.GET["date"])
    return render(
        request,
        "flights/search.html",
        {"flights": flights[:100], "origin": origin.upper(), "destination": destination.upper(), "errors": errors},
    )


def flight_detail(request, flight_id):
    flight = get_object_or_404(Flight.objects.prefetch_related("reviews__owner"), pk=flight_id)
    return render(
        request,
        "flights/detail.html",
        _flight_detail_context(flight, request.GET.get("review_error")),
    )


@require_POST
def create_review(request, flight_id):
    if not request.user.is_authenticated:
        return redirect("login")
    flight = get_object_or_404(Flight, pk=flight_id)
    text = request.POST.get("text", "").strip()
    rating_value = request.POST.get("rating", "")
    if not rating_value.isdecimal() or len(rating_value) > 1 or int(rating_value) not in range(1, 6):
        return render(
            request,
            "flights/detail.html",
            _flight_detail_context(flight, "Choose a rating from 1 to 5."),
            status=400,
        )
    if not text or len(text) > 1000 or any(ord(char) < 32 and char not in "\t\n\r" for char in text):
        return render(
            request,
            "flights/detail.html",
            _flight_detail_context(flight, "Review text must be 1 to 1000 characters."),
            status=400,
        )
    try:
        Review.objects.create(flight=flight, owner=request.user, rating=int(rating_value), text=text)
    except IntegrityError:
        return render(
            request,
            "flights/detail.html",
            _flight_detail_context(flight, "You have already reviewed this flight."),
            status=400,
        )
    return redirect("flight-detail", flight_id=flight.pk)
