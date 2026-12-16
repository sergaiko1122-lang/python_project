"""Запуск тг бота """

import logging
import os
import sys

from dotenv import load_dotenv

from bot import create_bot
from database import init_db

load_dotenv()

def main() -> None:
    """Включает логирование."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s: %(message)s",
    )

    token = os.getenv("BOT_TOKEN")
    if not token:
        logging.error("Нету токена для тг бота")
        sys.exit(1)

    init_db()

    bot = create_bot(token)
    logging.info("Бот успешно запущен") # С long pulling
    # Игнорирование уже написанных до включения бота сообщений
    bot.infinity_polling()

if __name__ == "__main__":
    main()