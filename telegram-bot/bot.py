import logging
import os
import threading
import time

import requests
import telebot
from deep_translator import GoogleTranslator
from flask import Flask
from langdetect import LangDetectException, detect

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN environment variable is not set")

SUPPORTED_LANGUAGES = {
    "uz": "Uzbek 🇺🇿",
    "en": "English 🇬🇧",
    "ru": "Russian 🇷🇺",
    "de": "German 🇩🇪",
    "ko": "Korean 🇰🇷",
    "fr": "French 🇫🇷",
    "es": "Spanish 🇪🇸",
    "tr": "Turkish 🇹🇷",
    "zh-CN": "Chinese 🇨🇳",
    "ar": "Arabic 🇸🇦",
    "ja": "Japanese 🇯🇵",
    "it": "Italian 🇮🇹",
    "pt": "Portuguese 🇵🇹",
    "pl": "Polish 🇵🇱",
    "uk": "Ukrainian 🇺🇦",
}

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")

user_settings: dict = {}
user_custom_step: dict = {}
user_custom_source: dict = {}


def get_setting(uid: int) -> dict:
    return user_settings.get(uid, {"source": "auto", "target": "uz"})


def lang_display(code: str) -> str:
    if code == "auto":
        return "Auto-detect 🔀"
    return SUPPORTED_LANGUAGES.get(code, code)


def mode_keyboard() -> telebot.types.InlineKeyboardMarkup:
    kb = telebot.types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        telebot.types.InlineKeyboardButton(
            "🇺🇿 Uzbek → 🇬🇧 English", callback_data="mode:uz:en"
        )
    )
    kb.add(
        telebot.types.InlineKeyboardButton(
            "🇬🇧 English → 🇺🇿 Uzbek", callback_data="mode:en:uz"
        ),
        telebot.types.InlineKeyboardButton(
            "🇷🇺 Russian → 🇺🇿 Uzbek", callback_data="mode:ru:uz"
        ),
    )
    kb.add(
        telebot.types.InlineKeyboardButton(
            "🇩🇪 German → 🇺🇿 Uzbek", callback_data="mode:de:uz"
        ),
        telebot.types.InlineKeyboardButton(
            "🇰🇷 Korean → 🇺🇿 Uzbek", callback_data="mode:ko:uz"
        ),
    )
    kb.add(
        telebot.types.InlineKeyboardButton(
            "🔀 Auto → Uzbek", callback_data="mode:auto:uz"
        ),
        telebot.types.InlineKeyboardButton(
            "🔀 Auto → English", callback_data="mode:auto:en"
        ),
    )
    kb.add(
        telebot.types.InlineKeyboardButton(
            "⚙️ Custom pair", callback_data="mode:custom"
        )
    )
    return kb


def lang_keyboard(exclude: str = None) -> telebot.types.InlineKeyboardMarkup:
    kb = telebot.types.InlineKeyboardMarkup(row_width=2)
    buttons = [
        telebot.types.InlineKeyboardButton(label, callback_data=f"lang:{code}")
        for code, label in SUPPORTED_LANGUAGES.items()
        if code != exclude
    ]
    kb.add(*buttons)
    return kb


@bot.message_handler(commands=["start"])
def cmd_start(message: telebot.types.Message):
    uid = message.from_user.id
    if uid not in user_settings:
        user_settings[uid] = {"source": "auto", "target": "uz"}
    name = message.from_user.first_name or "there"
    bot.send_message(
        message.chat.id,
        f"👋 Hi, <b>{name}</b>!\n\n"
        "I'm your <b>Uzbek Translator Bot</b> 🌐\n\n"
        "Send me any text and I'll translate it automatically!\n\n"
        "Use /mode to switch the translation direction, or /help for all commands.",
    )


@bot.message_handler(commands=["help"])
def cmd_help(message: telebot.types.Message):
    langs = "\n".join(f"• {label}" for label in SUPPORTED_LANGUAGES.values())
    bot.send_message(
        message.chat.id,
        "📖 <b>Commands</b>\n\n"
        "/start — Welcome message\n"
        "/mode — Choose translation direction\n"
        "/settings — View current settings\n"
        "/help — Show this help\n\n"
        "💡 <b>How it works</b>\n"
        "Just send any text — I'll detect the language and translate it.\n\n"
        f"🌐 <b>Supported languages</b>\n{langs}",
    )


@bot.message_handler(commands=["mode"])
def cmd_mode(message: telebot.types.Message):
    user_custom_step.pop(message.from_user.id, None)
    bot.send_message(
        message.chat.id,
        "🔄 <b>Choose translation mode:</b>",
        reply_markup=mode_keyboard(),
    )


@bot.message_handler(commands=["settings"])
def cmd_settings(message: telebot.types.Message):
    uid = message.from_user.id
    s = get_setting(uid)
    bot.send_message(
        message.chat.id,
        f"⚙️ <b>Current settings</b>\n\n"
        f"Source: <b>{lang_display(s['source'])}</b>\n"
        f"Target: <b>{lang_display(s['target'])}</b>\n\n"
        "Use /mode to change.",
    )


