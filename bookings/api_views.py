import io
from datetime import timedelta

from django.db import transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.conf import settings
from django.utils import timezone
from django.db.models import Q
from rest_framework import generics, status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from bookings.models import Booking
from bookings.serializers import BookingCreateSerializer, BookingSerializer, CheckoutSessionSerializer
from bookings.services import cancel_booking, create_booking
from accounts.models import Profile
from accounts.security_tokens import checkout_token_digest
from core.audit import record_event
from core.throttles import BookingCreateThrottle, CheckoutSessionThrottle


class CheckoutSessionConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "A checkout is already active in another tab or device."
    default_code = "checkout_session_conflict"


class CheckoutSessionAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [CheckoutSessionThrottle]

    @transaction.atomic
    def post(self, request):
        serializer = CheckoutSessionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token = serializer.validated_data["checkout_token"]
        token_hash = checkout_token_digest(token)
        profile, _ = Profile.objects.get_or_create(user=request.user)
        now = timezone.now()
        expiry = now + timedelta(seconds=settings.CHECKOUT_TOKEN_TTL_SECONDS)
        same_token_updated = Profile.objects.filter(
            pk=profile.pk,
            checkout_token_hash=token_hash,
        ).update(checkout_expires_at=expiry)
        if same_token_updated:
            return Response(
                {"checkout_token": str(token), "expires_at": expiry},
                status=status.HTTP_200_OK,
            )
        claim_updated = Profile.objects.filter(pk=profile.pk).filter(
            Q(checkout_token_hash="")
            | Q(checkout_expires_at__isnull=True)
            | Q(checkout_expires_at__lte=now)
        ).update(checkout_token_hash=token_hash, checkout_expires_at=expiry)
        if not claim_updated:
            raise CheckoutSessionConflict()

        return Response(
            {
                "checkout_token": str(token),
                "expires_at": expiry,
            },
            status=status.HTTP_201_CREATED,
        )


class BookingListCreateAPIView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = BookingSerializer

    def get_queryset(self):
        return Booking.objects.filter(owner=self.request.user).select_related("flight").prefetch_related("passengers")

    def get_throttles(self):
        if self.request.method == "POST":
            return [BookingCreateThrottle()]
        return super().get_throttles()

    def create(self, request, *args, **kwargs):
        serializer = BookingCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking, replayed = create_booking(
            owner=request.user,
            flight_id=serializer.validated_data["flight"],
            passengers=serializer.validated_data["passengers"],
            idempotency_key=request.headers.get("Idempotency-Key"),
            checkout_token=request.headers.get("X-Checkout-Token"),
        )
        response = Response(
            BookingSerializer(booking).data,
            status=status.HTTP_200_OK if replayed else status.HTTP_201_CREATED,
        )
        if replayed:
            response["Idempotency-Replayed"] = "true"
        return response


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
