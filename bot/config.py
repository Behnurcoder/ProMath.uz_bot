import os
from dotenv import load_dotenv
load_dotenv()
TOKEN=os.getenv("TELEGRAM_BOT_TOKEN","")
WEBAPP_URL=os.getenv("TELEGRAM_WEBAPP_URL","")
API_URL=os.getenv("BACKEND_URL","http://127.0.0.1:8000")
BOT_SECRET=os.getenv("BOT_API_SECRET","")
