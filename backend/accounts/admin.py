from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from audit.admin_permissions import AuditAdmin
from .models import AdminPermission, Permission, Role, User, UserProfile

@admin.register(User)
class PlatformUserAdmin(AuditAdmin,UserAdmin):
    list_display=("username","first_name","last_name","phone","telegram_id","kind","status","is_admin","is_superuser")
    list_filter=("status","kind","is_admin","is_superuser")
    search_fields=("username","first_name","last_name","phone","telegram_id")
    fieldsets=UserAdmin.fieldsets+(("Platforma",{"fields":("telegram_id","phone","kind","status","telegram_username","permissions","roles","is_admin")}),)
    def has_module_permission(self,request): return request.user.is_superuser
    def has_view_permission(self,request,obj=None): return request.user.is_superuser
    def has_add_permission(self,request): return request.user.is_superuser
    def has_change_permission(self,request,obj=None): return request.user.is_superuser
    def has_delete_permission(self,request,obj=None): return request.user.is_superuser
@admin.register(Role)
class RoleAdmin(AuditAdmin,admin.ModelAdmin):
    def has_module_permission(self,request): return request.user.is_superuser
    def has_view_permission(self,request,obj=None): return request.user.is_superuser
    def has_add_permission(self,request): return request.user.is_superuser
    def has_change_permission(self,request,obj=None): return request.user.is_superuser
    def has_delete_permission(self,request,obj=None): return request.user.is_superuser
@admin.register(Permission)
class PermissionAdmin(RoleAdmin): pass
@admin.register(AdminPermission)
class GrantAdmin(RoleAdmin): pass
@admin.register(UserProfile)
class UserProfileAdmin(RoleAdmin): pass
