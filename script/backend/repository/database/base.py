"""Shared SQLAlchemy declarative base for every model."""

from sqlalchemy.orm import DeclarativeBase

from script.backend.logs import logger


class Base(DeclarativeBase):
    def __init_subclass__(cls, **kwargs) -> None:
        super().__init_subclass__(**kwargs)
        logger.info(f"Model registered: {cls.__name__}")
