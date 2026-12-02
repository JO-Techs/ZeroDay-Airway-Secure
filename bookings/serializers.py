from rest_framework import serializers

from bookings.models import Booking, Passenger
from core.serializers import StrictSerializer
from flights.serializers import FlightSummarySerializer


class BookingCreateSerializer(StrictSerializer):
    flight = serializers.UUIDField()
    passengers = serializers.ListField(
        child=serializers.CharField(min_length=2, max_length=100, trim_whitespace=True),
        min_length=1,
        max_length=6,
    )

    def validate_passengers(self, values):
        names = [name.strip() for name in values]
        for name in names:
            if any(ord(character) < 32 for character in name):
                raise serializers.ValidationError("Passenger names cannot contain control characters.")
        return names


class CheckoutSessionSerializer(StrictSerializer):
    checkout_token = serializers.UUIDField()


class PassengerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Passenger
        fields = ["id", "full_name"]


class BookingSerializer(serializers.ModelSerializer):
    flight = FlightSummarySerializer(read_only=True)
    passengers = PassengerSerializer(many=True, read_only=True)

    class Meta:
        model = Booking
        fields = ["id", "booking_code", "flight", "passengers", "total_price", "status", "created_at"]
        read_only_fields = fields
