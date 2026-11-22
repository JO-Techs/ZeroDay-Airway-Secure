from django.urls import path

from core.views import admin_dashboard, challenges, home

urlpatterns = [
    path("", home, name="home"),
    path("challenges/", challenges, name="challenges"),
    path("admin/", admin_dashboard, name="admin-dashboard"),
]
