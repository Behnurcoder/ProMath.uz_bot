import json
from html import escape
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery
from config import API_URL, BOT_SECRET
from keyboards.main import registration_keyboard, phone_keyboard, type_keyboard, menu_keyboard

router=Router()

class Signup(StatesGroup):
    first_name=State(); last_name=State(); phone=State(); kind=State()

def api(path,body=None):
    data=json.dumps(body or {}).encode()
    req=Request(API_URL.rstrip("/")+path,data=data,headers={"Content-Type":"application/json","X-Bot-Secret":BOT_SECRET},method="POST")
    with urlopen(req,timeout=12) as res: return json.loads(res.read())

@router.message(CommandStart())
async def start(message:Message,state:FSMContext):
    await state.clear()
    try:
        current=api("/api/bot/status/",{"telegram_id":message.from_user.id})
        if current.get("status")=="approved":
            await message.answer("Xush kelibsiz! Mini App orqali o‘qishni davom ettiring.",reply_markup=menu_keyboard()); return
        if current.get("status")=="pending":
            await message.answer("Arizangiz ko‘rib chiqilmoqda. Tasdiqlangach sizga xabar beramiz."); return
        if current.get("status")=="blocked":
            await message.answer("Hisobingiz bloklangan. Administrator bilan bog‘laning."); return
    except Exception: pass
    await message.answer("Assalomu alaykum! ProMath.uz matematika ta’lim platformasiga xush kelibsiz. Ro‘yxatdan o‘tish uchun tugmani bosing.",reply_markup=registration_keyboard())

@router.callback_query(F.data=="register")
async def begin(call:CallbackQuery,state:FSMContext):
    await state.set_state(Signup.first_name); await call.message.answer("Ismingizni kiriting:"); await call.answer()

@router.message(Signup.first_name)
async def first(message:Message,state:FSMContext):
    await state.update_data(first_name=message.text.strip()); await state.set_state(Signup.last_name); await message.answer("Familiyangizni kiriting:")

@router.message(Signup.last_name)
async def last(message:Message,state:FSMContext):
    await state.update_data(last_name=message.text.strip()); await state.set_state(Signup.phone); await message.answer("Telefon raqamingizni yuboring:",reply_markup=phone_keyboard())

@router.message(Signup.phone)
async def phone(message:Message,state:FSMContext):
    if not message.contact or message.contact.user_id != message.from_user.id:
        await message.answer("Iltimos, pastdagi tugma orqali o‘zingizning telefon raqamingizni yuboring.",reply_markup=phone_keyboard()); return
    await state.update_data(phone=message.contact.phone_number); await state.set_state(Signup.kind); await message.answer("Foydalanuvchi turini tanlang:",reply_markup=type_keyboard())

@router.callback_query(Signup.kind,F.data.startswith("kind:"))
async def kind(call:CallbackQuery,state:FSMContext):
    data=await state.get_data(); data.update(telegram_id=call.from_user.id,username=call.from_user.username,kind=call.data.split(":",1)[1])
    try:
        result=api("/api/register/",data)
        status=result.get("status")
        text=("Hisob tasdiqlandi. Mini App’dan foydalanishingiz mumkin." if status=="approved" else ("Arizangiz qabul qilindi. Superadmin tasdiqlashini kuting." if result.get("created") else ("Arizangiz ko‘rib chiqilmoqda." if status=="pending" else "Hisob holati: "+str(status))))
        await call.message.answer(text,reply_markup=menu_keyboard() if status=="approved" else None)
    except (URLError,HTTPError,TimeoutError,ValueError) as exc:
        await call.message.answer("Ro‘yxatdan o‘tishda server bilan bog‘lanib bo‘lmadi. Birozdan so‘ng /start ni qayta bosing.")
    await state.clear(); await call.answer()

@router.message(Command("help"))
@router.message(F.text=="❓ Yordam")
async def help_cmd(message:Message): await message.answer("/start — ro‘yxatdan o‘tish\n/status — ariza holati\n/profile — profil\nTasdiqlangandan keyin Mini App tugmasi orqali testlarni ishlang.")

@router.message(Command("status"))
async def status_cmd(message:Message):
    try:
        r=api("/api/bot/status/",{"telegram_id":message.from_user.id}); await message.answer("Ariza holati: "+r.get("status","topilmadi"),reply_markup=menu_keyboard() if r.get("status")=="approved" else None)
    except Exception: await message.answer("Ariza ma’lumoti topilmadi. /start orqali ro‘yxatdan o‘ting.")

@router.message(Command("profile"))
@router.message(F.text=="👤 Profilim")
async def profile(message:Message):
    try:
        p=api("/api/bot/profile/",{"telegram_id":message.from_user.id})
        await message.answer(f"{escape(p['first_name'])} {escape(p['last_name'])}\nTelefon: {escape(p['phone'])}\nTuri: {escape(p['kind'])}\nHolati: {escape(p['status'])}")
    except Exception: await message.answer(f"Telegram ID: {message.from_user.id}\nIsm: {message.from_user.full_name}")

@router.message(F.text=="📊 Natijalarim")
async def results(message:Message):
    try:
        rows=api("/api/bot/results/",{"telegram_id":message.from_user.id})
        if not rows: await message.answer("Hozircha test natijalari yo‘q."); return
        await message.answer("Oxirgi natijalaringiz:\n"+"\n".join(f"• {escape(r['title'])}: {r['percent']}% — {escape(r['date'])}" for r in rows))
    except Exception: await message.answer("Natijalarni olishda xatolik. Mini App ichidan qayta urinib ko‘ring.")
