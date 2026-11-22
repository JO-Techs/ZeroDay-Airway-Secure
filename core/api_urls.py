from django.urls import path

from core.views import ApiAdminDashboardView, HealthAPIView

urlpatterns = [
    path("health/", HealthAPIView.as_view(), name="api-health"),
    path("admin/dashboard/", ApiAdminDashboardView.as_view(), name="api-admin-dashboard"),
]
