from django.urls import path

from bookings.api_views import (
    BoardingPassAPIView,
    BookingCancelAPIView,
    BookingDetailAPIView,
    BookingListCreateAPIView,
    CheckoutSessionAPIView,
)

urlpatterns = [
    path("checkout/session/", CheckoutSessionAPIView.as_view(), name="api-checkout-session"),
    path("bookings/", BookingListCreateAPIView.as_view(), name="api-bookings"),
    path("bookings/<uuid:pk>/", BookingDetailAPIView.as_view(), name="api-booking-detail"),
    path("bookings/<uuid:booking_id>/cancel/", BookingCancelAPIView.as_view(), name="api-booking-cancel"),
    path("boarding-pass/<uuid:booking_id>/", BoardingPassAPIView.as_view(), name="api-boarding-pass"),
]
