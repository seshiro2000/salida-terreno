from rest_framework.permissions import BasePermission


class EsSecretaria(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.es_secretaria())