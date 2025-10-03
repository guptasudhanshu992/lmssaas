# Deployment - lmssaas

This folder contains production deployment assets for an Ubuntu server with Nginx and systemd.

Contents:
- `nginx.lmssaas.conf` – Nginx site config (HTTPS + HTTP->HTTPS, static files, reverse proxy to Uvicorn unix socket)
- `lmssaas.service` – systemd unit to run Uvicorn with your FastAPI app (`backend.main:app`)
- `deploy.sh` – idempotent deploy script (installs deps, sets up venv, configures systemd + Nginx + TLS, initializes DB)

## Prereqs
- Ubuntu 22.04+
- DNS A/AAAA records pointing `example.com` and `www.example.com` to your server
- sudo/root access

## Quick deploy

```bash
sudo bash deploy/deploy.sh example.com
```

Then visit `https://example.com`.

## Editing domains and paths
- Replace `example.com` in `nginx.lmssaas.conf` or pass your domain to the deploy script.
- The systemd unit will auto-set `WorkingDirectory` to the deployed folder.
- Nginx serves static files from `frontend/static/` directly; dynamic routes are proxied to the Uvicorn unix socket at `/run/lmssaas/uvicorn.sock`.

## Logs
- app: `journalctl -u lmssaas -f`
- nginx: `/var/log/nginx/lmssaas.error.log`

## Zero-downtime updates
- Pull/push your changes to the server folder, then:

```bash
sudo systemctl restart lmssaas
sudo nginx -t && sudo systemctl reload nginx
```

## Security notes
- Regenerate `SECRET_KEY` for production. The deploy script creates a secure one on first run.
- Set `COOKIE_SECURE=true` in `.env` so cookies are HTTPS-only.
- Update CSP in Nginx if you add external resources.
