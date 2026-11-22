from django.db import IntegrityError
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from flights.models import Flight
from flights.serializers import (
    FlightDetailSerializer,
    FlightSearchSerializer,
    FlightSummarySerializer,
    ReviewSerializer,
)


class FlightListAPIView(generics.ListAPIView):
    serializer_class = FlightSummarySerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        query = Flight.objects.filter(seats_available__gt=0)
        params = FlightSearchSerializer(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        values = params.validated_data
        if "origin" in values:
            query = query.filter(origin=values["origin"].upper())
        if "destination" in values:
            query = query.filter(destination=values["destination"].upper())
        if "date" in values:
            query = query.filter(depart_time__date=values["date"])
        return query


class FlightDetailAPIView(generics.RetrieveAPIView):
    queryset = Flight.objects.prefetch_related("reviews__owner")
    serializer_class = FlightDetailSerializer
    permission_classes = [AllowAny]


class ReviewCreateAPIView(generics.GenericAPIView):
    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticated]

    def post(self, request, flight_id):
        flight = get_object_or_404(Flight, pk=flight_id)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            review = serializer.save(owner=request.user, flight=flight)
        except IntegrityError:
            return Response(
                {"detail": "You have already reviewed this flight."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(self.get_serializer(review).data, status=status.HTTP_201_CREATED)
