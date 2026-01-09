from rest_framework import permissions


class IsManager(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            return request.user.groups.filter(name='Manager').exists()
        return False


class IsDeliveryCrew(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            return request.user.groups.filter(name='Delivery crew').exists()
        return False


class IsCustomer(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            return not request.user.groups.filter(
                name__in=['Manager', 'Delivery crew']
            ).exists()
        return False