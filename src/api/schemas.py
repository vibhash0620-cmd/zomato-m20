"""Pydantic request/response models for the public API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class RecommendRequest(BaseModel):
    location: str | None = None
    budget: str | None = Field(
        default=None,
        description="One of: low, medium, high",
    )
    cuisine: str | None = None
    min_rating: float | None = Field(default=None, ge=0, le=5)
    additional_preferences: str | None = None
    top_n: int | None = Field(default=None, ge=1, le=100)
    top_k: int | None = Field(default=None, ge=1, le=20)


class CatalogResponse(BaseModel):
    locations: list[str]
    cuisines: list[str]


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "bitemind-api"


class RecommendResponse(BaseModel):
    summary: str | None = None
    recommendations: list[dict[str, Any]]
    used_fallback: bool = False
    fallback_reason: str | None = None
    message: str | None = None
    relaxations: list[dict[str, str]] = Field(default_factory=list)
    location_suggestions: list[str] = Field(default_factory=list)
    matched_count: int = 0
    candidates_sent: int = 0
    rows_in: int = 0
    timings_ms: dict[str, float] = Field(default_factory=dict)
