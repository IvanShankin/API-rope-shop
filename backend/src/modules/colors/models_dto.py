from typing import List, Optional
from pydantic import BaseModel, Field, field_validator
import re

from src.modules.base.orm_dto import ORMDTO
from src.modules.base.database_model import Language

_HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


def _validate_hex_color(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    stripped = value.strip()
    if not stripped:
        return None
    if not _HEX_COLOR_RE.match(stripped):
        raise ValueError("Color hex must match #RGB, #RRGGBB, or #RRGGBBAA")
    return stripped


class ColorTranslationBase(BaseModel):
    locale: Language
    name: str


class ColorTranslationCreate(ColorTranslationBase):
    pass


class ColorTranslationInsert(ColorTranslationCreate):
    color_id: int


class ColorTranslationUpdate(BaseModel):
    name: Optional[str] = None


class ColorTranslationResponseDTO(ColorTranslationBase, ORMDTO):
    id: int
    color_id: int


class ColorBase(BaseModel):
    code: str
    hex: Optional[str] = None
    index: int
    is_active: bool = True

    @field_validator("hex")
    @classmethod
    def check_hex(cls, value: Optional[str]) -> Optional[str]:
        return _validate_hex_color(value)


class ColorCreate(ColorBase):
    translations: List[ColorTranslationCreate]


class ColorUpdate(BaseModel):
    code: Optional[str] = None
    hex: Optional[str] = None
    is_active: Optional[bool] = None

    @field_validator("hex")
    @classmethod
    def check_hex(cls, value: Optional[str]) -> Optional[str]:
        return _validate_hex_color(value)


class ColorUpdateIndexDTO(BaseModel):
    new_index: int = Field(..., ge=0, description="New position index (>= 0)")


class ColorResponseDTO(ColorBase, ORMDTO):
    id: int
    translations: List[ColorTranslationResponseDTO] = []


class ColorLocalizedResponseDTO(ColorBase, ORMDTO):
    id: int
    name: str
