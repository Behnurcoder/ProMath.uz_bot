import json, urllib.request
from django.conf import settings
from django.utils import timezone
from assessment.models import Notification

def _send_notification(note_id):
    note=Notification.objects.select_related("user").get(pk=note_id)
    if not settings.TELEGRAM_BOT_TOKEN or not note.user.telegram_id: return False
    payload=json.dumps({"chat_id":note.user.telegram_id,"text":note.text}).encode()
    req=urllib.request.Request(f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage",data=payload,headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=8) as response:
        result=json.loads(response.read())
    if not result.get("ok"): raise RuntimeError("Telegram sendMessage qayta yuborish uchun xato qaytardi.")
    note.sent_at=timezone.now(); note.save(update_fields=["sent_at"])
    return True

try:
    from celery import shared_task
    @shared_task(bind=True,max_retries=4,default_retry_delay=15)
    def send_status_notification(self,note_id):
        try: return _send_notification(note_id)
        except Exception as exc: raise self.retry(exc=exc)
except ImportError:
    def send_status_notification(note_id): return _send_notification(note_id)
