from rest_framework import serializers

from core.serializers import StrictModelSerializer, StrictSerializer
from flights.models import Flight, Review


class ReviewSerializer(StrictModelSerializer):
    username = serializers.CharField(source="owner.username", read_only=True)

    class Meta:
        model = Review
        fields = ["id", "rating", "text", "username", "created_at"]
        read_only_fields = ["id", "username", "created_at"]

    def validate_text(self, value):
        value = value.strip()
        if not value or len(value) > 1000:
            raise serializers.ValidationError("Review text must be 1 to 1000 characters.")
        if any(ord(character) < 32 and character not in "\t\n\r" for character in value):
            raise serializers.ValidationError("Review text contains unsupported control characters.")
        return value


class FlightSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Flight
        fields = [
            "id",
            "flight_number",
            "origin",
            "destination",
            "depart_time",
            "arrive_time",
            "price",
            "seats_available",
            "aircraft",
        ]


class FlightDetailSerializer(FlightSummarySerializer):
    reviews = ReviewSerializer(many=True, read_only=True)

    class Meta(FlightSummarySerializer.Meta):
        fields = FlightSummarySerializer.Meta.fields + ["capacity", "reviews"]


class FlightSearchSerializer(StrictSerializer):
    origin = serializers.RegexField(r"^[A-Za-z]{3}$", required=False)
    destination = serializers.RegexField(r"^[A-Za-z]{3}$", required=False)
    date = serializers.DateField(required=False)

    def validate(self, attrs):
        if "origin" in attrs and "destination" in attrs:
            if attrs["origin"].upper() == attrs["destination"].upper():
                raise serializers.ValidationError({"destination": "Destination must differ from origin."})
        return attrs
