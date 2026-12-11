from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from .telegram import verify_init_data
from .models import User

class TelegramSessionAuthentication(BaseAuthentication):
    def authenticate(self, request):
        raw = request.headers.get("X-Telegram-Init-Data")
        if not raw: return None
        data = verify_init_data(raw)
        if not data: raise AuthenticationFailed("Telegram sessiyasi yaroqsiz yoki muddati o‘tgan.")
        import json
        try: tg = json.loads(data["user"])
        except (KeyError, ValueError): raise AuthenticationFailed("Telegram foydalanuvchi ma’lumoti topilmadi.")
        user = User.objects.filter(telegram_id=tg.get("id"), status=User.Status.APPROVED).first()
        if not user: raise AuthenticationFailed("Hisob tasdiqlanmagan yoki faol emas.")
        return user, data
