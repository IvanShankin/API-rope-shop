import enum
import logging
import re
from functools import lru_cache
from gettext import GNUTranslations, NullTranslations, translation
from pathlib import Path
from typing import Any, Tuple

logger = logging.getLogger(__name__)

SUPPORTED_LANGUAGES: Tuple[str, ...] = ("de", "en", "ru", "cs", "fr")
DEFAULT_LANGUAGE: str = "de"
DEFAULT_LOCALES_DIR: Path = Path(__file__).resolve().parents[1] / "locales"

_LOCALE_ALIASES: dict[str, str] = {
    "de": "de",
    "ger": "de",
    "en": "en",
    "eng": "en",
    "ru": "ru",
    "rus": "ru",
    "cs": "cs",
    "ces": "cs",
    "fr": "fr",
    "fra": "fr",
    "fre": "fr",
}

_DOMAIN_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")


def normalize_language(
    language: str | enum.Enum | None,
    default: str = DEFAULT_LANGUAGE,
) -> str:
    """
    Приводит код языка (2-буквенный, 3-буквенный ISO из Language enum или тег вида 'de-DE')
    к значению из SUPPORTED_LANGUAGES. При неизвестном значении возвращает default.
    """
    fallback = _LOCALE_ALIASES.get(default.strip().lower(), DEFAULT_LANGUAGE)
    if language is None:
        return fallback

    raw = language.value if isinstance(language, enum.Enum) else language
    if not isinstance(raw, str):
        return fallback

    cleaned = raw.strip().lower()
    if not cleaned:
        return fallback

    # Обрабатываем теги вроде "de-DE" или "en_GB"
    base_code = re.split(r"[-_]", cleaned, maxsplit=1)[0]
    return _LOCALE_ALIASES.get(base_code, fallback)


def _validate_domain(domain: str) -> str:
    cleaned = domain.strip()
    if not _DOMAIN_RE.fullmatch(cleaned):
        raise ValueError(f"Invalid i18n domain name: {domain!r}")
    return cleaned


def _load_catalog(
    domain: str,
    localedir: Path,
    language: str,
) -> GNUTranslations | None:
    try:
        catalog = translation(
            domain=domain,
            localedir=str(localedir),
            languages=[language],
            fallback=False,
        )
        return catalog if isinstance(catalog, GNUTranslations) else None
    except OSError:
        return None


def _build_translation(
    domain: str,
    localedir: Path,
    language: str,
) -> NullTranslations:
    """
    Загружает перевод для language и при необходимости подключает fallback на DEFAULT_LANGUAGE.
    В отличие от gettext.translation(languages=[lang, default]), это обеспечивает
    fallback по отдельным ключам, а не только при отсутствии всего .mo-файла.
    """
    primary = _load_catalog(domain=domain, localedir=localedir, language=language)
    default_catalog = (
        _load_catalog(domain=domain, localedir=localedir, language=DEFAULT_LANGUAGE)
        if language != DEFAULT_LANGUAGE
        else None
    )

    if primary is not None:
        if default_catalog is not None:
            primary.add_fallback(default_catalog)
        return primary

    if default_catalog is not None:
        logger.debug(
            "Missing gettext catalog for domain='%s', language='%s' in '%s'; falling back to '%s'.",
            domain,
            language,
            localedir,
            DEFAULT_LANGUAGE,
        )
        return default_catalog

    logger.debug(
        "No gettext catalog found for domain='%s', language='%s' in '%s'; using NullTranslations.",
        domain,
        language,
        localedir,
    )
    return NullTranslations()


def _format_message(template: str, fallback_template: str, kwargs: dict[str, Any]) -> str:
    if not kwargs:
        return template
    try:
        return template.format(**kwargs)
    except (KeyError, ValueError, IndexError) as exc:
        logger.error("Failed to format i18n message %r with keys %s: %s", template, list(kwargs.keys()), exc)
        if fallback_template != template:
            try:
                return fallback_template.format(**kwargs)
            except (KeyError, ValueError, IndexError):
                pass
        return template


class I18n:
    """Обёртка над gettext с безопасным fallback и форматированием подстановок."""

    def __init__(
        self,
        language: str | enum.Enum | None,
        domain: str,
        localedir: Path | str | None = None,
    ) -> None:
        self.language: str = normalize_language(language)
        self.domain: str = _validate_domain(domain)
        self.localedir: Path = Path(localedir) if localedir is not None else DEFAULT_LOCALES_DIR
        self.trans: NullTranslations = _build_translation(
            domain=self.domain,
            localedir=self.localedir,
            language=self.language,
        )

    def gettext(self, message: str, **kwargs: Any) -> str:
        """
        Возвращает перевод строки.
        Внимание: при вставке пользовательских значений в HTML экранируйте их через html.escape().
        """
        translated = self.trans.gettext(message)
        return _format_message(translated, message, kwargs)

    def ngettext(self, msgid1: str, msgid2: str, n: int, **kwargs: Any) -> str:
        """Возвращает перевод строки с учётом множественной формы для числа n."""
        translated = self.trans.ngettext(msgid1, msgid2, n)
        fallback_template = msgid1 if n == 1 else msgid2
        return _format_message(translated, fallback_template, kwargs)


@lru_cache(maxsize=64)
def _get_i18n_cached(language: str, domain: str, localedir_str: str) -> I18n:
    return I18n(language=language, domain=domain, localedir=localedir_str)


def get_i18n(
    language: str | enum.Enum | None,
    domain: str,
    localedir: Path | str | None = None,
) -> I18n:
    """
    Возвращает кэшированный экземпляр I18n.
    Язык нормализуется и ограничивается SUPPORTED_LANGUAGES до обращения к кэшу,
    а domain валидируется от path traversal и разрастания кэша.
    """
    normalized_lang = normalize_language(language)
    validated_domain = _validate_domain(domain)
    resolved_dir = str((Path(localedir) if localedir is not None else DEFAULT_LOCALES_DIR).resolve())
    return _get_i18n_cached(normalized_lang, validated_domain, resolved_dir)


def clear_i18n_cache() -> None:
    """Очищает кэш загруженных каталогов (удобно для тестов и перезагрузки переводов)."""
    _get_i18n_cached.cache_clear()


def get_text(
    language: str | enum.Enum | None,
    domain: str,
    key: str,
    localedir: Path | str | None = None,
    **kwargs: Any,
) -> str:
    return get_i18n(language=language, domain=domain, localedir=localedir).gettext(key, **kwargs)


def n_get_text(
    language: str | enum.Enum | None,
    domain: str,
    msgid1: str,
    msgid2: str,
    n: int,
    localedir: Path | str | None = None,
    **kwargs: Any,
) -> str:
    return get_i18n(language=language, domain=domain, localedir=localedir).ngettext(
        msgid1=msgid1,
        msgid2=msgid2,
        n=n,
        **kwargs,
    )
