import os
import json
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import sqlite3
import telebot
from telebot.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo

API_TOKEN = "9066988956:AAEIMNCDw88NjMNfSYFuAGSeylGiKdAJ-VU"

ADMIN_ID = 5671990652
TELEBIRR_NUMBER = "0906972450"
CBE_ACCOUNT_NUMBER = "1000528271085"
ACCOUNT_NAME = "ኪሮስ ባየ"
WEB_APP_URL = "https://" + "kirosbingo.github.io" + "/royal-bingo-bot-/"

bot = telebot.TeleBot(API_TOKEN)

conn = sqlite3.connect('royal_bingo.db', check_same_thread=False)
c = conn.cursor()
c.execute('CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, first_name TEXT, balance REAL DEFAULT 0.0, referrals INTEGER DEFAULT 0)')
conn.commit()

def get_user(uid, name="Player"):
    c.execute("SELECT balance, referrals FROM users WHERE user_id=?", (uid,))
    row = c.fetchone()
    if not row:
        c.execute("INSERT INTO users (user_id, first_name) VALUES (?, ?)", (uid, name))
        conn.commit()
        return (0.0, 0)
    return row

def update_balance(uid, amount):
    c.execute("UPDATE users SET balance = balance + ? WHERE user_id=?", (amount, uid))
    conn.commit()

def main_menu():
    kb = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    kb.add(KeyboardButton("🎱 ቢንጎ ይጫወቱ (Play)"))
    kb.add(KeyboardButton("💰 ቀሪ ሂሳብ"), KeyboardButton("➕ ገንዘብ አስገባ"))
    kb.add(KeyboardButton("➖ ገንዘብ አውጣ"), KeyboardButton("🎁 ጓደኛ ይጋብዙ"))
    return kb

@bot.message_handler(commands=['start'])
def start(m):
    uid = m.from_user.id
    name = m.from_user.first_name
    bal, _ = get_user(uid, name)
    bot.send_message(
        m.chat.id,
        f"👑 <b>እንኳን ወደ Royal Bingo ET በደህና መጡ፣ {name}!</b>\n\n"
        f"💵 ቀሪ ሂሳብዎ፦ <b>{bal:.2f} ብር</b>\n"
        f"🎯 ጨዋታ ለመጀመር <b>ቢንጎ ይጫወቱ</b> የሚለውን ይጫኑ።",
        parse_mode="HTML",
        reply_markup=main_menu()
    )

@bot.message_handler(commands=['add'])
def admin_add_balance(m):
    if m.from_user.id != ADMIN_ID:
        return
    try:
        _, target_id, amount = m.text.split()
        target_id = int(target_id)
        amount = float(amount)
        get_user(target_id)
        update_balance(target_id, amount)
        bot.send_message(m.chat.id, f"✅ ለተጫዋች <code>{target_id}</code> የ <b>{amount:.2f} ብር</b> ገቢ ተደርጓል።", parse_mode="HTML")
        bot.send_message(target_id, f"🎉 <b>እንኳን ደስ አለዎት!</b> የ <b>{amount:.2f} ብር</b> ገቢዎ ተረጋግጦ ወደ ሂሳብዎ ገብቷል።", parse_mode="HTML")
    except Exception:
        bot.send_message(m.chat.id, "❌ አጠቃቀም፦ <code>/add የተጫዋች_ID መጠን</code>", parse_mode="HTML")

@bot.message_handler(content_types=['web_app_data'])
def handle_web_app_data(m):
    uid = m.from_user.id
    try:
        data = json.loads(m.web_app_data.data)
        if data.get("action") == "bingo_win":
            prize = float(data.get("prize", 0))
            cartela = data.get("cartela", 1)
            update_balance(uid, prize)
            bal, _ = get_user(uid)
            bot.send_message(
                m.chat.id,
                f"🏆 <b>BINGO አሸናፊ!</b>\n\n"
                f"🎫 ካርቴላ፦ <b>#{cartela}</b>\n"
                f"💰 የተገኘ ሽልማት፦ <b>{prize:.2f} ብር</b>\n"
                f"💵 አዲስ ቀሪ ሂሳብ፦ <b>{bal:.2f} ብር</b>",
                parse_mode="HTML"
            )
    except Exception as e:
        print("WebApp Data Error:", e)

