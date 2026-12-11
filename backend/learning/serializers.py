from rest_framework import serializers
from .models import Section, Topic

class SectionSerializer(serializers.ModelSerializer):
    class Meta:
        model=Section
        fields=["id","code","name","duration_minutes","question_count"]

class TopicSerializer(serializers.ModelSerializer):
    class Meta:
        model=Topic
        fields=["id","source_id","name","block","content"]
