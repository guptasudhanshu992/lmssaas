#!/usr/bin/env bash
# Idempotent deploy script for Ubuntu server with Nginx + systemd
# Usage: sudo ./deploy.sh example.com
set -euo pipefail

DOMAIN=${1:-example.com}
APP_NAME=lmssaas
APP_DIR=/var/www/$APP_NAME
PYTHON=python3

if ! command -v nginx >/dev/null; then
  echo "[+] Installing nginx";
  apt-get update; apt-get install -y nginx;
fi

if ! command -v rsync >/dev/null; then
  echo "[+] Installing rsync";
  apt-get update; apt-get install -y rsync;
fi

if ! command -v certbot >/dev/null; then
  echo "[+] Installing certbot";
  snap install core; snap refresh core;
  snap install --classic certbot;
  ln -s /snap/bin/certbot /usr/bin/certbot || true;
fi

# Create app dir and sync
mkdir -p $APP_DIR
rsync -a --delete --exclude deploy ./ $APP_DIR/
chown -R www-data:www-data $APP_DIR

# Python venv
if [ ! -d "$APP_DIR/.venv" ]; then
  echo "[+] Creating venv";
  $PYTHON -m venv $APP_DIR/.venv;
fi
source $APP_DIR/.venv/bin/activate
pip install --upgrade pip wheel
pip install -r $APP_DIR/requirements.txt

# Env file
if [ ! -f "$APP_DIR/.env" ]; then
  echo "[+] Creating .env stub";
  cat > $APP_DIR/.env <<EOF
ENV=prod
SECRET_KEY=$(openssl rand -hex 32)
COOKIE_SECURE=true
COOKIE_SAMESITE=strict
DATABASE_URL=sqlite+aiosqlite:///./app.db
# GEMINI_API_KEY=YOUR_KEY
# OAuth settings here...
CORS_ORIGINS=["https://$DOMAIN"]
EOF
fi

# Systemd service
install -D -m 0644 $APP_DIR/deploy/lmssaas.service /etc/systemd/system/lmssaas.service
sed -i "s|WorkingDirectory=.*|WorkingDirectory=$APP_DIR|" /etc/systemd/system/lmssaas.service
systemctl daemon-reload
systemctl enable --now lmssaas

# Nginx site
install -D -m 0644 $APP_DIR/deploy/nginx.lmssaas.conf /etc/nginx/sites-available/$APP_NAME.conf
sed -i "s/example.com/$DOMAIN/g" /etc/nginx/sites-available/$APP_NAME.conf
ln -sf /etc/nginx/sites-available/$APP_NAME.conf /etc/nginx/sites-enabled/$APP_NAME.conf

# ACME webroot
mkdir -p /var/www/certbot

# Obtain/renew certs
if [ ! -f "/etc/letsencrypt/live/$DOMAIN/fullchain.pem" ]; then
  echo "[+] Requesting certificate for $DOMAIN";
  systemctl reload nginx || true
  certbot certonly --webroot -w /var/www/certbot -d $DOMAIN -d www.$DOMAIN --agree-tos -m admin@$DOMAIN --non-interactive
fi

nginx -t
systemctl reload nginx

# DB bootstrap for SQLite
cd $APP_DIR
python - <<'PY'
import asyncio
from backend.db import init_db
asyncio.run(init_db())
print('[+] Database initialized')
PY

# Ensure ownership for runtime user
chown -R www-data:www-data $APP_DIR

echo "[+] Deployed https://$DOMAIN"
