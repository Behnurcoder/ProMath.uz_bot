from django.contrib import admin
from django.forms.models import BaseInlineFormSet
from audit.admin_permissions import RestrictedAdmin
from .models import AnswerOption, Question, TestVariant, TestVariantQuestion, TestAttempt, TestAnswer, TestResult

class AnswerOptionFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        if any(self.errors): return
        active=[form.cleaned_data for form in self.forms if form.cleaned_data and not form.cleaned_data.get("DELETE") and form.cleaned_data.get("body")]
        selected=[row for row in active if row.get("is_correct")]
        if self.instance.kind==Question.Kind.CHOICE and (len(active)<4 or len(active)>6 or len(selected)!=1):
            from django.core.exceptions import ValidationError
            raise ValidationError("Tanlov savolida aynan bitta to‘g‘ri javob belgilang.")

class AnswerOptionInline(admin.TabularInline):
    model=AnswerOption
    formset=AnswerOptionFormSet
    extra=0
    min_num=0
    max_num=6
    fields=("position","body","is_correct")

@admin.register(Question)
class QuestionAdmin(RestrictedAdmin,admin.ModelAdmin):
    permission_code="questions_manage"
    search_fields=("stem","source_id")
    list_filter=("kind","topic")
    inlines=[AnswerOptionInline]
    def save_model(self,request,obj,form,change):
        if not obj.source_key:
            import hashlib,json
            obj.source_key=hashlib.sha256(json.dumps({"kind":obj.kind,"stem":obj.stem,"payload":obj.payload},ensure_ascii=False,sort_keys=True).encode()).hexdigest()
        super().save_model(request,obj,form,change)
    def save_related(self,request,form,formsets,change):
        super().save_related(request,form,formsets,change)
        q=form.instance
        options=list(q.answer_options.order_by("position"))
        if q.kind==Question.Kind.CHOICE and options:
            payload=dict(q.payload or {}); payload["options"]=[o.body for o in options]
            q.payload=payload; q.answer_data={"choice":next((i for i,o in enumerate(options) if o.is_correct),0)}
            q.save(update_fields=["payload","answer_data"])
@admin.register(AnswerOption)
class AnswerOptionAdmin(RestrictedAdmin,admin.ModelAdmin): permission_code="questions_manage"
@admin.register(TestVariant)
class VariantAdmin(RestrictedAdmin,admin.ModelAdmin): permission_code="tests_manage"
@admin.register(TestVariantQuestion)
class VariantQuestionAdmin(RestrictedAdmin,admin.ModelAdmin): permission_code="tests_manage"
@admin.register(TestResult)
class ResultAdmin(RestrictedAdmin,admin.ModelAdmin):
    permission_code="results_view"
    readonly_fields=tuple(f.name for f in TestResult._meta.fields)
    def has_add_permission(self,request): return False
    def has_change_permission(self,request,obj=None): return False
    def has_delete_permission(self,request,obj=None): return False
@admin.register(TestAttempt)
class AttemptAdmin(admin.ModelAdmin):
    def has_module_permission(self,request): return request.user.is_superuser
    def has_view_permission(self,request,obj=None): return request.user.is_superuser
    def has_add_permission(self,request): return request.user.is_superuser
    def has_change_permission(self,request,obj=None): return request.user.is_superuser
    def has_delete_permission(self,request,obj=None): return request.user.is_superuser
@admin.register(TestAnswer)
class AnswerAdmin(AttemptAdmin): pass
