from django.contrib import admin
from audit.admin_permissions import RestrictedAdmin
from .models import Lesson, Section, Topic
@admin.register(Section)
class SectionAdmin(RestrictedAdmin,admin.ModelAdmin):
    permission_code="tests_manage"
@admin.register(Topic)
class TopicAdmin(RestrictedAdmin,admin.ModelAdmin):
    permission_code="topics_manage"
    list_display=("source_id","name","block")
    search_fields=("name",)
@admin.register(Lesson)
class LessonAdmin(RestrictedAdmin,admin.ModelAdmin): permission_code="topics_manage"
