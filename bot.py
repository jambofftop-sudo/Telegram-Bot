from aiogram import Bot, Dispatcher
from aiogram.types import (
    Message,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ReplyKeyboardMarkup,
    KeyboardButton
)
from aiogram.filters import Command
import asyncio
import random
import sqlite3
import time

# ================= НАСТРОЙКИ =================
API_TOKEN = "8328296225:AAFn1jqSLIe4bYZeEfqeRAaAYeD4uaQvX4U"
CHANNEL_USERNAME = "@jambofreefire"      # канал
BOT_USERNAME = "python000101bot"         # без @
REF_LIMIT = 15                             # сколько рефов для вывода
CLICK_DELAY = 1                            # секунд между кликами

# ================= BOT =================
bot = Bot(token=API_TOKEN)
dp = Dispatcher()

# ================= DATABASE =================
db = sqlite3.connect("database.db")
cursor = db.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    balance REAL DEFAULT 0,
    referrer INTEGER
)
""")
db.commit()

# ================= MEMORY =================
last_click = {}

# ================= KEYBOARDS =================
sub_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [InlineKeyboardButton(
            text="📢 Подписаться",
            url=f"https://t.me/{CHANNEL_USERNAME[1:]}"
        )],
        [InlineKeyboardButton(
            text="✅ Проверить подписку",
            callback_data="check_sub"
        )]
    ]
)

menu_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="💎 Кликать")],
        [KeyboardButton(text="💰 Баланс"), KeyboardButton(text="🏆 Топ")],
        [KeyboardButton(text="👥 Рефералы"), KeyboardButton(text="💸 Вывод")]
    ],
    resize_keyboard=True
)

# ================= HELPERS =================
def get_user(user_id):
    cursor.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    return cursor.fetchone()

def add_user(user_id, referrer=None):
    cursor.execute(
        "INSERT OR IGNORE INTO users (user_id, balance, referrer) VALUES (?, 0, ?)",
        (user_id, referrer)
    )
    db.commit()

def is_subscribed(user_id):
    return bot.get_chat_member(CHANNEL_USERNAME, user_id)

# ================= START =================
@dp.message(Command("start"))
async def start(message: Message):
    args = message.text.split()
    referrer = int(args[1]) if len(args) > 1 else None

    member = await bot.get_chat_member(CHANNEL_USERNAME, message.from_user.id)
    if member.status not in ("member", "administrator", "creator"):
        await message.answer(
            "<b>❗ Для входа подпишись на канал</b>",
            reply_markup=sub_keyboard,
            parse_mode="HTML"
        )
        return

    if not get_user(message.from_user.id):
        add_user(message.from_user.id, referrer)

        if referrer and referrer != message.from_user.id:
            cursor.execute(
                "UPDATE users SET balance = balance + 1 WHERE user_id=?",
                (referrer,)
            )
            db.commit()

    await message.answer(
        "<b>✅ Вы успешно вошли в бот</b>",
        reply_markup=menu_keyboard,
        parse_mode="HTML"
    )

@dp.callback_query(lambda c: c.data == "check_sub")
async def check_sub(callback):
    member = await bot.get_chat_member(CHANNEL_USERNAME, callback.from_user.id)
    if member.status in ("member", "administrator", "creator"):
        add_user(callback.from_user.id)
        await callback.message.answer(
            "<b>✅ Вы успешно вошли в бот</b>",
            reply_markup=menu_keyboard,
            parse_mode="HTML"
        )
        await callback.message.delete()
    else:
        await callback.answer("❌ Ты ещё не подписался", show_alert=True)

# ================= CLICK =================
@dp.message(lambda m: m.text == "💎 Кликать")
async def click(message: Message):
    user_id = message.from_user.id
    now = time.time()

    if user_id in last_click and now - last_click[user_id] < CLICK_DELAY:
        await message.answer(
            "<b>⏳ Подожди 1 секунду</b>",
            parse_mode="HTML"
        )
        return

    last_click[user_id] = now
    value = round(random.uniform(0.5, 1.3), 1)

    cursor.execute(
        "UPDATE users SET balance = balance + ? WHERE user_id=?",
        (value, user_id)
    )
    db.commit()

    await message.answer(
        f"<b>{value} 💎</b>",
        parse_mode="HTML"
    )

# ================= BALANCE =================
@dp.message(lambda m: m.text == "💰 Баланс")
async def balance(message: Message):
    cursor.execute(
        "SELECT balance FROM users WHERE user_id=?",
        (message.from_user.id,)
    )
    bal = round(cursor.fetchone()[0], 1)

    await message.answer(
        f"<b>💰 Ваш баланс:</b> {bal} 💎",
        parse_mode="HTML"
    )

# ================= TOP =================
@dp.message(lambda m: m.text == "🏆 Топ")
async def top(message: Message):
    cursor.execute(
        "SELECT user_id, balance FROM users ORDER BY balance DESC LIMIT 5"
    )
    rows = cursor.fetchall()

    text = "<b>🏆 ТОП 5 ИГРОКОВ</b>\n\n"
    for i, row in enumerate(rows, start=1):
        text += f"{i}. ID {row[0]} — <b>{round(row[1],1)} 💎</b>\n"

    await message.answer(text, parse_mode="HTML")

# ================= REFERRALS =================
@dp.message(lambda m: m.text == "👥 Рефералы")
async def refs(message: Message):
    user_id = message.from_user.id
    cursor.execute(
        "SELECT COUNT(*) FROM users WHERE referrer=?",
        (user_id,)
    )
    count = cursor.fetchone()[0]

    link = f"https://t.me/{BOT_USERNAME}?start={user_id}"

    await message.answer(
        f"<b>👥 Реферальная система</b>\n\n"
        f"Приглашено: <b>{count} / {REF_LIMIT}</b>\n\n"
        f"🔗 Твоя ссылка:\n{link}\n\n"
        f"+1 💎 за каждого",
        parse_mode="HTML"
    )

# ================= WITHDRAW =================
@dp.message(lambda m: m.text == "💸 Вывод")
async def withdraw(message: Message):
    user_id = message.from_user.id
    cursor.execute(
        "SELECT COUNT(*) FROM users WHERE referrer=?",
        (user_id,)
    )
    count = cursor.fetchone()[0]

    if count < REF_LIMIT:
        await message.answer(
            f"<b>💸 Вывод недоступен</b>\n\n"
            f"👥 Приглашено: <b>{count} / {REF_LIMIT}</b>\n"
            f"Осталось: <b>{REF_LIMIT - count}</b>",
            parse_mode="HTML"
        )
    else:
        await message.answer(
            "<b>✅ Лимит выполнен!</b>\n"
            "Администратор свяжется с вами 💬",
            parse_mode="HTML"
        )

# ================= RUN =================
async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())