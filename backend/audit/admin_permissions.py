from accounts.models import AdminPermission
from .models import AdminActivityLog

def allowed(user,code):
    return bool(user.is_superuser or (user.is_admin and (code in user.permissions or AdminPermission.objects.filter(user=user,permission__code=code).exists())))

class AuditAdmin:
    def save_model(self,request,obj,form,change):
        super().save_model(request,obj,form,change)
        AdminActivityLog.objects.create(actor=request.user,action="update" if change else "create",object_type=obj.__class__.__name__,object_id=obj.pk)
    def delete_model(self,request,obj):
        AdminActivityLog.objects.create(actor=request.user,action="delete",object_type=obj.__class__.__name__,object_id=obj.pk)
        super().delete_model(request,obj)

class RestrictedAdmin(AuditAdmin):
    permission_code=""
    def has_module_permission(self,request): return allowed(request.user,self.permission_code)
    def has_view_permission(self,request,obj=None): return allowed(request.user,self.permission_code)
    def has_add_permission(self,request): return allowed(request.user,self.permission_code)
    def has_change_permission(self,request,obj=None): return allowed(request.user,self.permission_code)
    def has_delete_permission(self,request,obj=None): return allowed(request.user,self.permission_code)
