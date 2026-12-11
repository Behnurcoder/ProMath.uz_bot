from django.contrib.auth.models import AbstractUser
from django.db import models

class Role(models.Model):
    name = models.CharField(max_length=80, unique=True)
    description = models.CharField(max_length=200, blank=True)
    def __str__(self): return self.name

class Permission(models.Model):
    code = models.SlugField(unique=True)
    name = models.CharField(max_length=100)
    def __str__(self): return self.name

class User(AbstractUser):
    class Status(models.TextChoices):
        PENDING = "pending", "Kutilmoqda"
        APPROVED = "approved", "Tasdiqlangan"
        REJECTED = "rejected", "Rad etilgan"
        BLOCKED = "blocked", "Bloklangan"
    class Kind(models.TextChoices):
        STUDENT = "student", "O‘quvchi"
        TEACHER = "teacher", "O‘qituvchi"
    telegram_id = models.BigIntegerField(unique=True, null=True, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    kind = models.CharField(max_length=16, choices=Kind.choices, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    telegram_username = models.CharField(max_length=64, blank=True)
    permissions = models.JSONField(default=list, blank=True)
    roles = models.ManyToManyField(Role, blank=True, related_name="users")
    is_admin = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self): return self.get_full_name() or self.username

class UserProfile(models.Model):
    user = models.OneToOneField(User,on_delete=models.CASCADE,related_name="profile")
    photo_url = models.URLField(blank=True)
    school = models.CharField(max_length=180,blank=True)
    region = models.CharField(max_length=100,blank=True)
    bio = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

class AdminPermission(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="admin_grants")
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE, related_name="admin_grants")
    granted_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="permission_grants_made")
    granted_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=["user","permission"],name="admin_permission_unique")]
