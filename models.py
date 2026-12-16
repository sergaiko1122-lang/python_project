"""ORM модель"""

from datetime import datetime
from sqlalchemy import Column, DateTime, Integer, String
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class UserRequest(Base):
    __tablename__ = "requests"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, index=True)
    filename = Column(String(255))
    rows_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.now)