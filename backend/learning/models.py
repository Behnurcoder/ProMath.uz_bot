from django.db import models

class Section(models.Model):
    code = models.SlugField(unique=True)
    name = models.CharField(max_length=120)
    duration_minutes = models.PositiveSmallIntegerField(default=0)
    question_count = models.PositiveSmallIntegerField(default=0)
    source = models.CharField(max_length=80, blank=True)
    def __str__(self): return self.name

class Topic(models.Model):
    section = models.ForeignKey(Section, null=True, blank=True, on_delete=models.SET_NULL, related_name="topics")
    source_id = models.PositiveIntegerField()
    name = models.CharField(max_length=300)
    block = models.PositiveSmallIntegerField(default=0)
    content = models.JSONField(default=dict, blank=True)
    source_hash = models.CharField(max_length=64, blank=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["source_id"], name="topic_source_id_unique")]
        ordering = ["source_id"]
    def __str__(self): return self.name

class Lesson(models.Model):
    class Kind(models.TextChoices):
        THEORY="theory","Nazariya"
        KEY="key","Kalit va formulalar"
        SOLVED="solved","Yechilgan misollar"
        NOTE="note","Eslatma"
        PRACTICE="practice","Mashq"
    topic = models.ForeignKey(Topic,on_delete=models.CASCADE,related_name="lessons")
    kind = models.CharField(max_length=12,choices=Kind.choices)
    position = models.PositiveSmallIntegerField(default=1)
    title = models.CharField(max_length=300,blank=True)
    body = models.JSONField(default=dict)
    source_hash = models.CharField(max_length=64,blank=True)
    class Meta:
        ordering=["kind","position"]
        constraints=[models.UniqueConstraint(fields=["topic","kind","position"],name="lesson_topic_kind_position_unique")]
