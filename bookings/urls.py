from django.urls import path

from bookings.views import boarding_pass, booking_cancel, booking_create, booking_detail, booking_list

urlpatterns = [
    path("bookings/", booking_list, name="booking-list"),
    path("bookings/<uuid:booking_id>/", booking_detail, name="booking-detail"),
    path("bookings/<uuid:booking_id>/cancel/", booking_cancel, name="booking-cancel"),
    path("bookings/<uuid:booking_id>/boarding-pass/", boarding_pass, name="boarding-pass"),
    path("flights/<uuid:flight_id>/book/", booking_create, name="booking-create"),
]
