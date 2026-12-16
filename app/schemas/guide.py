from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class GuideCreateRequest(BaseModel):
    slug: str = Field(..., min_length=3, max_length=120)
    category: str = Field(..., min_length=2, max_length=80)
    title: str = Field(..., min_length=3, max_length=200)
    content: str = Field(..., min_length=10)
    is_published: bool = True


class GuideUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    content: str | None = Field(default=None, min_length=10)
    is_published: bool | None = None


class GuideOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    category: str
    title: str
    content: str
    version: int
    owner_id: int
    is_published: bool
    reviewed_at: datetime
    created_at: datetime
    updated_at: datetime
