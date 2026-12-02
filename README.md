# NewsTrace — Blockchain News Source Tracer v1.0.0

![Version](https://img.shields.io/badge/version-v1.0.0-7c3aed?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Ledger](https://img.shields.io/badge/Ledger-SHA--256%20Hash%20Chain%20%2B%20Polygon-10b981?style=for-the-badge)
![Docker](https://img.shields.io/badge/Docker-Non--Root%20Read--Only-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-0ea5e9?style=for-the-badge)

Decentralized **News Provenance Verifier & Cryptographic Lineage Ledger** built with **FastAPI**, **Asynchronous GDELT Doc 2.0 / NewsAPI Ingestion**, **Lexical Objectivity & Jaccard NLP Similarity Analysis**, and a **Tamper-Evident SHA-256 Hash Chain + Optional Polygon Web3 Anchoring**.

---

## Live Interactive Demo

![NewsTrace Provenance Demo](docs/demo.gif)

<details>
<summary>Full-Resolution NewsTrace Provenance Console Screenshot</summary>

![NewsTrace Provenance Screenshot](docs/screenshot.png)

</details>

---

## System Architecture

```mermaid
flowchart LR
    UI["NewsTrace Console (CSP + jQuery 3.7.1)"] -->|"Bearer JWT + Pydantic JSON"| API["FastAPI Gateway (app/api.py)"]
    CLI["CLI Tracer (main.py)"] --> COL["Async News Collector (app/news_collector.py)"]
    API -->|"HS256 Auth + RBAC + Rate Limit"| SEC["Security Layer (app/security.py)"]
    API --> COL
    COL -->|"Free Live Feed"| GDELT["GDELT Doc 2.0 API"]
    COL -->|"Optional Keyed Feed"| NAPI["NewsAPI / Verified Fallback"]
    COL --> NLP["Provenance & Lexical Analyzer (app/provenance_engine.py)"]
    NLP --> LED["Blockchain Anchor Manager (app/blockchain_ledger.py)"]
    LED --> DB[("SQLite WAL Chained Ledger\n(app/storage.py)")]
    LED -->|"Optional Polygon RPC"| POLY["Polygon Proof-of-Stake"]
```

---

## Key Capabilities

- **Chronological Origin & Lexical Scoring**: Sorts matching publications by UTC timestamp, computes Jaccard claim overlap, scores headline sensationalism/subjectivity cleanly without brittle dependencies, and applies wire-authority weighting.
- **Zero-Key Live GDELT Doc 2.0 + NewsAPI + Deterministic Fallback**: Queries real live global articles via GDELT Doc 2.0 out of the box, supports optional `NEWS_API_KEY`, and degrades cleanly offline.
- **Tamper-Evident Linked Block Chain**: Every verified provenance claim creates an immutable linked block (`prev_hash -> block_hash`) persisted in SQLite WAL and auditable end-to-end via `GET /api/verify-chain`.
- **Production Security Controls**: Scrypt password hashing, HMAC-SHA256 JWT tokens, RBAC (`analyst` / `viewer`), sliding rate limiting, strict non-wildcard CORS, and zero `innerHTML` CSP UI.

---

## Tech Stack

| Layer | Stack |
| :--- | :--- |
| **API & Async Runtime** | Python 3.12, FastAPI, Uvicorn, Pydantic v2, HTTPX |
| **News Feeds** | GDELT Doc 2.0 REST API, Optional NewsAPI, Offline Corpus Fallback |
| **NLP & Provenance** | Deterministic Lexical Objectivity, Jaccard Token Similarity, Chronology Sorter |
| **Cryptography & Ledger** | Canonical SHA-256 Digest Chaining, Optional Polygon EIP-155 Web3 Hook |
| **Storage & UI** | SQLite WAL (`provenance.db`), jQuery 3.7.1 (SRI), CSP-Hardened Console |
| **Deployment** | Non-Root Read-Only Docker (`UID 1000`), Compose, Kubernetes, Render, Ubuntu VM |

---

## Setup & Deployment

### Local Development
```bash
cp .env.example .env
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
python main.py
```
Open `http://127.0.0.1:8080` and click **Demo Analyst Sign-In**, or run CLI mode:
```bash
python main.py "Solid state battery breakthrough"
```

### Docker & Docker Compose
```bash
docker compose up --build -d
curl -s http://127.0.0.1:8080/api/healthz
```

### Kubernetes, Render & VM
- **Kubernetes**: `kubectl apply -f k8s/namespace.yaml -f k8s/configmap.yaml -f k8s/deployment.yaml -f k8s/service.yaml`
- **Render**: Blueprint defined in [render.yaml](render.yaml)
- **Ubuntu VM**: Provision systemd service via [deploy/vm/bootstrap.sh](deploy/vm/bootstrap.sh)

---

## Testing & Verification

```bash
pytest -v
```
Tests validate security headers, RBAC enforcement, chronological primary-source detection, subjectivity scoring, linked hash-chain integrity verification across restarts, and Pydantic bounds.

Licensed under the [MIT License](LICENSE).
