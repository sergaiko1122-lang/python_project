"""Пользовательские декораторы"""

import logging
import time
from functools import wraps

logger = logging.getLogger(__name__)


def execution_timer(func):
    """Декоратор для логов и времени выполнения функции"""
    @wraps(func)  # Сохраняет имя и документацию оригинальной функции
    def wrapper(*args, **kwargs):
        start_time = time.perf_counter()
        result = func(*args, **kwargs)
        end_time = time.perf_counter()

        execution_time = end_time - start_time
        logger.info(f"Функция '{func.__name__}' выполнена за {execution_time:.4f} сек.")

        return result
    return wrapper


def log_errors(func):
    """Декоратор для поимки исключений"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            logger.exception(f"Необработанная ошибка в функции '{func.__name__}': {e}")
            raise
    return wrapper