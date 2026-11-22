from django.urls import path

from flights.views import create_review, flight_detail, flight_search

urlpatterns = [
    path("search/", flight_search, name="flight-search"),
    path("flights/<uuid:flight_id>/", flight_detail, name="flight-detail"),
    path("flights/<uuid:flight_id>/reviews/", create_review, name="review-create"),
]
