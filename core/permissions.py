from rest_framework.permissions import BasePermission


class IsVerifiedStaff(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return (
            user.is_authenticated
            and user.is_staff
            and getattr(user, "is_verified", lambda: False)()
        )
