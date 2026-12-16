"""Telegram бот - принимает CSV с логами и возвращает аналитику."""

import logging
import tempfile
from pathlib import Path

import telebot
from telebot import types

from analyzer import LogAnalyzer
from database import get_user_history, save_user_request
from decorators import log_errors
from exceptions import LogAnalyzerError

logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 15 * 1024 * 1024  # 15 МБ

WELCOME_TEXT = (
    "Привет! Я бот который делает анализ логов сайта.\n\n"
    "Пришли CSV-файл с колонками: timestamp, url, status_code.\n"
    "(Опционально: ip_address, method, response_size)\n\n"
    "Команды:\n/help - эта справка\n/history - последние 5 твоих загрузкок"
)

def get_main_keyboard() -> types.ReplyKeyboardMarkup:
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    keyboard.add(
        types.KeyboardButton("/help"),
        types.KeyboardButton("/history"),
    )
    return keyboard

def create_bot(token: str) -> telebot.TeleBot:
    bot = telebot.TeleBot(token)

    @bot.message_handler(commands=["start", "help"])
    @log_errors
    def send_welcome(message):
        bot.reply_to(
            message,
            WELCOME_TEXT,
            reply_markup=get_main_keyboard(),
        )

    @bot.message_handler(commands=["history"])
    @log_errors
    def send_history(message):
        rows = get_user_history(message.from_user.id)
        if not rows:
            bot.reply_to(message, "Пусто, пока ничего не присылали.")
            return

        text = "Последние загрузки:\n" + "\n".join(
            f"{r.created_at:%d.%m.%Y %H:%M} — {r.filename} ({r.rows_count} строк)"
            for r in rows
        )
        bot.reply_to(message, text)

    @bot.message_handler(content_types=["document"])
    @log_errors
    def handle_document(message):
        chat_id = message.chat.id
        user_id = message.from_user.id

        doc = message.document
        name = doc.file_name or "log.csv"

        if not name.lower().endswith(".csv"):
            bot.reply_to(message, "Нужен файл в формате *.csv")
            return

        if doc.file_size > MAX_FILE_SIZE:
            bot.reply_to(message, "Сликшом большой файл, пришли < 15 мб")
            return

        bot.reply_to(message, "Файл получен, анализирую...")
        file_info = bot.get_file(doc.file_id)
        payload = bot.download_file(file_info.file_path)

        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "access_log.csv"
            csv_path.write_bytes(payload)

            try:
                analyzer = LogAnalyzer(csv_path)
                rows_count = analyzer.load_data()
                summary = analyzer.build_summary()

                chart_status = Path(tmp) / "status.png"
                chart_temp = Path(tmp) / "temp.png"

                analyzer.plot_status_codes(chart_status)
                analyzer.plot_activity_heatmap(chart_temp)

                charts = [chart_status, chart_temp]

            except LogAnalyzerError as e:
                bot.reply_to(message, f"Не удалось разобрать файл: {e}")
                return
            except Exception as e:
                logger.exception("Внутренняя ошибка при анализе %s: %s", name, e)
                bot.reply_to(message, "Внутренняя ошибка. Попробуйте другой файл.")
                return
            bot.reply_to(message, summary)
            for chart in charts:
                with open(chart, "rb") as photo:
                    bot.send_photo(chat_id, photo)
            save_user_request(user_id, name, rows_count)


    @bot.message_handler(content_types=["text"])
    @log_errors
    def fallback(message):
        bot.reply_to(message, "Пришли CSV-файл документом или набери /help.")

    return bot
