import struct
from pathlib import Path

import pytest

from src.core.config import create_config
from src.core.i18n import (
    DEFAULT_LANGUAGE,
    SUPPORTED_LANGUAGES,
    clear_i18n_cache,
    get_i18n,
    get_text,
    n_get_text,
    normalize_language,
)
from src.modules.base.database_model import Language


def _write_mo_file(path: Path, messages: dict[bytes, bytes]) -> None:
    """Собирает минимальный валидный бинарный GNU gettext .mo-файл без внешних утилит."""
    items = sorted(messages.items(), key=lambda kv: kv[0])
    ids = b""
    strs = b""
    offsets: list[tuple[int, int, int, int]] = []
    for k, v in items:
        offsets.append((len(k), len(ids), len(v), len(strs)))
        ids += k + b"\x00"
        strs += v + b"\x00"

    keystart = 7 * 4 + 16 * len(items)
    valuestart = keystart + len(ids)

    koffsets: list[int] = []
    voffsets: list[int] = []
    for klen, koff, vlen, voff in offsets:
        koffsets += [klen, keystart + koff]
        voffsets += [vlen, valuestart + voff]

    header = struct.pack(
        "Iiiiiii",
        0x950412DE,  # little-endian magic
        0,           # version
        len(items),  # number of entries
        7 * 4,       # offset of original strings table
        7 * 4 + len(items) * 8,  # offset of translated strings table
        0,           # hash table size
        0,           # hash table offset
    )
    table = struct.pack(f"{len(koffsets) + len(voffsets)}i", *(koffsets + voffsets))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + table + ids + strs)


@pytest.fixture(autouse=True)
def _reset_cache():
    clear_i18n_cache()
    yield
    clear_i18n_cache()


def test_normalize_language_supports_aliases_enums_and_tags():
    assert normalize_language("de") == "de"
    assert normalize_language("ger") == "de"
    assert normalize_language("DE-DE") == "de"
    assert normalize_language("en_GB") == "en"
    assert normalize_language("rus") == "ru"
    assert normalize_language("ces") == "cs"
    assert normalize_language("fra") == "fr"
    assert normalize_language("fre") == "fr"
    assert normalize_language(Language.RUS) == "ru"
    assert normalize_language(Language.GER) == "de"
    assert normalize_language("unknown-lang") == DEFAULT_LANGUAGE
    assert normalize_language(None) == DEFAULT_LANGUAGE
    assert normalize_language("   ") == DEFAULT_LANGUAGE


def test_domain_validation_blocks_path_traversal():
    for bad_domain in ("", "../secrets", "emails/reset", "bad domain", "a" * 65):
        with pytest.raises(ValueError):
            get_i18n("de", bad_domain)


def test_missing_catalog_falls_back_gracefully_without_crashing(tmp_path: Path):
    text = get_text("fr", "emails", "Order {number}", localedir=tmp_path, number="RPL-1")
    assert text == "Order RPL-1"

    plural = n_get_text(
        "ru",
        "emails",
        "{count} item",
        "{count} items",
        3,
        localedir=tmp_path,
        count=3,
    )
    assert plural == "3 items"


def test_cache_key_bounded_by_normalized_language(tmp_path: Path):
    first = get_i18n("de", "emails", localedir=tmp_path)
    second = get_i18n("nonexistent-language-1", "emails", localedir=tmp_path)
    third = get_i18n("ger", "emails", localedir=tmp_path)
    assert first is second is third
    assert first.language == "de"
    assert set(SUPPORTED_LANGUAGES) == {"de", "en", "ru", "cs", "fr"}


