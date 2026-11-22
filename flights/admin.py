from django.contrib import admin

from core.audit import record_event
from flights.models import Flight, Review


@admin.register(Flight)
class FlightAdmin(admin.ModelAdmin):
    actions = None
    list_display = ("flight_number", "origin", "destination", "depart_time", "seats_available", "price")
    list_filter = ("origin", "destination")
    search_fields = ("flight_number", "origin", "destination")

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        record_event(actor=request.user, action="admin_flight_updated", target=obj)

    def delete_model(self, request, obj):
        record_event(actor=request.user, action="admin_flight_deleted", target=obj)
        super().delete_model(request, obj)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    actions = None
    list_display = ("flight", "owner", "rating", "created_at")
    readonly_fields = ("id", "flight", "owner", "rating", "text", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
