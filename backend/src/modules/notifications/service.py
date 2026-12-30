from __future__ import annotations

import html
import logging
import re
from datetime import datetime
from typing import TYPE_CHECKING, Optional, Tuple

_CTRL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")


def sanitize_email_subject(value: str, max_len: int = 200) -> str:
    """Removes CR/LF and ASCII control characters from email subjects."""
    cleaned = _CTRL_CHARS_RE.sub(" ", str(value))
    return " ".join(cleaned.split())[:max_len]

from src.core.config.config import Config
from src.core.i18n import get_text, normalize_language
from src.modules.notifications.models_dto import TestNotificationResponseDTO
from src.modules.senders.email_service import EmailSenderService
from src.modules.senders.exception import (
    EmailSenderException,
    TelegramSenderException,
)
from src.modules.senders.telegram_service import TelegramSenderService
from src.modules.settings.models_dto import SettingsResponseDTO
from src.modules.settings.service import SettingsService

if TYPE_CHECKING:
    from src.modules.contact_requests.models_dto import ContactRequestResponseDTO
    from src.modules.quote_requests.models_dto import QuoteRequestResponseDTO

logger = logging.getLogger(__name__)


EMAILS_DOMAIN = "emails"


class NotificationService:
    def __init__(
        self,
        config: Config,
        settings_service: SettingsService,
        email_sender: EmailSenderService,
        telegram_sender: TelegramSenderService,
    ):
        self.config = config
        self.settings_service = settings_service
        self.email_sender = email_sender
        self.telegram_sender = telegram_sender

    async def get_settings(self) -> SettingsResponseDTO:
        if self.settings_service is None:
            raise RuntimeError("SettingsService is not configured in NotificationService")
        return await self.settings_service.get_settings()

    def can_send_customer_email(
        self,
        settings: SettingsResponseDTO,
        recipient_email: Optional[str] = None,
        identifier: str = "",
    ) -> bool:
        """
        Проверяет возможность и необходимость отправки email клиенту:
        - включены ли email-уведомления в настройках сайта;
        - настроены ли SMTP-параметры сервера;
        - передан ли непустой адрес получателя.
        """
        if not settings.email_notifications_enabled:
            logger.info("Customer email notifications disabled in settings. Skipping for %s", identifier)
            return False

        if not self.config.email.is_configured:
            logger.info("SMTP credentials not configured in env. Skipping customer email for %s", identifier)
            return False

        if not recipient_email or not recipient_email.strip():
            logger.info("Recipient email is empty. Skipping customer email for %s", identifier)
            return False

        return True

    def can_send_manager_email(
        self,
        settings: SettingsResponseDTO,
        manager_email: Optional[str] = None,
        identifier: str = "",
    ) -> bool:
        """
        Проверяет возможность и необходимость отправки email менеджеру:
        - настроены ли SMTP-параметры сервера;
        - включены ли email-уведомления менеджеров / общие email-уведомления;
        - задан ли адрес менеджера.
        """
        if not self.config.email.is_configured:
            logger.info("SMTP credentials not configured in env. Skipping manager email for %s", identifier)
            return False

        if not settings.manager_email_notifications_enabled and not settings.email_notifications_enabled:
            logger.info("Manager email notifications disabled in settings. Skipping for %s", identifier)
            return False

        if not manager_email or not manager_email.strip():
            logger.info("Manager notification email not configured. Skipping manager email for %s", identifier)
            return False

        return True

    def can_send_telegram(
        self,
        settings: SettingsResponseDTO,
        identifier: str = "",
    ) -> Tuple[bool, Optional[str]]:
        """
        Проверяет возможность и необходимость отправки Telegram-уведомления:
        - включены ли TG-уведомления в настройках;
        - задан ли рабочий chat_id в настройках;
        - настроен ли TELEGRAM_BOT_TOKEN в окружении.
        """
        if not settings.telegram_notifications_enabled:
            msg = f"Telegram notifications disabled in settings. Skipping for {identifier}"
            logger.info(msg)
            return False, "Telegram notifications are disabled in site settings"

        chat_id = settings.telegram_chat_id
        if not chat_id or not str(chat_id).strip():
            msg = (
                f"Telegram notification skipped for {identifier}: "
                "'telegram_chat_id' is not configured in site settings."
            )
            logger.warning(msg)
            return False, msg

        if not self.config.telegram.is_configured:
            msg = (
                f"Telegram notification skipped for {identifier}: "
                "'TELEGRAM_BOT_TOKEN' is not configured in environment variables."
            )
            logger.warning(msg)
            return False, msg

        return True, None

    def _email_text(self, lang: str, key: str, **kwargs) -> str:
        locales_dir = getattr(getattr(self.config, "paths", None), "locales_dir", None)
        return get_text(lang, EMAILS_DOMAIN, key, localedir=locales_dir, **kwargs)

    @staticmethod
    def _normalize_locale(locale_val: Optional[str], default: str = "de") -> str:
        return normalize_language(locale_val, default=default)

    async def notify_new_quote_request(
        self,
        quote: QuoteRequestResponseDTO,
        settings: Optional[SettingsResponseDTO] = None,
    ) -> None:
        """
        Фоновая задача для отправки уведомлений по новой заявке:
        - Email клиенту (на языке заказа)
        - Telegram менеджерам (пуш в рабочий чат)
        - Email менеджерам (копия заявки, если настроено)

        Любые ошибки внутри каналов логируются и не прерывают выполнение других каналов.
        """
        try:
            if settings is None:
                settings = await self.get_settings()
        except Exception as e:
            logger.error(
                "Failed to load settings for notification %s: %s",
                quote.request_number,
                e,
                exc_info=True,
            )
            return

        # 1. Отправка Email клиенту
        try:
            await self.send_customer_email(quote, settings)
        except Exception as e:
            logger.error(
                "Failed to send customer email for %s: %s",
                quote.request_number,
                e,
                exc_info=True,
            )

        # 2. Отправка Telegram в чат менеджеров
        try:
            await self.send_manager_telegram(quote, settings)
        except Exception as e:
            logger.error(
                "Failed to send Telegram notification for %s: %s",
                quote.request_number,
                e,
                exc_info=True,
            )

        # 3. Отправка Email копии менеджерам (при включённой опции)
        try:
            await self.send_manager_email(quote, settings)
        except Exception as e:
            logger.error(
                "Failed to send manager email for %s: %s",
                quote.request_number,
                e,
                exc_info=True,
            )

    async def send_customer_email(
        self,
        quote: QuoteRequestResponseDTO,
        settings: SettingsResponseDTO,
    ) -> bool:
        if not self.can_send_customer_email(
            settings=settings,
            recipient_email=quote.email,
            identifier=quote.request_number,
        ):
            return False

        lang = self._normalize_locale(getattr(quote, "locale", None), default="de")

        currency_val = quote.currency.value if hasattr(quote.currency, "value") else str(quote.currency)
        safe_name = " ".join(quote.name.split())[:100]
        lines = [
            self._email_text(lang, "quote_email.greeting", name=safe_name),
            self._email_text(lang, "quote_email.intro", company_name=settings.company_name),
            self._email_text(lang, "quote_email.registered", request_number=quote.request_number),
            self._email_text(
                lang,
                "quote_email.total",
                total_price=quote.total_price,
                currency=currency_val,
            ),
        ]

        if quote.is_urgent:
            lines.append(self._email_text(lang, "quote_email.urgent"))

        if quote.rope_items:
            lines.append(self._email_text(lang, "quote_email.ropes_header"))
            end_a_label = self._email_text(lang, "quote_email.end_a")
            end_b_label = self._email_text(lang, "quote_email.end_b")
            for idx, item in enumerate(quote.rope_items, 1):
                item_line = (
                    f"  {idx}. {item.product_name_snapshot} ({item.color_name_snapshot}), "
                    f"{item.diameter_mm} mm, {item.length_m} m"
                )
                if item.end_a_name_snapshot:
                    item_line += f" | {end_a_label}: {item.end_a_name_snapshot}"
                if item.end_b_name_snapshot:
                    item_line += f" | {end_b_label}: {item.end_b_name_snapshot}"
                item_line += f" — {item.total_cost:.2f} {currency_val}"
                lines.append(item_line)

        if quote.service_items:
            lines.append(self._email_text(lang, "quote_email.services_header"))
            for idx, srv in enumerate(quote.service_items, 1):
                lines.append(
                    f"  {idx}. {srv.service_name_snapshot} ({srv.material_name_snapshot}), "
                    f"{srv.diameter_mm} mm — {srv.total_cost:.2f} {currency_val}"
                )

        if quote.extra_items:
            lines.append(self._email_text(lang, "quote_email.extras_header"))
            for idx, extra in enumerate(quote.extra_items, 1):
                lines.append(
                    f"  {idx}. {extra.name_snapshot} x{extra.quantity} — {extra.total_cost:.2f} {currency_val}"
                )

        site_url = settings.site_url or getattr(getattr(self.config, "default_site_settings", None), "site_url", "") or ""
        tracking_token = getattr(quote, "tracking_token", None)
        if tracking_token and hasattr(self.config, "order_tracking"):
            tracking_url = self.config.order_tracking.url_template.format(
                site_url=site_url.rstrip("/"),
                request_number=quote.request_number,
                token=tracking_token,
            )
            lines.append(self._email_text(lang, "quote_email.tracking_link", tracking_url=tracking_url))

        lines.append(self._email_text(lang, "quote_email.footer"))
        if settings.contact_phone:
            lines.append(self._email_text(lang, "quote_email.phone", phone=settings.contact_phone))
        if settings.contact_email:
            lines.append(self._email_text(lang, "quote_email.email", email=settings.contact_email))

        subject = sanitize_email_subject(
            self._email_text(
                lang,
                "quote_email.subject",
                request_number=quote.request_number,
                company_name=settings.company_name,
            )
        )
        body = "\n".join(lines)

        try:
            await self.email_sender.send_email(
                to_email=quote.email,
                subject=subject,
                body=body,
            )
            logger.info("Confirmation email (%s) sent to %s for %s", lang, quote.email, quote.request_number)
            return True
        except EmailSenderException as e:
            logger.error("Failed to send customer email for %s: %s", quote.request_number, e.message)
            return False
        except Exception as e:
            logger.error("Unexpected error sending customer email for %s: %s", quote.request_number, e, exc_info=True)
            return False

    async def send_manager_telegram(
        self,
        quote: QuoteRequestResponseDTO,
        settings: SettingsResponseDTO,
    ) -> Tuple[bool, Optional[str]]:
        """
        Отправляет уведомление в Telegram менеджерам с детальной обработкой ошибок.
        Возвращает (success: bool, error_message: Optional[str]).
        """
        can_send, reason = self.can_send_telegram(settings=settings, identifier=quote.request_number)
        if not can_send:
            return False, reason

        chat_id = settings.telegram_chat_id
        urgent_badge = "🚨 <b>ВНИМАНИЕ: СРОЧНЫЙ ЗАКАЗ!</b>\n" if quote.is_urgent else ""
        escaped_name = html.escape(quote.name)
        escaped_email = html.escape(quote.email)
        escaped_phone = html.escape(quote.phone or "не указан")
        escaped_comment = html.escape(quote.comment or "—")
        currency_val = quote.currency.value if hasattr(quote.currency, "value") else str(quote.currency)

        text = (
            f"{urgent_badge}"
            f"🆕 <b>Новая заявка:</b> <code>{html.escape(quote.request_number)}</code>\n"
            f"👤 <b>Клиент:</b> {escaped_name}\n"
            f"📧 <b>Email:</b> {escaped_email}\n"
            f"📞 <b>Телефон:</b> {escaped_phone}\n"
            f"💰 <b>Сумма:</b> <b>{quote.total_price:.2f} {currency_val}</b>\n"
            f"💬 <b>Комментарий:</b> {escaped_comment}\n"
        )

        if quote.rope_items:
            text += f"🪢 <b>Позиций канатов:</b> {len(quote.rope_items)}\n"

        try:
            await self.telegram_sender.send_message(
                chat_id=chat_id,
                text=text,
                parse_mode="HTML",
            )
            logger.info("Telegram notification sent for %s to chat %s", quote.request_number, chat_id)
            return True, None
        except TelegramSenderException as e:
            logger.error("Failed to send Telegram notification for %s: %s", quote.request_number, e.message)
            return False, e.message
        except Exception as e:
            logger.error("Unexpected error while sending Telegram notification for %s: %s", quote.request_number, e, exc_info=True)
            return False, str(e)

    async def send_manager_email(
        self,
        quote: QuoteRequestResponseDTO,
        settings: SettingsResponseDTO,
    ) -> bool:
        if not settings.manager_email_notifications_enabled:
            return False

        if not self.can_send_manager_email(
            settings=settings,
            manager_email=settings.manager_notification_email,
            identifier=quote.request_number,
        ):
            return False

        currency_val = quote.currency.value if hasattr(quote.currency, "value") else str(quote.currency)
        urgent_prefix = "[СРОЧНО] " if quote.is_urgent else ""
        subject = sanitize_email_subject(
            f"{urgent_prefix}Новая заявка {quote.request_number} на сумму "
            f"{quote.total_price:.2f} {currency_val}"
        )

        body = (
            f"Поступила новая заявка {quote.request_number}\n\n"
            f"Клиент: {quote.name}\n"
            f"Email: {quote.email}\n"
            f"Телефон: {quote.phone or 'не указан'}\n"
            f"Сумма: {quote.total_price:.2f} {currency_val}\n"
            f"Комментарий: {quote.comment or 'нет'}\n"
        )

        try:
            await self.email_sender.send_email(
                to_email=settings.manager_notification_email,
                subject=subject,
                body=body,
            )
            logger.info("Manager copy email sent to %s for %s", settings.manager_notification_email, quote.request_number)
            return True
        except EmailSenderException as e:
            logger.error("Failed to send manager email for %s: %s", quote.request_number, e.message)
            return False
        except Exception as e:
            logger.error("Unexpected error sending manager email for %s: %s", quote.request_number, e, exc_info=True)
            return False

    async def notify_new_contact_request(
        self,
        contact: ContactRequestResponseDTO,
        settings: SettingsResponseDTO,
    ) -> None:
        """
        Фоновая/сервисная задача для отправки уведомлений по новой контактной заявке:
        - Telegram менеджерам (пуш в рабочий чат)
        - Email менеджерам (уведомление о новой заявке)
        - Email клиенту (подтверждение получения)

        Любые ошибки логируются и не прерывают выполнение сервиса.
        """
        # 1. Отправка Telegram в чат менеджеров
        try:
            await self.send_contact_telegram(contact, settings)
        except Exception as e:
            logger.error(
                "Failed to send Telegram notification for contact request #%s: %s",
                getattr(contact, "id", None),
                e,
                exc_info=True,
            )

        # 2. Отправка Email менеджерам (уведомление о новой заявке)
        try:
            await self.send_contact_manager_email(contact, settings)
        except Exception as e:
            logger.error(
                "Failed to send manager email for contact request #%s: %s",
                getattr(contact, "id", None),
                e,
                exc_info=True,
            )

        # 3. Отправка Email клиенту (подтверждение)
        try:
            await self.send_contact_customer_email(contact, settings)
        except Exception as e:
            logger.error(
                "Failed to send customer email for contact request #%s: %s",
                getattr(contact, "id", None),
                e,
                exc_info=True,
            )

    async def send_contact_telegram(
        self,
        contact: ContactRequestResponseDTO,
        settings: SettingsResponseDTO,
    ) -> Tuple[bool, Optional[str]]:
        """
        Отправляет уведомление в Telegram менеджерам о новой заявке из контактной формы.
        """
        can_send, reason = self.can_send_telegram(settings=settings, identifier=f"contact #{contact.id}")
        if not can_send:
            return False, reason

        escaped_name = html.escape(contact.name)
        escaped_email = html.escape(contact.email)
        escaped_phone = html.escape(contact.phone or "не указан")
        escaped_message = html.escape(contact.message or "—")

        text = (
            f"📩 <b>Новая контактная заявка:</b> <code>#{contact.id}</code>\n"
            f"👤 <b>Клиент:</b> {escaped_name}\n"
            f"📧 <b>Email:</b> {escaped_email}\n"
            f"📞 <b>Телефон:</b> {escaped_phone}\n"
            f"💬 <b>Сообщение:</b>\n{escaped_message}\n"
        )

        try:
            await self.telegram_sender.send_message(
                chat_id=settings.telegram_chat_id,
                text=text,
                parse_mode="HTML",
            )
            logger.info("Telegram notification sent for contact #%s to chat %s", contact.id, settings.telegram_chat_id)
            return True, None
        except TelegramSenderException as e:
            logger.error("Failed to send Telegram notification for contact #%s: %s", contact.id, e.message)
            return False, e.message
        except Exception as e:
            logger.error("Unexpected error sending Telegram message for contact #%s: %s", contact.id, e, exc_info=True)
            return False, str(e)

    async def send_contact_manager_email(
        self,
        contact: ContactRequestResponseDTO,
        settings: SettingsResponseDTO,
    ) -> bool:
        """
        Отправляет уведомление на почту менеджера о новой контактной заявке.
        """
        to_email = settings.manager_notification_email or settings.contact_email
        if not to_email and hasattr(self.config, "admin"):
            to_email = getattr(self.config.admin, "email", None)

        if not self.can_send_manager_email(
            settings=settings,
            manager_email=to_email,
            identifier=f"contact #{contact.id}",
        ):
            return False

        subject = sanitize_email_subject(f"Новая контактная заявка #{contact.id} — {contact.name}")
        body = (
            f"Поступила новая заявка через форму обратной связи #{contact.id}\n\n"
            f"Клиент: {contact.name}\n"
            f"Email: {contact.email}\n"
            f"Телефон: {contact.phone or 'не указан'}\n\n"
            f"Сообщение:\n{contact.message or '—'}\n"
        )

        try:
            await self.email_sender.send_email(
                to_email=to_email,
                subject=subject,
                body=body,
            )
            logger.info("Manager contact email sent to %s for contact #%s", to_email, contact.id)
            return True
        except EmailSenderException as e:
            logger.error("Failed to send manager contact email for #%s: %s", contact.id, e.message)
            return False
        except Exception as e:
            logger.error("Unexpected error sending manager contact email for #%s: %s", contact.id, e, exc_info=True)
            return False

    async def send_contact_customer_email(
        self,
        contact: ContactRequestResponseDTO,
        settings: SettingsResponseDTO,
    ) -> bool:
        """
        Отправляет клиенту подтверждение получения его контактного обращения.
        """
        if not self.can_send_customer_email(
            settings=settings,
            recipient_email=contact.email,
            identifier=f"contact #{contact.id}",
        ):
            return False

        contact_locale = getattr(contact, "locale", None)
        lang = self._normalize_locale(contact_locale, default="ru") if contact_locale else "ru"
        company_name = settings.company_name or "Rope Shop"

        subject = sanitize_email_subject(
            self._email_text(
                lang,
                "contact_email.subject",
                contact_id=contact.id,
                company_name=company_name,
            )
        )
        safe_name = " ".join(contact.name.split())[:100]
        lines = [
            self._email_text(lang, "contact_email.greeting", name=safe_name),
            self._email_text(lang, "contact_email.intro", company_name=company_name),
            self._email_text(lang, "contact_email.registered", contact_id=contact.id),
            self._email_text(lang, "contact_email.footer"),
        ]
        if settings.contact_phone:
            lines.append(self._email_text(lang, "contact_email.phone", phone=settings.contact_phone))
        if settings.contact_email:
            lines.append(self._email_text(lang, "contact_email.email", email=settings.contact_email))

        body = "\n".join(lines)

        try:
            await self.email_sender.send_email(
                to_email=contact.email,
                subject=subject,
                body=body,
            )
            logger.info("Customer confirmation email sent to %s for contact #%s", contact.email, contact.id)
            return True
        except EmailSenderException as e:
            logger.error("Failed to send customer confirmation email for #%s: %s", contact.id, e.message)
            return False
        except Exception as e:
            logger.error("Unexpected error sending customer confirmation email for #%s: %s", contact.id, e, exc_info=True)
            return False

    async def send_test_telegram(
        self,
        chat_id: Optional[str] = None,
    ) -> TestNotificationResponseDTO:
        """
        Отправляет тестовое сообщение в Telegram, используя данные из настроек сайта.
        Возвращает результат отправки и диагностическое сообщение для пользователя.
        """
        try:
            settings = await self.get_settings()
        except Exception as e:
            logger.error("Failed to load site settings for Telegram test: %s", e)
            return TestNotificationResponseDTO(
                success=False,
                message=f"Не удалось загрузить настройки сайта: {e}",
                target=None,
            )

        target_chat_id = (chat_id or settings.telegram_chat_id or "").strip()
        if not target_chat_id:
            msg = "В настройках сайта не указан 'telegram_chat_id'."
            logger.warning("Telegram test failed: %s", msg)
            return TestNotificationResponseDTO(
                success=False,
                message=msg,
                target=None,
            )

        if not self.config.telegram.is_configured:
            msg = "В конфигурации окружения (.env) не настроен 'TELEGRAM_BOT_TOKEN'."
            logger.warning("Telegram test failed: %s", msg)
            return TestNotificationResponseDTO(
                success=False,
                message=msg,
                target=target_chat_id,
            )

        company_name = settings.company_name or "Rope Shop"
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        status_note = ""
        if not settings.telegram_notifications_enabled:
            status_note = "\n<i>(Примечание: в настройках сайта Telegram-уведомления сейчас выключены)</i>\n"

        text = (
            f"🧪 <b>Тестовое уведомление</b>\n\n"
            f"Интернет-магазин: <b>{html.escape(company_name)}</b>\n"
            f"Тестовая отправка в Telegram выполнена успешно! Чат и бот настроены корректно.{status_note}\n"
            f"⏱ <i>Время отправки: {now_str}</i>"
        )

        try:
            await self.telegram_sender.send_message(
                chat_id=target_chat_id,
                text=text,
                parse_mode="HTML",
            )
            msg = f"Тестовое сообщение в Telegram успешно отправлено в чат {target_chat_id}."
            logger.info(msg)
            return TestNotificationResponseDTO(
                success=True,
                message=msg,
                target=target_chat_id,
            )
        except TelegramSenderException as e:
            from src.modules.senders.telegram_service import redact_telegram_secret
            safe_detail = redact_telegram_secret(e.message, self.config.telegram.bot_token or "")
            err_msg = f"Ошибка отправки в Telegram: {safe_detail}"
            logger.error(err_msg)
            return TestNotificationResponseDTO(
                success=False,
                message=err_msg,
                target=target_chat_id,
            )
        except Exception as e:
            logger.error("Unexpected error while sending Telegram test notification: %s", type(e).__name__)
            err_msg = "Непредвиденная ошибка при отправке в Telegram."
            return TestNotificationResponseDTO(
                success=False,
                message=err_msg,
                target=target_chat_id,
            )

    async def send_test_email(
        self,
        to_email: Optional[str] = None,
    ) -> TestNotificationResponseDTO:
        """
        Отправляет тестовое email-сообщение, используя данные из настроек сайта.
        Возвращает результат отправки и диагностическое сообщение для пользователя.
        """
        try:
            settings = await self.get_settings()
        except Exception as e:
            logger.error("Failed to load site settings for Email test: %s", type(e).__name__)
            return TestNotificationResponseDTO(
                success=False,
                message="Не удалось загрузить настройки сайта.",
                target=None,
            )

        target_email = to_email or settings.manager_notification_email or settings.contact_email
        if not target_email and hasattr(self.config, "admin"):
            target_email = getattr(self.config.admin, "email", None)

        target_email = (target_email or "").strip()
        if not target_email:
            msg = "В настройках сайта не указан email для уведомлений (manager_notification_email или contact_email)."
            logger.warning("Email test failed: %s", msg)
            return TestNotificationResponseDTO(
                success=False,
                message=msg,
                target=None,
            )

        if not self.config.email.is_configured:
            msg = "В конфигурации окружения (.env) не настроены параметры SMTP сервера."
            logger.warning("Email test failed: %s", msg)
            return TestNotificationResponseDTO(
                success=False,
                message=msg,
                target=target_email,
            )

        company_name = settings.company_name or "Rope Shop"
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        status_note = ""
        if not settings.email_notifications_enabled and not settings.manager_email_notifications_enabled:
            status_note = "\n(Примечание: в настройках сайта email-уведомления сейчас выключены)\n"

        subject = sanitize_email_subject(f"Тестовое уведомление — {company_name}")
        body = (
            f"Здравствуйте!\n\n"
            f"Это тестовое email-сообщение от интернет-магазина {company_name}.\n"
            f"Почтовый сервер настроен и работает корректно!{status_note}\n\n"
            f"Время отправки: {now_str}\n"
        )

        try:
            await self.email_sender.send_email(
                to_email=target_email,
                subject=subject,
                body=body,
            )
            msg = f"Тестовое email-сообщение успешно отправлено на {target_email}."
            logger.info(msg)
            return TestNotificationResponseDTO(
                success=True,
                message=msg,
                target=target_email,
            )
        except EmailSenderException as e:
            err_msg = f"Ошибка отправки email: {e.message}"
            logger.error(err_msg)
            return TestNotificationResponseDTO(
                success=False,
                message=err_msg,
                target=target_email,
            )
        except Exception as e:
            logger.error("Unexpected error while sending test email: %s", type(e).__name__)
            err_msg = "Непредвиденная ошибка при отправке email."
            return TestNotificationResponseDTO(
                success=False,
                message=err_msg,
                target=target_email,
            )
