from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database.database import Base


class Settings(Base):
    """
    Системные настройки магазина (Singleton - ровно одна запись).
    Позволяет администратору управлять каналами уведомлений и контактной информацией
    через API / админку без необходимости перезапуска сервиса и правки .env.
    """
    __tablename__ = "site_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Telegram уведомления менеджерам
    telegram_chat_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    telegram_notifications_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Email уведомления
    email_notifications_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    manager_notification_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    manager_email_notifications_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Общие данные магазина / контакты
    company_name: Mapped[str] = mapped_column(String(255), nullable=False, default="Rope Shop")
    contact_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, default=None)
    contact_phone: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, default=None)
    contact_telegram: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, default=None)
    contact_whatsapp: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, default=None)
    contact_instagram: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, default=None)
    contact_facebook: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, default=None)
    contact_youtube: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, default=None)
    contact_tik_tok: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, default=None)
    site_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, default=None)

    # Параметры доставки и адрес мастерской для давальческих канатов
    packaging_weight_g: Mapped[int] = mapped_column(Integer, nullable=False, default=300, server_default="300")
    workshop_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, default=None)
    workshop_street: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, default=None)
    workshop_postal_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, default=None)
    workshop_city: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, default=None)
    workshop_country: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, default=None)
    workshop_hours: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, default=None)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
