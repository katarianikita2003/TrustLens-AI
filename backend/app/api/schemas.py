from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer

# SQLite drops tzinfo; always emit explicit UTC so browsers render local time correctly.
UTCDatetime = Annotated[datetime, PlainSerializer(
    lambda d: (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).isoformat(), return_type=str)]


class LoginIn(BaseModel):
    email: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    agent: str
    status: str
    detail: str | None
    duration_ms: int | None
    created_at: UTCDatetime


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    reviewer_name: str
    previous_decision: str | None
    decision: str
    note: str
    agrees_with_ai: bool
    created_at: UTCDatetime


class InvestigationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    category: str | None
    price: float | None
    status: str
    decision: str | None
    violation: bool | None
    risk_score: int | None
    severity: str | None
    confidence: int | None
    primary_policy: str | None
    engine: str | None
    has_image: bool = False
    batch_id: int | None
    duration_ms: int | None
    created_at: UTCDatetime


class InvestigationDetail(InvestigationSummary):
    description: str
    report: dict | None
    error: str | None
    events: list[EventOut]
    reviews: list[ReviewOut]


class Page(BaseModel):
    items: list[InvestigationSummary]
    total: int
    page: int
    page_size: int


class ReviewIn(BaseModel):
    decision: Literal["approved", "rejected"]
    note: str = Field("", max_length=2000)


class BatchOut(BaseModel):
    id: int
    filename: str
    total: int
    status: str
    completed: int
    counts: dict
    created_at: UTCDatetime
