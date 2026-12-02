from django.db import DatabaseError, connection
from django.http import HttpResponseForbidden
from django.shortcuts import render
from django.utils import timezone
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from bookings.models import Booking
from core.audit import record_event
from core.models import AuditEvent
from core.permissions import IsVerifiedStaff
from flights.models import Flight


class HealthAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []

    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except DatabaseError:
            return Response({"ok": False}, status=503)
        return Response({"ok": True})


class ApiAdminDashboardView(APIView):
    permission_classes = [IsVerifiedStaff]

    def get(self, request):
        record_event(actor=request.user, action="admin_dashboard_view")
        return Response(
            {
                "flight_count": Flight.objects.count(),
                "booking_count": Booking.objects.count(),
                "recent_events": AuditEvent.objects.count(),
            }
        )


def home(request):
    flights = Flight.objects.filter(depart_time__gte=timezone.now())
    return render(request, "core/home.html", {"flights": flights[:6]})


def challenges(request):
    return render(request, "core/challenges.html")


def admin_dashboard(request):
    if not request.user.is_authenticated or not request.user.is_staff:
        return HttpResponseForbidden("Staff access required.")
    if not getattr(request.user, "is_verified", lambda: False)():
        return redirect("/django-admin/login/?next=/admin/")
    record_event(actor=request.user, action="admin_dashboard_view")
    return render(
        request,
        "core/admin_dashboard.html",
        {
            "flight_count": Flight.objects.count(),
            "booking_count": Booking.objects.count(),
            "recent_events": AuditEvent.objects.count(),
        },
    )
