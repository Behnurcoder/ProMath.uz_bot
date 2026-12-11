from rest_framework.permissions import BasePermission
from .models import AdminPermission as Grant

class ApprovedUser(BasePermission):
    def has_permission(self, request, view): return bool(request.user and request.user.is_authenticated and request.user.status == "approved")

class AdminPermission(BasePermission):
    def has_permission(self, request, view):
        u=request.user
        if not u or not u.is_authenticated or u.status != "approved": return False
        if u.is_superuser: return True
        needed=getattr(view,"required_admin_permission", "")
        return bool(u.is_admin and needed and (needed in u.permissions or Grant.objects.filter(user=u,permission__code=needed).exists()))

class SuperadminOnly(BasePermission):
    def has_permission(self, request, view): return bool(request.user and request.user.is_authenticated and request.user.is_superuser)
