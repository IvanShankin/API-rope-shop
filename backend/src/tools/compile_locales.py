"""
Компилятор gettext .po -> .mo на стандартной библиотеке Python (без Babel/msgfmt).

Запуск из директории backend/:
    python -m src.tools.compile_locales
"""

from __future__ import annotations

import ast
import logging
import struct
from pathlib import Path
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

DEFAULT_LOCALES_DIR: Path = Path(__file__).resolve().parents[2] / "locales"


def _unquote_po_string(raw: str) -> str:
    value = raw.strip()
    if not (value.startswith('"') and value.endswith('"')):
        raise ValueError(f"Expected quoted PO string, got: {raw!r}")
    return ast.literal_eval(value)


def parse_po_file(po_path: Path) -> Dict[bytes, bytes]:
    """Парсит UTF-8 .po файл (включая многострочные строки и plural-формы)."""
    entries: Dict[bytes, bytes] = {}
    msgid: Optional[str] = None
    msgid_plural: Optional[str] = None
    msgstr: Optional[str] = None
    msgstr_plural: Dict[int, str] = {}
    current_field: Optional[str] = None
    current_plural_idx: Optional[int] = None

    def flush() -> None:
        nonlocal msgid, msgid_plural, msgstr, msgstr_plural, current_field, current_plural_idx
        if msgid is None:
            return
        if msgid_plural is not None:
            key = msgid.encode("utf-8") + b"\x00" + msgid_plural.encode("utf-8")
            values = [msgstr_plural[i].encode("utf-8") for i in sorted(msgstr_plural)]
            if values:
                entries[key] = b"\x00".join(values)
        elif msgstr is not None:
            if msgid == "" or msgstr != "":
                entries[msgid.encode("utf-8")] = msgstr.encode("utf-8")
        msgid = None
        msgid_plural = None
        msgstr = None
        msgstr_plural = {}
        current_field = None
        current_plural_idx = None

    for line_no, raw_line in enumerate(po_path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line:
            flush()
            continue
        if line.startswith("#"):
            continue
        if line.startswith("msgid_plural "):
            msgid_plural = _unquote_po_string(line[len("msgid_plural "):])
            current_field = "msgid_plural"
            current_plural_idx = None
        elif line.startswith("msgid "):
            flush()
            msgid = _unquote_po_string(line[len("msgid "):])
            current_field = "msgid"
            current_plural_idx = None
        elif line.startswith("msgstr["):
            end_bracket = line.index("]")
            idx = int(line[len("msgstr["):end_bracket])
            msgstr_plural[idx] = _unquote_po_string(line[end_bracket + 1:])
            current_field = "msgstr_plural"
            current_plural_idx = idx
        elif line.startswith("msgstr "):
            msgstr = _unquote_po_string(line[len("msgstr "):])
            current_field = "msgstr"
            current_plural_idx = None
        elif line.startswith('"'):
            chunk = _unquote_po_string(line)
            if current_field == "msgid" and msgid is not None:
                msgid += chunk
            elif current_field == "msgid_plural" and msgid_plural is not None:
                msgid_plural += chunk
            elif current_field == "msgstr" and msgstr is not None:
                msgstr += chunk
            elif current_field == "msgstr_plural" and current_plural_idx is not None:
                msgstr_plural[current_plural_idx] += chunk
            else:
                raise ValueError(f"Unexpected continuation line at {po_path}:{line_no}: {raw_line!r}")
        else:
            raise ValueError(f"Unsupported PO syntax at {po_path}:{line_no}: {raw_line!r}")

    flush()
    return entries


def write_mo_file(mo_path: Path, messages: Dict[bytes, bytes]) -> None:
    """Записывает бинарный GNU gettext .mo файл (little-endian)."""
    items = sorted(messages.items(), key=lambda kv: kv[0])
    ids = b""
    strs = b""
    offsets: List[Tuple[int, int, int, int]] = []
    for key, val in items:
        offsets.append((len(key), len(ids), len(val), len(strs)))
        ids += key + b"\x00"
        strs += val + b"\x00"

    keystart = 7 * 4 + 16 * len(items)
    valuestart = keystart + len(ids)

    koffsets: List[int] = []
    voffsets: List[int] = []
    for klen, koff, vlen, voff in offsets:
        koffsets.extend((klen, keystart + koff))
        voffsets.extend((vlen, valuestart + voff))

    header = struct.pack(
        "<Iiiiiii",
        0x950412DE,
        0,
        len(items),
        7 * 4,
        7 * 4 + len(items) * 8,
        0,
        0,
    )
    table = struct.pack(f"<{len(koffsets) + len(voffsets)}i", *(koffsets + voffsets))
    mo_path.parent.mkdir(parents=True, exist_ok=True)
    mo_path.write_bytes(header + table + ids + strs)


def compile_locales(locales_dir: Path | None = None) -> List[Path]:
    """Компилирует все .po файлы внутри locales_dir в соседние .mo файлы."""
    root = Path(locales_dir) if locales_dir is not None else DEFAULT_LOCALES_DIR
    compiled: List[Path] = []
    if not root.exists():
        logger.warning("Locales directory does not exist: %s", root)
        return compiled

    for po_path in sorted(root.rglob("*.po")):
        mo_path = po_path.with_suffix(".mo")
        entries = parse_po_file(po_path)
        write_mo_file(mo_path, entries)
        compiled.append(mo_path)
        logger.info("Compiled %s -> %s (%d entries)", po_path, mo_path, len(entries))
    return compiled


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    compiled = compile_locales()
    logger.info("Done. Compiled %d catalog(s).", len(compiled))


if __name__ == "__main__":
    main()
