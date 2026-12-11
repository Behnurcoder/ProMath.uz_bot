from datetime import timedelta
from django.utils import timezone
from .models import TestAttempt

try:
    from celery import shared_task
    @shared_task(bind=True,max_retries=10)
    def expire_test_attempt(self,attempt_id):
        attempt=TestAttempt.objects.filter(pk=attempt_id,state=TestAttempt.State.ACTIVE).first()
        if not attempt: return False
        remaining=(attempt.deadline-timezone.now()).total_seconds()
        if remaining>0: raise self.retry(countdown=max(1,int(remaining)))
        from .views import finish_attempt
        finish_attempt(attempt,expired=True)
        return True
except ImportError:
    def expire_test_attempt(attempt_id): return False
