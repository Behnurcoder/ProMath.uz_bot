from django.conf import settings
from django.db import models

class Question(models.Model):
    class Kind(models.TextChoices):
        CHOICE = "choice", "Tanlash"
        OPEN = "open", "Ochiq"
        MATCH = "match", "Moslashtirish"
    topic = models.ForeignKey("learning.Topic", null=True, blank=True, on_delete=models.SET_NULL, related_name="questions")
    sections = models.ManyToManyField("learning.Section", related_name="questions", blank=True)
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.CHOICE)
    source_id = models.CharField(max_length=120, blank=True)
    source_key = models.CharField(max_length=64, unique=True, blank=True)
    stem = models.TextField()
    payload = models.JSONField(default=dict, blank=True)
    explanation = models.TextField(blank=True)
    answer_data = models.JSONField(default=dict, blank=True)
    image = models.ImageField(upload_to="questions/", blank=True)
    def __str__(self): return self.stem[:120]

class AnswerOption(models.Model):
    question = models.ForeignKey(Question,on_delete=models.CASCADE,related_name="answer_options")
    position = models.PositiveSmallIntegerField()
    body = models.TextField()
    is_correct = models.BooleanField(default=False)
    class Meta:
        ordering=["position"]
        constraints=[models.UniqueConstraint(fields=["question","position"],name="answer_option_position_unique")]

class TestVariant(models.Model):
    section = models.ForeignKey("learning.Section", on_delete=models.CASCADE, related_name="variants")
    number = models.PositiveSmallIntegerField()
    source_key = models.CharField(max_length=128, unique=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["section", "number"], name="variant_section_number_unique")]
        ordering = ["number"]

class TestVariantQuestion(models.Model):
    variant = models.ForeignKey(TestVariant, on_delete=models.CASCADE, related_name="items")
    question = models.ForeignKey(Question, on_delete=models.PROTECT)
    position = models.PositiveSmallIntegerField()
    is_addon = models.BooleanField(default=False)
    class Meta:
        ordering = ["position"]
        constraints = [models.UniqueConstraint(fields=["variant", "position"], name="variant_position_unique")]

class TestAttempt(models.Model):
    class State(models.TextChoices):
        ACTIVE = "active", "Faol"
        FINISHED = "finished", "Yakunlangan"
        EXPIRED = "expired", "Vaqti tugagan"
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="attempts")
    section = models.ForeignKey("learning.Section", null=True, on_delete=models.SET_NULL)
    topic = models.ForeignKey("learning.Topic",null=True,blank=True,on_delete=models.SET_NULL,related_name="attempts")
    variant = models.ForeignKey(TestVariant, null=True, blank=True, on_delete=models.SET_NULL)
    title = models.CharField(max_length=200)
    state = models.CharField(max_length=12, choices=State.choices, default=State.ACTIVE)
    started_at = models.DateTimeField(auto_now_add=True)
    deadline = models.DateTimeField()
    finished_at = models.DateTimeField(null=True, blank=True)
    duration_seconds = models.PositiveIntegerField(default=0)
    score = models.FloatField(default=0)
    max_score = models.FloatField(default=0)
    correct_count = models.PositiveSmallIntegerField(default=0)
    wrong_count = models.PositiveSmallIntegerField(default=0)
    unanswered_count = models.PositiveSmallIntegerField(default=0)

class TestAnswer(models.Model):
    attempt = models.ForeignKey(TestAttempt, on_delete=models.CASCADE, related_name="answers")
    question = models.ForeignKey(Question, on_delete=models.PROTECT)
    position = models.PositiveSmallIntegerField()
    response = models.JSONField(default=dict, blank=True)
    is_correct = models.BooleanField(null=True)
    score = models.FloatField(default=0)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["attempt", "position"], name="attempt_position_unique")]

class TestResult(models.Model):
    attempt = models.OneToOneField(TestAttempt, on_delete=models.PROTECT, related_name="result")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="results")
    title = models.CharField(max_length=200)
    correct = models.PositiveSmallIntegerField()
    wrong = models.PositiveSmallIntegerField()
    unanswered = models.PositiveSmallIntegerField()
    percent = models.FloatField()
    score = models.FloatField()
    max_score = models.FloatField()
    duration_seconds = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    text = models.TextField()
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
