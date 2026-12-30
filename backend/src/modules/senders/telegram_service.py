import logging
import re
from typing import List, Union

import httpx

from src.core.config.config import Config
from src.modules.senders.exception import (
    TelegramAPIError,
    TelegramChatNotFoundError,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramNotConfiguredError,
    TelegramRateLimitError,
    TelegramSenderException,
)

logger = logging.getLogger(__name__)
# Prevent httpx/httpcore INFO logs from recording full Bot API URLs containing TELEGRAM_BOT_TOKEN.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

_BOT_TOKEN_URL_RE = re.compile(r"/bot[^/\s]+/")
_HTML_TOKEN_RE = re.compile(r"(<[^>]+>|&(?:#\d+|#x[0-9a-fA-F]+|[a-zA-Z]+);|[^<&]+|[<&])")
_TAG_NAME_RE = re.compile(r"^<\s*(/?)\s*([a-zA-Z0-9]+)")


def redact_telegram_secret(text: str, token: str = "") -> str:
    redacted = str(text)
    if token:
        redacted = redacted.replace(token, "[REDACTED]")
    return _BOT_TOKEN_URL_RE.sub("/bot[REDACTED]/", redacted)


def truncate_telegram_html(text: str, limit: int = 4000) -> str:
    """Truncates Telegram HTML without splitting tags/entities and closes open tags."""
    if len(text) <= limit:
        return text

    suffix = "..."
    parts: List[str] = []
    open_tags: List[str] = []
    cur_len = 0
    budget = max(0, limit - len(suffix) - 64)

    for match in _HTML_TOKEN_RE.finditer(text):
        token = match.group(0)
        if cur_len + len(token) > budget:
            if not token.startswith("<") and not token.startswith("&"):
                remaining = budget - cur_len
                if remaining > 0:
                    parts.append(token[:remaining])
            break
        parts.append(token)
        cur_len += len(token)
        if token.startswith("<"):
            tag_match = _TAG_NAME_RE.match(token)
            if tag_match and not token.rstrip().endswith("/>"):
                is_close, name = tag_match.group(1), tag_match.group(2).lower()
                if is_close:
                    if name in open_tags:
                        while open_tags:
                            popped = open_tags.pop()
                            if popped == name:
                                break
                else:
                    open_tags.append(name)

    closing = "".join(f"</{tag}>" for tag in reversed(open_tags))
    result = "".join(parts) + suffix + closing
    return result if len(result) <= limit else result[:limit]


class TelegramSenderService:
    """
    Низкоуровневый сервис отправки сообщений в Telegram через Bot API.
    Не зависит от базы данных и ORM-моделей.
    """

    def __init__(self, config: Config, timeout: float = 10.0):
        self.config = config
        self.timeout = timeout

    def _validate_configuration(self) -> None:
        if not self.config.telegram.is_configured:
            raise TelegramNotConfiguredError("TELEGRAM_BOT_TOKEN is not configured in environment")

    async def send_message(
        self,
        chat_id: Union[str, int],
        text: str,
        parse_mode: str = "HTML",
    ) -> bool:
        """
        Отправляет текстовое сообщение в указанный Telegram-чат.
        """
        self._validate_configuration()

        str_chat_id = str(chat_id).strip()
        if not str_chat_id:
            raise TelegramSenderException("Telegram chat_id cannot be empty")

        bot_token = self.config.telegram.bot_token
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        trimmed_text = (
            truncate_telegram_html(text, 4000)
            if parse_mode.upper() == "HTML"
            else (text if len(text) <= 4000 else text[:3990] + "...")
        )
        payload = {
            "chat_id": str_chat_id,
            "text": trimmed_text,
            "parse_mode": parse_mode,
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, json=payload)
        except httpx.TimeoutException:
            err_msg = f"Telegram API timeout after {self.timeout}s while sending to chat '{str_chat_id}'"
            logger.error(err_msg)
            raise TelegramNetworkError(err_msg) from None
        except httpx.ConnectError:
            err_msg = f"Telegram API connection failed for chat '{str_chat_id}': unable to reach api.telegram.org"
            logger.error(err_msg)
            raise TelegramNetworkError(err_msg) from None
        except httpx.HTTPError as e:
            safe_err = redact_telegram_secret(type(e).__name__, bot_token)
            err_msg = f"Telegram HTTP network transport error for chat '{str_chat_id}': {safe_err}"
            logger.error(err_msg)
            raise TelegramNetworkError(err_msg) from None
        except Exception as e:
            safe_err = redact_telegram_secret(type(e).__name__, bot_token)
            err_msg = f"Unexpected error while sending Telegram message to '{str_chat_id}': {safe_err}"
            logger.error(err_msg)
            raise TelegramSenderException(err_msg) from None

        if response.status_code == 200:
            logger.info("Telegram message successfully sent to chat %s", str_chat_id)
            return True

        # Разбор ошибки Telegram Bot API
        try:
            err_json = response.json()
            err_code = err_json.get("error_code", response.status_code)
            err_desc = redact_telegram_secret(str(err_json.get("description", response.text)), bot_token)
        except Exception:
            err_code = response.status_code
            err_desc = redact_telegram_secret(response.text, bot_token)

        err_desc_lower = str(err_desc).lower()
        if err_code == 400 and "chat not found" in err_desc_lower:
            diag = f"Telegram chat '{str_chat_id}' was not found. Check site settings or start the bot."
            logger.error(diag)
            raise TelegramChatNotFoundError(diag)
        elif err_code == 401:
            diag = "Telegram Unauthorized (401): TELEGRAM_BOT_TOKEN is invalid or revoked. Check .env."
            logger.error(diag)
            raise TelegramAPIError(diag)
        elif err_code == 403:
            diag = f"Telegram Forbidden (403): Bot lacks permission to send to '{str_chat_id}' ({err_desc})"
            logger.error(diag)
            raise TelegramForbiddenError(diag)
        elif err_code == 429:
            diag = f"Telegram Too Many Requests (429): Rate limit exceeded ({err_desc})"
            logger.error(diag)
            raise TelegramRateLimitError(diag)
        else:
            diag = f"Telegram API error ({err_code}): {err_desc}"
            logger.error(diag)
            raise TelegramAPIError(diag)
