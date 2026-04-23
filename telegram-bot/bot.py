import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from deep_translator import GoogleTranslator
from langdetect import detect, LangDetectException

from keep_alive import keep_alive
from languages import LANG_FLAGS, SUPPORTED_LANGUAGES

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN environment variable is not set")

bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)


class TranslateState(StatesGroup):
    choosing_target = State()
    translating = State()


def build_language_keyboard(exclude: str = None) -> InlineKeyboardMarkup:
    buttons = []
    row = []
    for code, name in SUPPORTED_LANGUAGES.items():
        if code == exclude:
            continue
        flag = LANG_FLAGS.get(code, "")
        row.append(
            InlineKeyboardButton(
                text=f"{flag} {name}", callback_data=f"lang:{code}"
            )
        )
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def build_mode_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🇺🇿 Uzbek → 🇬🇧 English",
                    callback_data="mode:uz:en",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🇬🇧 English → 🇺🇿 Uzbek",
                    callback_data="mode:en:uz",
                ),
                InlineKeyboardButton(
                    text="🇷🇺 Russian → 🇺🇿 Uzbek",
                    callback_data="mode:ru:uz",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🇩🇪 German → 🇺🇿 Uzbek",
                    callback_data="mode:de:uz",
                ),
                InlineKeyboardButton(
                    text="🇰🇷 Korean → 🇺🇿 Uzbek",
                    callback_data="mode:ko:uz",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🔀 Auto-detect → Uzbek",
                    callback_data="mode:auto:uz",
                ),
                InlineKeyboardButton(
                    text="🔀 Auto-detect → English",
                    callback_data="mode:auto:en",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⚙️ Custom language pair",
                    callback_data="mode:custom",
                ),
            ],
        ]
    )


user_settings: dict[int, dict] = {}


def get_user_setting(user_id: int) -> dict:
    return user_settings.get(user_id, {"source": "auto", "target": "uz"})


@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    name = message.from_user.first_name or "there"
    await message.answer(
        f"👋 Hi, <b>{name}</b>!\n\n"
        "I'm your <b>Uzbek Translator Bot</b> 🌐\n\n"
        "I can translate between <b>Uzbek</b> and many other languages including "
        "English, Russian, German, Korean, and more.\n\n"
        "Just send me any text and I'll translate it automatically!\n\n"
        "Use /mode to switch the translation direction, or /help for all commands.",
        parse_mode="HTML",
    )
    uid = message.from_user.id
    if uid not in user_settings:
        user_settings[uid] = {"source": "auto", "target": "uz"}


@dp.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "📖 <b>Commands</b>\n\n"
        "/start — Welcome message\n"
        "/mode — Choose translation direction\n"
        "/settings — View current translation settings\n"
        "/help — Show this help message\n\n"
        "💡 <b>How it works</b>\n"
        "• Send any text and it will be translated instantly\n"
        "• Auto-detect mode figures out the language for you\n"
        "• Use /mode to pick a specific source → target pair\n\n"
        "🌐 <b>Supported languages</b>\n"
        + "\n".join(
            f"{LANG_FLAGS.get(c, '')} {n}"
            for c, n in SUPPORTED_LANGUAGES.items()
        ),
        parse_mode="HTML",
    )


@dp.message(Command("mode"))
async def cmd_mode(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "🔄 <b>Choose translation mode:</b>",
        reply_markup=build_mode_keyboard(),
        parse_mode="HTML",
    )


@dp.message(Command("settings"))
async def cmd_settings(message: Message):
    uid = message.from_user.id
    s = get_user_setting(uid)
    src = s["source"]
    tgt = s["target"]
    src_name = "Auto-detect" if src == "auto" else f"{LANG_FLAGS.get(src, '')} {SUPPORTED_LANGUAGES.get(src, src)}"
    tgt_name = f"{LANG_FLAGS.get(tgt, '')} {SUPPORTED_LANGUAGES.get(tgt, tgt)}"
    await message.answer(
        f"⚙️ <b>Current settings</b>\n\n"
        f"Source: <b>{src_name}</b>\n"
        f"Target: <b>{tgt_name}</b>\n\n"
        "Use /mode to change.",
        parse_mode="HTML",
    )


