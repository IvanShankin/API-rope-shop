import html
from pathlib import Path
from typing import Tuple

from src.core.i18n import DEFAULT_LANGUAGE, get_text, normalize_language

EMAILS_DOMAIN = "emails"


def resolve_reset_language(preferred_language: str | None, requested_language: str | None = None) -> str:
    # Prefer the user's saved account language over attacker-controlled request input.
    for candidate in (preferred_language, requested_language):
        if candidate and str(candidate).strip():
            resolved = normalize_language(candidate, default="__invalid__")
            if resolved != "__invalid__":
                return resolved
    return DEFAULT_LANGUAGE


def render_password_reset_email(
    company_name: str,
    reset_url: str,
    expires_minutes: int,
    lang: str = DEFAULT_LANGUAGE,
    localedir: Path | str | None = None,
) -> Tuple[str, str, str]:
    """Возвращает (subject, plain_body, html_body) для письма сброса пароля."""
    resolved_lang = normalize_language(lang)

    subject = get_text(
        resolved_lang,
        EMAILS_DOMAIN,
        "password_reset.subject",
        localedir=localedir,
        company=company_name,
    )
    text_body = get_text(
        resolved_lang,
        EMAILS_DOMAIN,
        "password_reset.text_body",
        localedir=localedir,
        reset_url=reset_url,
        minutes=expires_minutes,
    )
    greeting = get_text(resolved_lang, EMAILS_DOMAIN, "password_reset.greeting", localedir=localedir)
    intro = get_text(
        resolved_lang,
        EMAILS_DOMAIN,
        "password_reset.intro",
        localedir=localedir,
        minutes=expires_minutes,
    )
    cta_label = get_text(resolved_lang, EMAILS_DOMAIN, "password_reset.cta_label", localedir=localedir)
    footer = get_text(resolved_lang, EMAILS_DOMAIN, "password_reset.footer", localedir=localedir)

    safe_url = html.escape(reset_url, quote=True)
    safe_company = html.escape(company_name)
    html_body = (
        "<!doctype html><html><body style=\"font-family:Arial,sans-serif;color:#1f2937;\">"
        f"<p>{html.escape(greeting)}</p>"
        f"<p>{html.escape(intro)}</p>"
        f"<p><a href=\"{safe_url}\" style=\"display:inline-block;padding:10px 18px;"
        "background:#0f4c81;color:#ffffff;text-decoration:none;border-radius:6px;\">"
        f"{html.escape(cta_label)}</a></p>"
        f"<p style=\"font-size:13px;color:#4b5563;word-break:break-all;\">{safe_url}</p>"
        f"<p style=\"font-size:13px;color:#6b7280;\">{html.escape(footer)}</p>"
        f"<p style=\"font-size:12px;color:#9ca3af;\">{safe_company}</p>"
        "</body></html>"
    )
    return subject, text_body, html_body
