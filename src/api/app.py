"""FastAPI application exposing catalog + recommend endpoints."""

from __future__ import annotations

import logging
from functools import lru_cache

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from src.api.schemas import (
    CatalogResponse,
    HealthResponse,
    RecommendRequest,
    RecommendResponse,
)
from src.config import get_settings
from src.ingestion.load_dataset import load_restaurants
from src.ingestion.preprocess import IngestionError
from src.models.preferences import PreferenceValidationError
from src.services.recommend import recommend
from src.ui.catalog import cuisine_options, location_options

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _catalog() -> CatalogResponse:
    frame = load_restaurants()
    return CatalogResponse(
        locations=list(location_options(frame)),
        cuisines=list(cuisine_options(frame)),
    )


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="BiteMind API",
        description="AI restaurant recommendations over the Zomato Bangalore catalog.",
        version="1.0.0",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        # Preview + production Vercel hosts rotate; exact origins alone are not enough.
        allow_origin_regex=r"https://.*\.vercel\.app",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/")
    def root() -> dict[str, object]:
        return {
            "service": "bitemind-api",
            "status": "ok",
            "docs": "/docs",
            "endpoints": ["/health", "/catalog", "/recommend"],
        }

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse()

    @app.get("/catalog", response_model=CatalogResponse)
    def catalog() -> CatalogResponse:
        try:
            return _catalog()
        except IngestionError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except Exception as exc:  # noqa: BLE001
            logger.exception("catalog failed")
            raise HTTPException(
                status_code=500,
                detail="Could not load location and cuisine catalogs.",
            ) from exc

    @app.post("/recommend", response_model=RecommendResponse)
    def recommend_endpoint(body: RecommendRequest) -> RecommendResponse:
        preferences = {
            "location": body.location or None,
            "budget": body.budget or None,
            "cuisine": body.cuisine or None,
            "min_rating": body.min_rating,
            "additional_preferences": body.additional_preferences or None,
        }
        try:
            result = recommend(
                preferences,
                top_n=body.top_n,
                top_k=body.top_k,
            )
        except PreferenceValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except IngestionError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except Exception as exc:  # noqa: BLE001
            logger.exception("recommend failed")
            raise HTTPException(
                status_code=500,
                detail="Recommendation engine temporarily unavailable.",
            ) from exc
        return RecommendResponse(**result.to_dict())

    return app


app = create_app()