@bot.callback_query_handler(func=lambda c: c.data.startswith("mode:"))
def handle_mode(call: telebot.types.CallbackQuery):
    uid = call.from_user.id
    parts = call.data.split(":")

    if parts[1] == "custom":
        user_custom_step[uid] = "source"
        bot.edit_message_text(
            "⚙️ <b>Choose SOURCE language:</b>",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=lang_keyboard(),
            parse_mode="HTML",
        )
        bot.answer_callback_query(call.id)
        return

    source, target = parts[1], parts[2]
    user_settings[uid] = {"source": source, "target": target}
    bot.edit_message_text(
        f"✅ Mode set: <b>{lang_display(source)}</b> → <b>{lang_display(target)}</b>\n\nNow send me any text!",
        call.message.chat.id,
        call.message.message_id,
        parse_mode="HTML",
    )
    bot.answer_callback_query(call.id, "Mode updated!")


@bot.callback_query_handler(func=lambda c: c.data.startswith("lang:"))
def handle_lang(call: telebot.types.CallbackQuery):
    uid = call.from_user.id
    code = call.data.split(":")[1]
    step = user_custom_step.get(uid)

    if step == "source":
        user_custom_source[uid] = code
        user_custom_step[uid] = "target"
        bot.edit_message_text(
            f"✅ Source: <b>{lang_display(code)}</b>\n\nNow choose <b>TARGET language</b>:",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=lang_keyboard(exclude=code),
            parse_mode="HTML",
        )
    elif step == "target":
        source = user_custom_source.pop(uid, "auto")
        user_custom_step.pop(uid, None)
        user_settings[uid] = {"source": source, "target": code}
        bot.edit_message_text(
            f"✅ Mode set: <b>{lang_display(source)}</b> → <b>{lang_display(code)}</b>\n\nNow send me any text!",
            call.message.chat.id,
            call.message.message_id,
            parse_mode="HTML",
        )

    bot.answer_callback_query(call.id)


@bot.message_handler(func=lambda m: m.text and not m.text.startswith("/"))
def handle_text(message: telebot.types.Message):
    uid = message.from_user.id
    if uid in user_custom_step:
        return

    text = message.text.strip()
    s = get_setting(uid)
    source, target = s["source"], s["target"]

    try:
        if source == "auto":
            try:
                detected = detect(text)
            except LangDetectException:
                bot.reply_to(
                    message,
                    "❌ Could not detect the language. Use /mode to set a specific source language.",
                )
                return
            actual_source = detected if detected != target else ("en" if target == "uz" else "uz")
        else:
            actual_source = source

        if actual_source == target:
            bot.reply_to(message, "⚠️ Source and target language are the same.")
            return

        translated = GoogleTranslator(source=actual_source, target=target).translate(text)

        src_label = (
            f"Auto ({lang_display(actual_source)})"
            if source == "auto"
            else lang_display(actual_source)
        )
        bot.reply_to(
            message,
            f"🔤 <b>{src_label}</b> → <b>{lang_display(target)}</b>\n\n{translated}",
        )

    except Exception as e:
        logger.error(f"Translation error: {e}")
        bot.reply_to(
            message,
            "❌ Translation failed. Please try again or use /mode to change settings.",
        )


# ── Flask keep-alive server ────────────────────────────────────────────────

flask_app = Flask(__name__)


@flask_app.route("/")
def home():
    return "Bot is alive!", 200


@flask_app.route("/ping")
def ping():
    return "pong", 200


def run_flask():
    flask_app.run(host="0.0.0.0", port=5000, use_reloader=False)


# ── Self-ping thread (uses localhost — no SSL issues) ─────────────────────

def self_ping():
    time.sleep(30)
    while True:
        for url in [
            "http://localhost:5000/ping",
            "http://localhost:80/api/ping",
        ]:
            try:
                resp = requests.get(url, timeout=10)
                logger.info(f"Self-ping OK → {url} [{resp.status_code}]")
                break
            except Exception as e:
                logger.warning(f"Self-ping failed → {url}: {e}")
        time.sleep(120)


# ── Polling loop with auto-restart ────────────────────────────────────────

def run_bot():
    while True:
        try:
            logger.info("Starting infinity_polling...")
            bot.infinity_polling(
                timeout=10,
                long_polling_timeout=5,
                skip_pending=True,
                restart_on_change=False,
            )
        except Exception as e:
            logger.error(f"Polling crashed: {e}. Restarting in 5 seconds...")
            time.sleep(5)


# ── Entry point ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    flask_thread = threading.Thread(target=run_flask, daemon=True, name="flask")
    flask_thread.start()
    logger.info("Flask server started on port 5000")

    ping_thread = threading.Thread(target=self_ping, daemon=True, name="ping")
    ping_thread.start()
    logger.info("Self-ping thread started (every 2 min, via localhost)")

    run_bot()
