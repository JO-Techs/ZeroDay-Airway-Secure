from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from accounts.models import AvatarAsset, Profile, User
from core.audit import record_event


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    actions = None
    list_display = ("username", "email", "is_staff", "is_active", "date_joined")
    fieldsets = (
        (None, {"fields": ("username", "email")}),
        ("Personal info", {"fields": ("first_name", "last_name")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("username", "email", "password1", "password2")}),
    )

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        record_event(actor=request.user, action="admin_user_updated", target=obj)

    def delete_model(self, request, obj):
        record_event(actor=request.user, action="admin_user_deleted", target=obj)
        super().delete_model(request, obj)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    actions = None
    list_display = ("user", "display_name", "updated_at")
    readonly_fields = ("id", "user", "display_name", "phone", "updated_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(AvatarAsset)
class AvatarAssetAdmin(admin.ModelAdmin):
    actions = None
    list_display = ("id", "profile", "content_type", "byte_size", "created_at")
    readonly_fields = ("id", "profile", "storage_name", "content_type", "byte_size", "sha256", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
