
import os
import re
import time
import sqlite3
import threading
import random
import requests
from bs4 import BeautifulSoup
from flask import Flask, request, jsonify
from flask_cors import CORS
import telebot
from telebot.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
ADMIN_ID = 5671990652
TELEBIRR_PHONE = "0906972450"
RECEIVER_NAMES = ["kiros baye", "ኪሮስ ባየ", "kiros"]
WEB_APP_URL = "https://vercel.app"

bot = telebot.TeleBot(BOT_TOKEN)
app = Flask(__name__)
CORS(app)

def init_db():
    conn = sqlite3.connect("bingo.db", check_same_thread=False)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    full_name TEXT,
                    balance REAL DEFAULT 0.0
                )""")
    c.execute("""CREATE TABLE IF NOT EXISTS used_tids (
                    tid TEXT PRIMARY KEY,
                    user_id INTEGER,
                    amount REAL
                )""")
    conn.commit()
    conn.close()

init_db()

def get_balance(user_id, full_name="Player"):
    conn = sqlite3.connect("bingo.db")
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users (user_id, full_name, balance) VALUES (?, ?, 0.0)", (user_id, full_name))
    conn.commit()
    c.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,))
    bal = c.fetchone()[0]
    conn.close()
    return bal

def update_balance(user_id, amount):
    conn = sqlite3.connect("bingo.db")
    c = conn.cursor()
    c.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, user_id))
    conn.commit()
    conn.close()

def verify_telebirr_receipt(tid):
    url = f"https://ethiotelecom.et{tid}"
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        res = requests.get(url, headers=headers, timeout=15)
        if res.status_code != 200:
            return None, "ደረሰኙ አልተገኘም (Invalid Receipt Link)።"
        soup = BeautifulSoup(res.text, "html.parser")
        text = soup.get_text(" ", strip=True).lower()
        if not any(name in text for name in RECEIVER_NAMES):
            return None, "ደረሰኙ ወደ ኪሮስ ባየ (0906972450) አልተላከም!"
        amount_match = re.search(r"(\d+\.\d{2})\s*(?:birr|etb)", text, re.IGNORECASE)
        if not amount_match:
            return None, "የብሩን መጠን ከደረሰኙ ላይ ማንበብ አልተቻለም።"
        return float(amount_match.group(1)), "Success"
    except Exception:
        return None, "የቴሌብር ሰርቨር መልስ አልሰጠም፣ ትንሽ ቆይተው ይሞክሩ።"

game_state = {
    "status": "waiting",
    "timer": 40,
    "called_numbers": [],
    "all_numbers": list(range(1, 76)),
    "players": {}
}

def game_loop():
    while True:
        if game_state["status"] == "waiting":
            if game_state["timer"] > 0:
                time.sleep(1)
                game_state["timer"] -= 1
            else:
                game_state["status"] = "playing"
                game_state["called_numbers"] = []
                nums = list(range(1, 76))
                random.shuffle(nums)
                game_state["all_numbers"] = nums
        elif game_state["status"] == "playing":
            if len(game_state["all_numbers"]) > 0:
                time.sleep(3)
                next_num = game_state["all_numbers"].pop(0)
                game_state["called_numbers"].append(next_num)
            else:
                time.sleep(5)
                game_state["status"] = "waiting"
                game_state["timer"] = 40
                game_state["players"] = {}

threading.Thread(target=game_loop, daemon=True).start()

@app.route("/api/state", methods=["GET"])
def api_state():
    user_id = request.args.get("user_id", type=int)
    bal = get_balance(user_id) if user_id else 0.0
    return jsonify({
        "status": game_state["status"],
        "timer": game_state["timer"],
        "called_numbers": game_state["called_numbers"],
        "balance": bal,
        "players_count": len(game_state["players"])
    })

@app.route("/api/join", methods=["POST"])
def api_join():
    data = request.json
    user_id = int(data.get("user_id"))
    bet = float(data.get("bet"))
    card_id = int(data.get("card_id"))
    if game_state["status"] != "waiting":
        return jsonify({"ok": False, "msg": "ጨዋታው ተጀምሯል! የሚቀጥለውን ዙር ይጠብቁ።"})
    if user_id in game_state["players"]:
        return jsonify({"ok": False, "msg": "ቀድመው ካርቴላ መርጠዋል!"})
    bal = get_balance(user_id)
    if bal < bet:
        return jsonify({"ok": False, "msg": "በቂ ቀሪ ሂሳብ የለዎትም! መጀመሪያ ገንዘብ ያስገቡ።"})
    update_balance(user_id, -bet)
    game_state["players"][user_id] = {"card": card_id, "bet": bet}
    return jsonify({"ok": True, "balance": get_balance(user_id)})

@app.route("/api/win", methods=["POST"])
def api_win():
    data = request.json
    user_id = int(data.get("user_id"))
    if game_state["status"] == "playing" and user_id in game_state["players"]:
        total_pot = sum(p["bet"] for p in game_state["players"].values())
        prize = total_pot * 0.80
        if prize < 10:
            prize = game_state["players"][user_id]["bet"] * 1.8
        update_balance(user_id, prize)
        game_state["status"] = "waiting"
        game_state["timer"] = 40
        game_state["players"] = {}
        try:
            bot.send_message(user_id, f"🎉 እንኳን ደስ አለዎት! ቢንጎ አሸንፈው {prize:.2f} ETB አግኝተዋል!")
        except Exception:
            pass
        return jsonify({"ok": True, "prize": prize})
    return jsonify({"ok": False})

def main_menu():
    markup = ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row(KeyboardButton("🎱 ቢንጎ ይጫወቱ (Play)"))
    markup.row(KeyboardButton("💰 ቀሪ ሂሳብ"), KeyboardButton("➕ ገንዘብ አስገባ"))
    markup.row(KeyboardButton("➖ ገንዘብ አውጣ"), KeyboardButton("🎁 ጓደኛ ይጋብዙ"))
    return markup

@bot.message_handler(commands=["start"])
def start_cmd(msg):
    user_id = msg.from_user.id
    name = msg.from_user.first_name
    bal = get_balance(user_id, name)
    bot.send_message(
        msg.chat.id,
        f"👑 **እንኳን ወደ Royal Bingo ET በደህና መጡ!**\n\n"
        f"👤 ተጫዋች፦ {name}\n"
        f"💰 ቀሪ ሂሳብ፦ **{bal:.2f} ETB**",
        parse_mode="Markdown",
        reply_markup=main_menu()
    )

@bot.message_handler(func=lambda m: m.text == "💰 ቀሪ ሂሳብ")
def check_bal(msg):
    bal = get_balance(msg.from_user.id, msg.from_user.first_name)
    bot.send_message(msg.chat.id, f"💰 አሁን ያለዎት ቀሪ ሂሳብ፦ **{bal:.2f} ETB** ነው።", parse_mode="Markdown")

@bot.message_handler(func=lambda m: m.text == "➕ ገንዘብ አስገባ")
def deposit_info(msg):
    bot.send_message(
        msg.chat.id,
        f"📱 **በቴሌብር (Telebirr) ገንዘብ ማስገቢያ**\n\n"
        f"1️⃣ ወደዚህ ቁጥር ብር ይላኩ፦ `{TELEBIRR_PHONE}`\n"
        f"2️⃣ የስም ማረጋገጫ፦ **ኪሮስ ባየ (Kiros Baye)**\n\n"
        f"✅ ብሩን እንደላኩ ከቴሌብር የመጣልዎትን **ሙሉ የ SMS መልዕክት** (ወይም የደረሰኝ ሊንክ / TID) እዚህ ኮፒ አድርገው ይላኩ፤ ሲስተሙ በራሱ አረጋግጦ ወዲያውኑ ሂሳብዎ ላይ ይጨምራል!",
        parse_mode="Markdown"
    )

@bot.message_handler(func=lambda m: m.text == "🎱 ቢንጎ ይጫወቱ (Play)")
def play_game(msg):
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("🚀 ጨዋታውን ክፈት", web_app=WebAppInfo(url=WEB_APP_URL)))
    bot.send_message(msg.chat.id, "ካርቴላ ለመምረጥ እና ጨዋታውን ለመቀላቀል ከታች ያለውን ይጫኑ፦", reply_markup=markup)

@bot.message_handler(commands=["add"])
def admin_add(msg):
    if msg.from_user.id != ADMIN_ID:
        return
    try:
        parts = msg.text.split()
        target_id = int(parts[1])
        amount = float(parts[2])
        update_balance(target_id, amount)
        bot.reply_to(msg, f"✅ ለ {target_id} የ {amount:.2f} ETB ተጨምሯል።")
        bot.send_message(target_id, f"✅ አድሚን {amount:.2f} ETB ወደ ሂሳብዎ ጨምሯል!")
    except Exception:
        bot.reply_to(msg, "አጠቃቀም፦ `/add 5671990652 50`", parse_mode="Markdown")

@bot.message_handler(func=lambda m: True)
def handle_all_messages(msg):
    if not msg.text:
        return
    text = msg.text.strip()
    tid_match = re.search(r"(?:receipt/|ቁጥርዎ\s+|TID[:\s]*)([A-Z0-9]{8,12})", text, re.IGNORECASE)
    if not tid_match and re.fullmatch(r"[A-Z0-9]{8,12}", text, re.IGNORECASE):
        tid_match = re.match(r"([A-Z0-9]{8,12})", text, re.IGNORECASE)

    if tid_match:
        tid = tid_match.group(1).upper()
        wait_msg = bot.reply_to(msg, f"🔍 የTelebirr ደረሰኝ እየተመረመረ ነው (TID: `{tid}`)...", parse_mode="Markdown")
        conn = sqlite3.connect("bingo.db")
        c = conn.cursor()
        c.execute("SELECT tid FROM used_tids WHERE tid = ?", (tid,))
        if c.fetchone():
            conn.close()
            bot.edit_message_text("❌ ይህ ደረሰኝ (TID) ከዚህ በፊት ጥቅም ላይ ውሏል!", msg.chat.id, wait_msg.message_id)
            return
        amount, status = verify_telebirr_receipt(tid)
        if amount:
            c.execute("INSERT INTO used_tids (tid, user_id, amount) VALUES (?, ?, ?)", (tid, msg.from_user.id, amount))
            conn.commit()
            conn.close()
            update_balance(msg.from_user.id, amount)
            new_bal = get_balance(msg.from_user.id)
            bot.edit_message_text(
                f"✅ **Telebirr Deposit Verified**\n\n"
                f"💰 Amount: **{amount:.2f} ETB**\n"
                f"💳 New Balance: **{new_bal:.2f} ETB**\n"
                f"🔖 TID: `{tid}`",
                msg.chat.id,
                wait_msg.message_id,
                parse_mode="Markdown"
            )
            bot.send_message(ADMIN_ID, f"💰 አዲስ አውቶማቲክ ክፍያ፦ {amount:.2f} ETB ከ {msg.from_user.first_name} (TID: {tid})")
        else:
            conn.close()
            bot.edit_message_text(f"❌ ማረጋገጥ አልተቻለም፦ {status}", msg.chat.id, wait_msg.message_id)

@app.route("/")
def home():
    return "Royal Bingo ET Server is Running!"

def run_bot():
    while True:
        try:
            bot.remove_webhook()
            time.sleep(2)
            bot.infinity_polling(timeout=30, long_polling_timeout=20)
        except Exception as e:
            print("Bot polling error, retrying in 5s:", e)

