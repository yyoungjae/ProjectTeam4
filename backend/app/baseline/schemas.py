"""기준 동작 요청/응답 모양."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator


class BaselineCreateRequest(BaseModel):
    """둘 중 하나만 보낸다. {"source": "preset"} 또는 {"set_id": 3}."""

    source: Literal["preset"] | None = None
    set_id: int | None = None

    @model_validator(mode="after")
    def exactly_one(self):
        if (self.source is None) == (self.set_id is None):
            raise ValueError("source 또는 set_id 중 하나만 보내 주세요.")
        return self


class BaselineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source: str
    set_id: int | None
    created_at: datetime
    values: dict
    capture_guide: dict | None = None
