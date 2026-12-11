import hashlib, hmac, os, time
from urllib.parse import parse_qsl
from django.conf import settings

def verify_init_data(raw: str):
    try:
        pairs = dict(parse_qsl(raw, keep_blank_values=True))
        received = pairs.pop("hash")
        auth_date = int(pairs["auth_date"])
        now=time.time()
        if now-auth_date > settings.TELEGRAM_INITDATA_MAX_AGE or auth_date > now+30: return None
        token = settings.TELEGRAM_BOT_TOKEN
        if not token: return None
        check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
        secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
        expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
        return pairs if hmac.compare_digest(expected, received) else None
    except (KeyError, ValueError, TypeError): return None