def test_key_level_fallback_to_default_language_and_russian_plurals(tmp_path: Path):
    de_header = b"Content-Type: text/plain; charset=UTF-8\nPlural-Forms: nplurals=2; plural=(n != 1);\n"
    ru_header = (
        b"Content-Type: text/plain; charset=UTF-8\n"
        b"Plural-Forms: nplurals=3; plural=(n%10==1 && n%100!=11 ? 0 : "
        b"n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);\n"
    )

    _write_mo_file(
        tmp_path / "de" / "LC_MESSAGES" / "emails.mo",
        {
            b"": de_header,
            b"order.greeting": "Hallo, {name}!".encode("utf-8"),
            b"order.only_de": "Versand per DHL".encode("utf-8"),
        },
    )
    _write_mo_file(
        tmp_path / "ru" / "LC_MESSAGES" / "emails.mo",
        {
            b"": ru_header,
            b"order.greeting": "Здравствуйте, {name}!".encode("utf-8"),
            b"{count} item\x00{count} items": "\x00".join(
                ["{count} позиция", "{count} позиции", "{count} позиций"]
            ).encode("utf-8"),
        },
    )

    assert get_text(Language.RUS, "emails", "order.greeting", localedir=tmp_path, name="Иван") == "Здравствуйте, Иван!"
    # Ключа нет в ru.mo -> должен сработать fallback на de.mo
    assert get_text("ru", "emails", "order.only_de", localedir=tmp_path) == "Versand per DHL"

    # Проверка русских склонений (3 формы)
    assert n_get_text("ru", "emails", "{count} item", "{count} items", 1, localedir=tmp_path, count=1) == "1 позиция"
    assert n_get_text("ru", "emails", "{count} item", "{count} items", 2, localedir=tmp_path, count=2) == "2 позиции"
    assert n_get_text("ru", "emails", "{count} item", "{count} items", 5, localedir=tmp_path, count=5) == "5 позиций"
    assert n_get_text("ru", "emails", "{count} item", "{count} items", 11, localedir=tmp_path, count=11) == "11 позиций"
    assert n_get_text("ru", "emails", "{count} item", "{count} items", 21, localedir=tmp_path, count=21) == "21 позиция"


def test_broken_placeholder_in_translation_falls_back_safely(tmp_path: Path):
    de_header = b"Content-Type: text/plain; charset=UTF-8\n"
    _write_mo_file(
        tmp_path / "de" / "LC_MESSAGES" / "emails.mo",
        {
            b"": de_header,
            b"Hello {name}": "Hallo {wrong_placeholder}".encode("utf-8"),
        },
    )
    assert get_text("de", "emails", "Hello {name}", localedir=tmp_path, name="Anna") == "Hello Anna"


def test_paths_config_exposes_backend_locales_dir():
    import shutil
    import uuid

    expected_locales_dir = (Path(__file__).resolve().parents[2] / "locales").resolve()
    config = create_config(postscript_for_paths=f"_tests_i18n_{uuid.uuid4().hex}")
    try:
        assert config.paths.locales_dir.name == "locales"
        assert config.paths.locales_dir.resolve() == expected_locales_dir
        assert config.paths.locales_dir.exists()
    finally:
        shutil.rmtree(config.paths.media, ignore_errors=True)


def test_real_backend_locales_have_all_email_keys():
    from src.tools.compile_locales import parse_po_file

    locales_dir = Path(__file__).resolve().parents[2] / "locales"
    expected_keys: set[bytes] | None = None

    for lang in SUPPORTED_LANGUAGES:
        po_path = locales_dir / lang / "LC_MESSAGES" / "emails.po"
        mo_path = locales_dir / lang / "LC_MESSAGES" / "emails.mo"
        assert po_path.exists(), f"Missing {po_path}"
        assert mo_path.exists(), f"Missing {mo_path}"

        entries = parse_po_file(po_path)
        keys = {k for k in entries if k != b""}
        if expected_keys is None:
            expected_keys = keys
        else:
            assert keys == expected_keys, f"Key mismatch in {lang}"

        # Проверяем, что реальный .mo загружается и не возвращает сырой ключ
        assert get_text(lang, "emails", "password_reset.subject", localedir=locales_dir, company="RPL") != "password_reset.subject"
        assert get_text(lang, "emails", "quote_email.subject", localedir=locales_dir, request_number="1", company_name="RPL") != "quote_email.subject"
        assert get_text(lang, "emails", "contact_email.subject", localedir=locales_dir, contact_id=1, company_name="RPL") != "contact_email.subject"
