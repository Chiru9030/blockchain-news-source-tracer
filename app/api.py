"""FastAPI routes, Pydantic schemas, provenance tracing, and blockchain receipt verification."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.logger import get_logger
from app.security import create_access_token, hash_password, require_analyst, require_auth, verify_password

logger = get_logger(__name__)
router = APIRouter()
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=48, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(..., min_length=8, max_length=128)
    role: Literal["analyst", "viewer"] = "analyst"


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=48)
    password: str = Field(..., min_length=1, max_length=128)


class DemoAuthRequest(BaseModel):
    role: Literal["analyst", "viewer"] = "analyst"


class TraceRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=180)


@router.get("/", include_in_schema=False)
def serve_ui() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@router.get("/health")
@router.get("/api/healthz")
def healthz(request: Request) -> dict:
    s = request.app.state.settings
    return {"status": "ok", "service": s.app_name, "version": s.app_version, "env": s.app_env}


@router.get("/healthz")
@router.get("/api/readyz")
def readyz(request: Request) -> dict:
    try:
        stats = request.app.state.storage.get_stats()
    except sqlite3.Error as exc:
        logger.error("Readiness database error: %s", exc)
        raise HTTPException(status_code=503, detail="Database unreachable") from exc
    return {"status": "ready", "database": "sqlite-wal", **stats}


@router.post("/api/auth/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request) -> dict:
    storage = request.app.state.storage
    settings = request.app.state.settings
    if storage.get_user(payload.username) is not None:
        raise HTTPException(status_code=409, detail="Username already exists")
    user = storage.create_user(payload.username, hash_password(payload.password), payload.role)
    token = create_access_token(user["username"], user["role"], settings.jwt_secret, settings.jwt_ttl_seconds)
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.post("/api/auth/login")
def login(payload: LoginRequest, request: Request) -> dict:
    storage = request.app.state.storage
    settings = request.app.state.settings
    user = storage.get_user(payload.username)
    if user is None or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_access_token(user["username"], user["role"], settings.jwt_secret, settings.jwt_ttl_seconds)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"username": user["username"], "role": user["role"]},
    }


@router.post("/api/auth/demo")
def demo_auth(payload: DemoAuthRequest, request: Request) -> dict:
    settings = request.app.state.settings
    username = f"tracer-{payload.role}"
    token = create_access_token(username, payload.role, settings.jwt_secret, settings.jwt_ttl_seconds)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"username": username, "role": payload.role},
    }


@router.post("/api/trace")
async def trace_claim(
    payload: TraceRequest,
    request: Request,
    user: dict = Depends(require_analyst),
) -> dict:
    collector = request.app.state.collector
    analyzer = request.app.state.analyzer
    anchor = request.app.state.blockchain
    storage = request.app.state.storage

    feed = await collector.find_related_articles(payload.query)
    analysis = analyzer.analyze_sources(feed["articles"], query=payload.query)
    if analysis is None:
        raise HTTPException(status_code=404, detail="No verifiable articles returned for query")

    receipt = anchor.create_digest_and_receipt(payload.query, analysis)
    block_record = storage.record_trace_and_block(
        actor=user["sub"],
        query=payload.query,
        analysis=analysis,
        content_digest=receipt["content_digest"],
        tx_hash=receipt["tx_hash"],
        network=receipt["network"],
    )
    return {
        "success": True,
        "query": payload.query,
        "feed_mode": feed["feed_mode"],
        "result": analysis,
        "ledger": block_record,
    }


@router.get("/api/traces")
def list_traces(
    request: Request,
    limit: int = Query(default=25, ge=1, le=100),
    user: dict = Depends(require_auth),
) -> dict:
    traces = request.app.state.storage.list_traces(limit=limit)
    return {"traces": traces, "count": len(traces)}


@router.get("/api/verify-chain")
def verify_chain(request: Request, user: dict = Depends(require_auth)) -> dict:
    return request.app.state.storage.verify_chain_integrity()


@router.get("/api/metrics")
def metrics(request: Request, user: dict = Depends(require_auth)) -> dict:
    stats = request.app.state.storage.get_stats()
    integrity = request.app.state.storage.verify_chain_integrity()
    return {
        "service": request.app.state.settings.app_name,
        "version": request.app.state.settings.app_version,
        **stats,
        "chain_intact": integrity["chain_intact"],
    }
