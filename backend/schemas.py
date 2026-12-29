"""Pydantic request and response schemas for the RoadLens API."""
from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=1, max_length=200)


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: str
    is_active: bool = True
    created_at: str | None = None


class CreateUserRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=8, max_length=200)
    role: Literal['user', 'admin'] = 'user'

    @field_validator('email')
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip().lower()
        if '@' not in v or '.' not in v.split('@')[-1] or ' ' in v:
            raise ValueError('invalid email')
        return v

    @field_validator('name')
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError('name is required')
        return v


class UpdateUserRequest(BaseModel):
    role: Literal['user', 'admin'] | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=200)


class PredictRequest(BaseModel):
    unit: str | None = Field(default=None, max_length=120)
    inputs: dict[str, Any] | None = None


class ExplainRequest(BaseModel):
    unit: str | None = Field(default=None, max_length=120)
    inputs: dict[str, Any] | None = None


class SimulateRequest(BaseModel):
    inputs: dict[str, Any]
    unit: str | None = Field(default=None, max_length=120)


class AssistantContext(BaseModel):
    model_config = {'extra': 'forbid'}
    units: list[str] = Field(default_factory=list, max_length=2)
    topic: Literal['general', 'history', 'compare', 'forecast', 'weather', 'severity', 'model'] = 'general'
    year: int = Field(default=2024, ge=2020, le=2025)
    metric: Literal['total_crashes', 'killed', 'fatal_crashes'] = 'total_crashes'


class AssistantQuery(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    context_unit: str | None = Field(default=None, max_length=120)
    context: AssistantContext | None = None


class AssistantReport(AssistantQuery):
    format: Literal['json', 'html', 'pdf'] = 'pdf'


class ReportRequest(BaseModel):
    kind: Literal['karnataka', 'bengaluru', 'compare', 'trend', 'model', 'explain', 'quality', 'severity'] = 'karnataka'
    format: Literal['json', 'html', 'pdf'] = 'json'
    unit: str | None = Field(default=None, max_length=120)


class PromoteRequest(BaseModel):
    model_id: str = Field(min_length=1, max_length=80)
    reason: str = Field(default='', max_length=300)


class NoticeRequest(BaseModel):
    text: str = Field(default='', max_length=500)
