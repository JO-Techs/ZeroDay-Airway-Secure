import io

from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from bookings.models import Booking
from bookings.serializers import BookingCreateSerializer, BookingSerializer
from bookings.services import cancel_booking, create_booking
from core.audit import record_event


class BookingListCreateAPIView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = BookingSerializer

    def get_queryset(self):
        return Booking.objects.filter(owner=self.request.user).select_related("flight").prefetch_related("passengers")

    def create(self, request, *args, **kwargs):
        serializer = BookingCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = create_booking(
            owner=request.user,
            flight_id=serializer.validated_data["flight"],
            passengers=serializer.validated_data["passengers"],
        )
        return Response(BookingSerializer(booking).data, status=status.HTTP_201_CREATED)


class BookingDetailAPIView(generics.RetrieveAPIView):
    serializer_class = BookingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Booking.objects.filter(owner=self.request.user).select_related("flight").prefetch_related("passengers")


class BookingCancelAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, booking_id):
        if request.data:
            raise ValidationError({"detail": "This operation does not accept a request body."})
        booking = get_object_or_404(
            Booking.objects.filter(owner=request.user).select_related("flight").prefetch_related("passengers"),
            pk=booking_id,
        )
        booking = cancel_booking(booking=booking)
        return Response(BookingSerializer(booking).data)


class BoardingPassAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, booking_id):
        booking = get_object_or_404(
            Booking.objects.filter(owner=request.user).select_related("flight").prefetch_related("passengers"),
            pk=booking_id,
        )
        names = [
            passenger.full_name.replace("\r", " ").replace("\n", " ")
            for passenger in booking.passengers.all()
        ]
        lines = [
            "ZERODAY AIRWAYS — BOARDING PASS",
            f"Booking: {booking.booking_code}",
            f"Passenger(s): {', '.join(names)}",
            f"Flight: {booking.flight.flight_number}",
            f"Route: {booking.flight.origin} to {booking.flight.destination}",
            f"Departure (UTC): {booking.flight.depart_time:%Y-%m-%d %H:%M}",
            f"Status: {booking.get_status_display()}",
        ]
        content = io.BytesIO("\n".join(lines).encode("utf-8"))
        record_event(actor=request.user, action="boarding_pass_downloaded", target=booking)
        response = FileResponse(
            content,
            as_attachment=True,
            filename=f"boarding-pass-{booking.booking_code}.txt",
            content_type="text/plain; charset=utf-8",
        )
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store"
        return response
