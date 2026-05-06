import google.generativeai as genai
import asyncio
import os
from dotenv import load_dotenv
import pandas as pd
import matplotlib.pyplot as plt
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove, FSInputFile
from database import init_db, add_user

load_dotenv()

load_dotenv()

# AI Kaliti va Sozlamalari (O'zing olgan kalitni qavs ichiga yoz)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=GEMINI_API_KEY)
ai_model = genai.GenerativeModel('gemini-2.5-flash')
# Sening botingning kaliti
TOKEN = os.getenv("BOT_TOKEN")

bot = Bot(token=TOKEN)
dp = Dispatcher()

# 1. FSM - Bot uchun xotira qoliplari (Zanjir)
class Registratsiya(StatesGroup):
    ism = State()
    telefon = State()
    biznes_turi = State()

# 2. Start bosilganda - Zanjirning 1-qadami
@dp.message(CommandStart())
async def start_bot(message: types.Message, state: FSMContext):
    await message.answer("Assalomu alaykum! Tizimga xush kelibsiz.\n\nTahlilni boshlashdan oldin, iltimos, <b>Ismingizni</b> kiriting:", parse_mode="HTML")
    await state.set_state(Registratsiya.ism) # Bot endi ism kutadi

# 3. Ism qabul qilinganda - Zanjirning 2-qadami
@dp.message(Registratsiya.ism)
async def ism_qabul_qilish(message: types.Message, state: FSMContext):
    await state.update_data(ism=message.text) # Ismni xotiraga yozadi
    
    # Raqam so'rash tugmasi
    tugma = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Raqamni yuborish", request_contact=True)]],
        resize_keyboard=True
    )
    await message.answer(f"Xursandman, {message.text}! Endi pastdagi tugmani bosib, telefon raqamingizni tasdiqlang:", reply_markup=tugma)
    await state.set_state(Registratsiya.telefon)

# 4. Raqam qabul qilinganda - Zanjirning 3-qadami
@dp.message(Registratsiya.telefon, F.contact)
async def raqam_qabul_qilish(message: types.Message, state: FSMContext):
    raqam = message.contact.phone_number
    await state.update_data(telefon=raqam)
    
    # Biznes turini tanlash tugmalari
    tugmalar = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="💊 Dorixona"), KeyboardButton(text="👗 Kiyim Do'koni")],
            [KeyboardButton(text="🍽 Choyxona")]
        ],
        resize_keyboard=True
    )
    await message.answer("Raqam qabul qilindi! ✅\n\nQaysi turdagi biznesni tahlil qilmoqchisiz? Quyidagilardan birini tanlang:", reply_markup=tugmalar)
    await state.set_state(Registratsiya.biznes_turi)

# 5. Biznes turi tanlanganda - Final va Shablon yuborish
@dp.message(Registratsiya.biznes_turi)
async def biznes_turi_qabul(message: types.Message, state: FSMContext):
    biznes = message.text
    
    if biznes not in ["💊 Dorixona", "👗 Kiyim Do'koni", "🍽 Choyxona"]:
        await message.answer("Iltimos, pastdagi tugmalardan birini tanlang!")
        return

    # Mijozning barcha ma'lumotlarini xotiradan olish
    data = await state.get_data()
    ism = data.get("ism")
    telefon = data.get("telefon")
    
    add_user(message.from_user.id, ism, telefon, biznes)
    
    await state.clear() # Xotirani tozalash (Zanjir tugadi)
    
    # Orqa fonda (Terminalda) o'zimiz ko'rishimiz uchun:
    print(f"YANGI MIJOZ: Ismi: {ism}, Raqami: {telefon}, Biznesi: {biznes}")
    
    # Mijozga yo'riqnoma yuborish
    await message.answer(f"Siz <b>{biznes}</b> rejimini tanladingiz!\n\nPastdagi tayyor shablonni yuklab oling. O'z ma'lumotlaringizni aynan shu ustunlarga moslab to'ldiring va faylni (.csv formatida) menga qayta yuboring.", parse_mode="HTML", reply_markup=ReplyKeyboardRemove())
    
    # SHABLON FAYLNI YUBORISH
    try:
        shablon_fayl = FSInputFile("shablon.csv") 
        await message.answer_document(document=shablon_fayl, caption="📂 Tahlil uchun rasmiy shablon")
    except Exception as e:
        await message.answer("❌ Kechirasiz, shablon fayli topilmadi. Papkada 'shablon.csv' borligini tekshiring.")

