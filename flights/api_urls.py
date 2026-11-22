from django.urls import path

from flights.api_views import FlightDetailAPIView, FlightListAPIView, ReviewCreateAPIView

urlpatterns = [
    path("flights/", FlightListAPIView.as_view(), name="api-flights"),
    path("flights/<uuid:pk>/", FlightDetailAPIView.as_view(), name="api-flight-detail"),
    path("flights/<uuid:flight_id>/reviews/", ReviewCreateAPIView.as_view(), name="api-review-create"),
]
