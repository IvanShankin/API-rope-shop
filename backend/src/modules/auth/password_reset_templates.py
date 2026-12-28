import html
from typing import Tuple

_SUPPORTED_LANGS = ("de", "en", "ru", "cs", "fr")

_TEMPLATES = {
    "de": (
        "Passwort zurücksetzen — {company}",
        "Hallo,\n\n"
        "Sie haben das Zurücksetzen Ihres Passworts angefordert.\n"
        "Öffnen Sie diesen Link, um ein neues Passwort festzulegen (gültig für {minutes} Minuten):\n"
        "{reset_url}\n\n"
        "Wenn Sie dies nicht angefordert haben, ignorieren Sie diese E-Mail bitte.\n",
        "Hallo,",
        "Sie haben das Zurücksetzen Ihres Passworts angefordert. Der Link ist {minutes} Minuten gültig.",
        "Neues Passwort festlegen",
        "Wenn Sie dies nicht angefordert haben, ignorieren Sie diese E-Mail bitte.",
    ),
    "en": (
        "Reset your password — {company}",
        "Hello,\n\n"
        "You requested a password reset for your account.\n"
        "Open this link to set a new password (valid for {minutes} minutes):\n"
        "{reset_url}\n\n"
        "If you did not request this, please ignore this email.\n",
        "Hello,",
        "You requested a password reset for your account. This link is valid for {minutes} minutes.",
        "Set new password",
        "If you did not request this, please ignore this email.",
    ),
    "ru": (
        "Сброс пароля — {company}",
        "Здравствуйте!\n\n"
        "Вы запросили сброс пароля для вашего аккаунта.\n"
        "Перейдите по ссылке, чтобы задать новый пароль (ссылка действительна {minutes} минут):\n"
        "{reset_url}\n\n"
        "Если вы не запрашивали сброс пароля, просто проигнорируйте это письмо.\n",
        "Здравствуйте!",
        "Вы запросили сброс пароля для вашего аккаунта. Ссылка действительна {minutes} минут.",
        "Задать новый пароль",
        "Если вы не запрашивали сброс пароля, просто проигнорируйте это письмо.",
    ),
    "cs": (
        "Obnovení hesla — {company}",
        "Dobrý den,\n\n"
        "požádali jste o obnovení hesla ke svému účtu.\n"
        "Otevřete tento odkaz pro nastavení nového hesla (platný {minutes} minut):\n"
        "{reset_url}\n\n"
        "Pokud jste o obnovení nepožádali, tento e-mail prosím ignorujte.\n",
        "Dobrý den,",
        "Požádali jste o obnovení hesla ke svému účtu. Odkaz je platný {minutes} minut.",
        "Nastavit nové heslo",
        "Pokud jste o obnovení nepožádali, tento e-mail prosím ignorujte.",
    ),
    "fr": (
        "Réinitialisation du mot de passe — {company}",
        "Bonjour,\n\n"
        "Vous avez demandé la réinitialisation de votre mot de passe.\n"
        "Ouvrez ce lien pour définir un nouveau mot de passe (valable {minutes} minutes) :\n"
        "{reset_url}\n\n"
        "Si vous n'êtes pas à l'origine de cette demande, veuillez ignorer cet e-mail.\n",
        "Bonjour,",
        "Vous avez demandé la réinitialisation de votre mot de passe. Ce lien est valable {minutes} minutes.",
        "Définir un nouveau mot de passe",
        "Si vous n'êtes pas à l'origine de cette demande, veuillez ignorer cet e-mail.",
    ),
}


def resolve_reset_language(preferred_language: str | None, requested_language: str | None = None) -> str:
    for candidate in (requested_language, preferred_language):
        if candidate:
            code = candidate.strip().lower()[:2]
            if code in _SUPPORTED_LANGS:
                return code
    return "de"


def render_password_reset_email(
    company_name: str,
    reset_url: str,
    expires_minutes: int,
    lang: str = "de",
) -> Tuple[str, str, str]:
    """Возвращает (subject, plain_body, html_body) для письма сброса пароля."""
    resolved_lang = resolve_reset_language(lang)
    subject_tpl, text_tpl, greeting, intro_tpl, cta_label, footer = _TEMPLATES[resolved_lang]

    subject = subject_tpl.format(company=company_name)
    text_body = text_tpl.format(reset_url=reset_url, minutes=expires_minutes)
    intro = intro_tpl.format(minutes=expires_minutes)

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