# 6. Mijozdan fayl kelganda uni ushlab olish va tekshirish (Darvozabon)
@dp.message(F.document)
async def fayl_qabul_qilish(message: types.Message, bot: Bot):
    document = message.document
    
    # Faqat CSV formatni qabul qilamiz
    if not document.file_name.endswith('.csv'):
        await message.answer("❌ Iltimos, faqat .csv formatidagi shablon faylini yuklang!")
        return

    await message.answer("⏳ Fayl qabul qilindi. AI va Pandas tekshirmoqda...")

    # Faylni havoda (vaqtinchalik xotiraga) yuklab olish
    file_id = document.file_id
    file = await bot.get_file(file_id)
    yuklangan_fayl_nomi = f"temp_{message.from_user.id}.csv"
    await bot.download_file(file.file_path, yuklangan_fayl_nomi)

    # QAT'IY SXEMA TEKSHIRUVI (Validation)
    try:
        df = pd.read_csv(yuklangan_fayl_nomi)
        talab_qilingan_ustunlar = ['Sana', 'Dori_nomi', 'Kategoriya', 'Narxi', 'Miqdori']
        yuklangan_ustunlar = list(df.columns)
        
        # Hamma kerakli ustunlar bormi?
        if all(ustun in yuklangan_ustunlar for ustun in talab_qilingan_ustunlar):
            xabar = await message.answer("✅ Qabul qilindi! Ma'lumotlar hisoblanmoqda va AI tahlil qilmoqda (bu 3-4 soniya olishi mumkin)...")
            
            # --- 1. HISOB-KITOB (Pandas) ---
            df['Daromad'] = df['Narxi'] * df['Miqdori']
            top_5 = df.groupby('Kategoriya')['Daromad'].sum().sort_values(ascending=False).head(5)
            jami_tushum = df['Daromad'].sum()
            
            # --- 2. GRAFIK CHIZISH (Matplotlib) ---
            plt.figure(figsize=(8, 5))
            top_5.plot(kind='bar', color=['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd'])
            plt.title(f"Top 5 Daromad Keltiruvchi Toifalar\nJami tushum: {jami_tushum:,.0f} so'm")
            plt.ylabel("Daromad (so'm)")
            plt.xticks(rotation=15)
            plt.tight_layout()
            
            grafik_nomi = f"grafik_{message.from_user.id}.png"
            plt.savefig(grafik_nomi)
            plt.close()
            
            # --- 3. AI BILAN BOG'LANISH (Sehrli qism) ---
            top_5_matn = top_5.to_string()
            prompt = f"""
            Sen malakali va qattiqqo'l biznes tahlilchisisan.
            Bugungi jami tushum: {jami_tushum} so'm.
            Eng ko'p daromad keltirgan Top 5 toifa va ularning summasi:
            {top_5_matn}
            
            Vazifang: Raqamlarga asoslanib, mijozga Telegram orqali o'qish uchun 2 ta aniq, harakatga undaydigan strategik maslahat yozib ber. 
            Juda qisqa bo'lsin (jami 3-4 gap). Emojilardan foydalan. Ortiqcha xushmuomalalik kerak emas, faqat biznes va foyda haqida gapir.
            """
            
            try:
                ai_javob = ai_model.generate_content(prompt)
                ai_xulosa = ai_javob.text
            except Exception as e:
                ai_xulosa = "⚠️ AI bilan bog'lanishda muammo yuz berdi. Iltimos, keyinroq urinib ko'ring."

            # Mijozga chiroyli qilib shakllantirilgan xabar tayyorlash
            yakuniy_matn = f"📊 <b>Batafsil Tahlil Natijalari</b>\n\n" \
                           f"💰 <b>Jami aylanma:</b> {jami_tushum:,.0f} so'm\n\n" \
                           f"🤖 <b>AI Biznes Maslahati:</b>\n{ai_xulosa}"
            
            # --- 4. MIJOZGA YUBORISH ---
            await xabar.delete() # Kutish xabarini o'chiramiz
            rasm = FSInputFile(grafik_nomi)
            await message.answer_photo(photo=rasm, caption=yakuniy_matn, parse_mode="HTML")
            
            # --- 5. TOZALASH ---
            if os.path.exists(grafik_nomi):
                os.remove(grafik_nomi)
    except Exception as e:
        await message.answer("❌ Faylni o'qishda tizimli xatolik. Shablonni buzmang!")
    finally:
        # Tizim axlatga to'lib ketmasligi uchun faylni o'chirib yuboramiz
        if os.path.exists(yuklangan_fayl_nomi):
            os.remove(yuklangan_fayl_nomi)

async def main():
    init_db()
    print("Bot To'liq Arxitektura bilan ishga tushdi...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())