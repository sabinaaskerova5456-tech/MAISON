from rest_framework.permissions import BasePermission, SAFE_METHODS


def has_role(user, *roles):
    return bool(
        user
        and user.is_authenticated
        and (user.is_superuser or (hasattr(user, "staff_profile") and user.staff_profile.role in roles))
    )


class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        return has_role(request.user, "admin")


class IsAdminOrWaiter(BasePermission):
    def has_permission(self, request, view):
        return has_role(request.user, "admin", "waiter")


class IsAdminOrKitchen(BasePermission):
    def has_permission(self, request, view):
        return has_role(request.user, "admin", "kitchen")


class PublicReadAdminWrite(BasePermission):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or has_role(request.user, "admin")