@bot.message_handler(func=lambda m: True)
def handle(m):
    uid = m.from_user.id
    bal, ref = get_user(uid, m.from_user.first_name)

    if m.text == "🎱 ቢንጎ ይጫወቱ (Play)":
        ikb = InlineKeyboardMarkup()
        ikb.add(InlineKeyboardButton("🚀 ጨዋታውን ክፈት", web_app=WebAppInfo(url=f"{WEB_APP_URL}?user_id={uid}")))
        bot.send_message(m.chat.id, "መደብ እና ካርቴላ ለመምረጥ ከታች ያለውን ይጫኑ፦", reply_markup=ikb)

    elif m.text == "💰 ቀሪ ሂሳብ":
        bot.send_message(
            m.chat.id,
            f"🆔 መለያ (ID): <code>{uid}</code>\n"
            f"💰 ቀሪ ሂሳብ: <b>{bal:.2f} ብር</b>\n"
            f"👥 የጋበዟቸው: <b>{ref}</b>",
            parse_mode="HTML"
        )

    elif m.text == "➕ ገንዘብ አስገባ":
        ikb = InlineKeyboardMarkup(row_width=2)
        ikb.add(
            InlineKeyboardButton("📱 ቴሌብር (Telebirr)", callback_data="pay_telebirr"),
            InlineKeyboardButton("🏦 ንግድ ባንክ (CBE)", callback_data="pay_cbe")
        )
        bot.send_message(m.chat.id, "ገንዘብ ለማስገባት የሚፈልጉትን መንገድ ይምረጡ፦", reply_markup=ikb)

    elif m.text == "➖ ገንዘብ አውጣ":
        if bal < 50:
            bot.send_message(m.chat.id, f"⚠️ ወጪ ለማድረግ ቢያንስ 50.00 ብር ሊኖርዎት ይገባል። ቀሪ ሂሳብዎ፦ <b>{bal:.2f} ብር</b>", parse_mode="HTML")
        else:
            msg = bot.send_message(m.chat.id, "ማውጣት የሚፈልጉትን የብር መጠን እና አካውንት/ስልክ ቁጥርዎን ይጻፉ (ምሳሌ፦ 100 - 0911223344)፦")
            bot.register_next_step_handler(msg, process_withdraw)

    elif m.text == "🎁 ጓደኛ ይጋብዙ":
        bot.send_message(m.chat.id, f"🔗 መጋበዣ ሊንክዎ፦\n<code>https://t.me{bot.get_me().username}?start={uid}</code>", parse_mode="HTML")

def process_withdraw(m):
    uid = m.from_user.id
    name = m.from_user.first_name
    bot.send_message(m.chat.id, "✅ የወጪ ጥያቄዎ ተልኳል! በጥቂት ደቂቃዎች ውስጥ ይፈጸምልዎታል።")
    bot.send_message(ADMIN_ID, f"💸 <b>አዲስ የወጪ ጥያቄ</b>\n\n👤 ተጫዋች፦ {name} (<code>{uid}</code>)\n📝 ዝርዝር፦ {m.text}", parse_mode="HTML")

@bot.callback_query_handler(func=lambda call: call.data.startswith("pay_"))
def show_payment_info(call):
    if call.data == "pay_telebirr":
        method = "ቴሌብር (Telebirr)"
        label = "📞 ስልክ ቁጥር"
        acc = TELEBIRR_NUMBER
    else:
        method = "ኢትዮጵያ ንግድ ባንክ (CBE)"
        label = "🏦 አካውንት ቁጥር"
        acc = CBE_ACCOUNT_NUMBER

    msg = bot.send_message(
        call.message.chat.id,
        f"💳 <b>በ {method} ገንዘብ ማስገቢያ</b>\n\n"
        f"{label}፦ <code>{acc}</code>\n"
        f"👤 ስም፦ <b>{ACCOUNT_NAME}</b>\n\n"
        f"ብሩን ከላኩ በኋላ የደረሰዎትን የትራንዛክሽን ቁጥር (Transaction ID) እና የላኩትን መጠን እዚህ ይጻፉ፦",
        parse_mode="HTML"
    )
    bot.register_next_step_handler(msg, forward_receipt_to_admin, method)

def forward_receipt_to_admin(m, method):
    uid = m.from_user.id
    name = m.from_user.first_name
    bot.send_message(m.chat.id, "✅ የክፍያ መረጃዎ ተልኳል! አድሚኑ እንዳረጋገጠ ሂሳብዎ ላይ ይገባል።")
    bot.send_message(
        ADMIN_ID,
        f"💰 <b>አዲስ የገቢ መረጃ ({method})</b>\n\n"
        f"👤 ተጫዋች፦ {name} (<code>{uid}</code>)\n"
        f"📝 መልእክት፦ {m.text}\n\n"
        f"ለማጽደቅ፦ <code>/add {uid} መጠን</code>",
        parse_mode="HTML"
    )

class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Royal Bingo Bot is running!")

def run_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), HealthCheckHandler)
    server.serve_forever()

if __name__ == "__main__":
    threading.Thread(target=run_server, daemon=True).start()
    bot.infinity_polling()
