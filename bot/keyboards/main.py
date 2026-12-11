from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from config import WEBAPP_URL

def registration_keyboard(): return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="📝 Ro‘yxatdan o‘tish",callback_data="register")]])
def phone_keyboard(): return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="📱 Telefon raqamni yuborish",request_contact=True)]],resize_keyboard=True,one_time_keyboard=True)
def type_keyboard(): return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="O‘quvchi",callback_data="kind:student"),InlineKeyboardButton(text="O‘qituvchi",callback_data="kind:teacher")]])
def menu_keyboard():
    rows=[]
    if WEBAPP_URL: rows.append([KeyboardButton(text="📚 Mini App",web_app=WebAppInfo(url=WEBAPP_URL))])
    rows.extend([[KeyboardButton(text="👤 Profilim"),KeyboardButton(text="📊 Natijalarim")],[KeyboardButton(text="❓ Yordam")]])
    return ReplyKeyboardMarkup(keyboard=rows,resize_keyboard=True)
