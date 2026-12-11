from rest_framework import serializers
from .models import TestResult

class ResultSerializer(serializers.ModelSerializer):
    class Meta:
        model=TestResult
        fields=["id","title","correct","wrong","unanswered","percent","score","max_score","duration_seconds","created_at"]

class AdminResultSerializer(ResultSerializer):
    telegram_id=serializers.IntegerField(source="user.telegram_id",read_only=True)
    first_name=serializers.CharField(source="user.first_name",read_only=True)
    last_name=serializers.CharField(source="user.last_name",read_only=True)
    class Meta(ResultSerializer.Meta): fields=ResultSerializer.Meta.fields+["telegram_id","first_name","last_name"]