@dp.callback_query(F.data.startswith("mode:"))
async def handle_mode(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    uid = callback.from_user.id

    if parts[1] == "custom":
        await state.set_state(TranslateState.choosing_target)
        await state.update_data(step="source")
        await callback.message.edit_text(
            "⚙️ <b>Custom pair — choose SOURCE language:</b>",
            reply_markup=build_language_keyboard(),
            parse_mode="HTML",
        )
        await callback.answer()
        return

    source = parts[1]
    target = parts[2]
    user_settings[uid] = {"source": source, "target": target}

    src_name = "Auto-detect" if source == "auto" else f"{LANG_FLAGS.get(source, '')} {SUPPORTED_LANGUAGES.get(source, source)}"
    tgt_name = f"{LANG_FLAGS.get(target, '')} {SUPPORTED_LANGUAGES.get(target, target)}"

    await callback.message.edit_text(
        f"✅ Mode set: <b>{src_name}</b> → <b>{tgt_name}</b>\n\n"
        "Now send me any text to translate!",
        parse_mode="HTML",
    )
    await callback.answer("Mode updated!")


@dp.callback_query(F.data.startswith("lang:"), TranslateState.choosing_target)
async def handle_custom_lang(callback: CallbackQuery, state: FSMContext):
    lang_code = callback.data.split(":")[1]
    data = await state.get_data()
    uid = callback.from_user.id

    if data.get("step") == "source":
        await state.update_data(step="target", source=lang_code)
        await callback.message.edit_text(
            f"✅ Source: <b>{LANG_FLAGS.get(lang_code, '')} {SUPPORTED_LANGUAGES.get(lang_code, lang_code)}</b>\n\n"
            "Now choose <b>TARGET language</b>:",
            reply_markup=build_language_keyboard(exclude=lang_code),
            parse_mode="HTML",
        )
    else:
        source = data.get("source", "auto")
        user_settings[uid] = {"source": source, "target": lang_code}
        src_name = f"{LANG_FLAGS.get(source, '')} {SUPPORTED_LANGUAGES.get(source, source)}"
        tgt_name = f"{LANG_FLAGS.get(lang_code, '')} {SUPPORTED_LANGUAGES.get(lang_code, lang_code)}"
        await state.clear()
        await callback.message.edit_text(
            f"✅ Mode set: <b>{src_name}</b> → <b>{tgt_name}</b>\n\n"
            "Now send me any text to translate!",
            parse_mode="HTML",
        )

    await callback.answer()


@dp.message(F.text)
async def handle_text(message: Message, state: FSMContext):
    current_state = await state.get_state()
    if current_state is not None:
        return

    uid = message.from_user.id
    text = message.text.strip()

    if not text:
        return

    s = get_user_setting(uid)
    source = s["source"]
    target = s["target"]

    try:
        if source == "auto":
            detected = detect(text)
            actual_source = detected
            if detected == target:
                actual_source = "uz" if target != "uz" else "en"
        else:
            actual_source = source

        if actual_source == target:
            await message.answer("⚠️ Source and target language are the same.")
            return

        translator = GoogleTranslator(source=actual_source, target=target)
        translated = translator.translate(text)

        src_display = (
            f"Auto ({LANG_FLAGS.get(actual_source, '')} {SUPPORTED_LANGUAGES.get(actual_source, actual_source)})"
            if source == "auto"
            else f"{LANG_FLAGS.get(actual_source, '')} {SUPPORTED_LANGUAGES.get(actual_source, actual_source)}"
        )
        tgt_display = f"{LANG_FLAGS.get(target, '')} {SUPPORTED_LANGUAGES.get(target, target)}"

        await message.answer(
            f"🔤 <b>{src_display}</b> → <b>{tgt_display}</b>\n\n"
            f"{translated}",
            parse_mode="HTML",
        )

    except LangDetectException:
        await message.answer(
            "❌ Could not detect the language. Please use /mode to set a specific source language."
        )
    except Exception as e:
        logger.error(f"Translation error: {e}")
        await message.answer(
            "❌ Translation failed. Please try again or use /mode to change settings."
        )


async def main():
    keep_alive()
    logger.info("Starting Uzbek Translator Bot...")
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())
