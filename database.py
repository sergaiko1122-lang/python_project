"""Инициализация БД через ORM"""

import os
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from models import Base, UserRequest

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///bot_history.db")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)


def init_db() -> None:
    """Первичная инициализация."""
    Base.metadata.create_all(engine)


def save_user_request(user_id: int, filename: str, rows_count: int = 0) -> UserRequest:
    """Сохраняет в БД то что прислал пользователь"""
    with SessionLocal() as session:
        request = UserRequest(
            user_id=user_id,
            filename=filename,
            rows_count=rows_count
        )
        session.add(request)
        session.commit()
        # Нужно что бы получить id
        session.refresh(request)
        return request


def get_user_history(user_id: int, limit: int = 5) -> list:
    """Последние 5 запросов"""
    stmt = (
        select(UserRequest)
        .where(UserRequest.user_id == user_id)
        .order_by(UserRequest.created_at.desc())
        .limit(limit)
    )
    with SessionLocal() as session:
        return list(session.scalars(stmt))