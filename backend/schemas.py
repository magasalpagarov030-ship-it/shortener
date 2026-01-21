from typing import Optional, List
import datetime as dt
from pydantic import BaseModel, HttpUrl, Field

from .models import AuthStatus


class AuthRequestResponse(BaseModel):
    code: str
    bot_link: str
    expires_at: dt.datetime


class AuthStatusResponse(BaseModel):
    status: AuthStatus
    access_token: Optional[str] = None
    token_type: Optional[str] = None


class ShortLinkCreate(BaseModel):
    target_url: HttpUrl
    slug: Optional[str] = Field(default=None, max_length=32)


class ShortLinkResponse(BaseModel):
    id: int
    slug: str
    target_url: str
    created_at: dt.datetime
    click_count: int

    class Config:
        from_attributes = True


class ShortLinkListResponse(BaseModel):
    items: List[ShortLinkResponse]


class StatsResponse(BaseModel):
    id: int
    slug: str
    target_url: str
    click_count: int
    created_at: dt.datetime

    class Config:
        from_attributes = True

