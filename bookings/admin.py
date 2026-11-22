from django.contrib import admin

from bookings.models import Booking, Passenger
from core.audit import record_event


class PassengerInline(admin.TabularInline):
    model = Passenger
    extra = 0


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    actions = None
    list_display = ("booking_code", "owner", "flight", "status", "total_price", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("booking_code", "owner__username", "flight__flight_number")
    readonly_fields = ("id", "booking_code", "created_at", "updated_at")
    inlines = [PassengerInline]

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        record_event(actor=request.user, action="admin_booking_updated", target=obj)

    def delete_model(self, request, obj):
        record_event(actor=request.user, action="admin_booking_deleted", target=obj)
        super().delete_model(request, obj)

    def save_formset(self, request, form, formset, change):
        super().save_formset(request, form, formset, change)
        if formset.model is Passenger:
            record_event(actor=request.user, action="admin_booking_passengers_updated", target=form.instance)
