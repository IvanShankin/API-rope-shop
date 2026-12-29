from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class CreatePasswordResetTokenFixtureDTO(BaseModel):
    user_id: Optional[int] = None
    token_hash: Optional[str] = None
    expires_at: Optional[datetime] = None
    used_at: Optional[datetime] = None
