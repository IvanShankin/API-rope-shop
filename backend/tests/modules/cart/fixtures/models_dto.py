from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class CreateCartFixtureDTO(BaseModel):
    user_id: Optional[int] = None
    guest_token_hash: Optional[str] = None
    is_urgent: Optional[bool] = None
    expires_at: Optional[datetime] = None
