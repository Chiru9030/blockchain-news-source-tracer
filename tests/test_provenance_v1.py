"""Verification suite for NewsTrace Provenance Verifier v1.0.0."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.provenance_engine import SourceProvenanceAnalyzer


def _make_client(tmp_path: Path) -> TestClient:
    settings = Settings(
        app_env="test",
        data_dir=tmp_path,
        jwt_secret="newstrace-v1-test-signing-key-32b!",
        gdelt_enabled=False,
        rate_limit_per_min=500,
    )
    return TestClient(create_app(custom_settings=settings))


def test_health_and_security_headers(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    res = client.get("/api/healthz")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    assert res.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in res.headers["content-security-policy"]

    ready = client.get("/api/readyz")
    assert ready.status_code == 200
    assert ready.json()["database"] == "sqlite-wal"


def test_auth_and_rbac_enforcement(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    assert client.post("/api/trace", json={"query": "Quantum error correction"}).status_code == 401

    reg_viewer = client.post(
        "/api/auth/register",
        json={"username": "ro_reader", "password": "StrongPassword!123", "role": "viewer"},
    )
    assert reg_viewer.status_code == 201
    viewer_hdr = {"Authorization": f"Bearer {reg_viewer.json()['access_token']}"}
    assert client.post("/api/trace", headers=viewer_hdr, json={"query": "Solar cells"}).status_code == 403


def test_provenance_trace_hash_chain_and_persistence(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    token = client.post("/api/auth/demo", json={"role": "analyst"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Validation check: short query rejected by Pydantic
    assert client.post("/api/trace", headers=headers, json={"query": "a"}).status_code == 422

    t1 = client.post("/api/trace", headers=headers, json={"query": "Solid state battery breakthrough"})
    assert t1.status_code == 200
    body1 = t1.json()
    assert body1["result"]["original_article"]["source"]["name"] == "Reuters Primary Wire"
    assert body1["result"]["confidence_score"] >= 80
    assert body1["ledger"]["block_index"] == 1

    t2 = client.post("/api/trace", headers=headers, json={"query": "Mars seismic ocean study"})
    assert t2.status_code == 200
    body2 = t2.json()
    assert body2["ledger"]["block_index"] == 2
    assert body2["ledger"]["prev_hash"] == body1["ledger"]["block_hash"]

    # Restart app on same SQLite directory and verify full chain integrity
    restarted = _make_client(tmp_path)
    verify = restarted.get("/api/verify-chain", headers=headers)
    assert verify.status_code == 200
    assert verify.json()["chain_intact"] is True
    assert verify.json()["verified_blocks"] == 2


def test_analyzer_subjectivity_and_chronology() -> None:
    analyzer = SourceProvenanceAnalyzer()
    articles = [
        {
            "source": {"name": "ClickbaitDaily"},
            "title": "SHOCKING secret miracle AI breakthrough!!",
            "publishedAt": "2026-10-05T12:00:00Z",
            "url": "https://clickbait.example.com/1",
        },
        {
            "source": {"name": "Nature Research"},
            "title": "Peer reviewed superconductor critical temperature measurement",
            "publishedAt": "2026-10-05T08:30:00Z",
            "url": "https://nature.example.org/2",
        },
    ]
    res = analyzer.analyze_sources(articles, query="superconductor")
    assert res is not None
    assert res["original_article"]["source"]["name"] == "Nature Research"
    assert res["metrics"]["origin_subjectivity"] < 0.25
    assert res["confidence_score"] >= 80
