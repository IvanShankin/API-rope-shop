from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field, model_validator

from src.modules.base.orm_dto import ORMDTO
from src.modules.splice_types.models_dto import SpliceTypeResponseDTO


class SplicePriceRuleBase(BaseModel):
    splice_type_id: int
    splice_material_id: int
    diameter_from_mm: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)
    diameter_to_mm: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)
    price: float = Field(ge=0, allow_inf_nan=False)
    is_active: bool = True

    @model_validator(mode="after")
    def check_diameter_range(self):
        if (
            self.diameter_from_mm is not None
            and self.diameter_to_mm is not None
            and self.diameter_from_mm > self.diameter_to_mm
        ):
            raise ValueError("diameter_from_mm must be <= diameter_to_mm")
        return self


class SplicePriceRuleCreate(SplicePriceRuleBase):
    pass


class SplicePriceRuleUpdate(BaseModel):
    splice_type_id: Optional[int] = None
    splice_material_id: Optional[int] = None
    diameter_from_mm: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)
    diameter_to_mm: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)
    price: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)
    is_active: Optional[bool] = None

    @model_validator(mode="after")
    def check_diameter_range(self):
        if (
            self.diameter_from_mm is not None
            and self.diameter_to_mm is not None
            and self.diameter_from_mm > self.diameter_to_mm
        ):
            raise ValueError("diameter_from_mm must be <= diameter_to_mm")
        return self


class SplicePriceRuleResponseDTO(SplicePriceRuleBase, ORMDTO):
    id: int
    created_at: datetime
    updated_at: datetime
    

class SplicePriceRuleWithRelationsResponseDTO(SplicePriceRuleResponseDTO):
    splice_type: SpliceTypeResponseDTO


# ==================== Batch DTOs ====================

class SplicePriceRuleBatchItem(BaseModel):
    id: Optional[int] = None
    splice_type_id: int
    splice_material_id: int
    diameter_from_mm: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)
    diameter_to_mm: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)
    price: float = Field(ge=0, allow_inf_nan=False)
    is_active: bool = True

    @model_validator(mode="after")
    def check_diameter_range(self):
        if (
            self.diameter_from_mm is not None
            and self.diameter_to_mm is not None
            and self.diameter_from_mm > self.diameter_to_mm
        ):
            raise ValueError("diameter_from_mm must be <= diameter_to_mm")
        return self


class SplicePriceRuleBatchRequest(BaseModel):
    rules: List[SplicePriceRuleBatchItem] = []
    delete_rule_ids: Optional[List[int]] = []


class SplicePriceRuleBatchResponseDTO(BaseModel):
    created_count: int
    updated_count: int
    deleted_count: int
    rules: List[SplicePriceRuleResponseDTO] = []
