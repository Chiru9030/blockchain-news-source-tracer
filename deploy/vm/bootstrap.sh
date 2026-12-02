#!/usr/bin/env bash
set -euo pipefail

APP_DIR="/opt/blockchain-news-source-tracer"
sudo mkdir -p "$APP_DIR/data"
sudo cp -r app static main.py requirements.txt .env.example "$APP_DIR/"
cd "$APP_DIR"

python3 -m venv .venv
./.venv/bin/pip install --no-cache-dir -r requirements.txt

if [ ! -f .env ]; then
  cp .env.example .env
  echo "JWT_SECRET=$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')" >> .env
fi

sudo tee /etc/systemd/system/newstrace.service >/dev/null <<'EOF'
[Unit]
Description=NewsTrace Decentralized Provenance API
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/blockchain-news-source-tracer
EnvironmentFile=/opt/blockchain-news-source-tracer/.env
ExecStart=/opt/blockchain-news-source-tracer/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8080
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now newstrace.service
