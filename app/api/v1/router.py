"""Aggregate all v1 routers under one APIRouter."""
from fastapi import APIRouter

from app.api.v1 import ai, analytics, auth, compliance, reference, uploads

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(reference.router)
api_router.include_router(analytics.router)
api_router.include_router(compliance.router)
api_router.include_router(uploads.router)
api_router.include_router(ai.router)


@api_router.get("/health", tags=["meta"])
def health():
    return {"status": "ok"}
