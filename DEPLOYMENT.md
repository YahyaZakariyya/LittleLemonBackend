# Django Production Deployment Guide

This guide covers deploying a Django project with a full production stack on Ubuntu/Debian.

## Architecture Overview

```
Internet → Nginx (Port 80/443) → Gunicorn (Port 8000) → Django App
                                                            ↓
                                              MySQL + Redis (Caching)
```

| Component | Purpose |
|-----------|---------|
| **Nginx** | Reverse proxy, SSL termination, static files |
| **Gunicorn** | WSGI application server |
| **MySQL** | Production database |
| **Redis** | Caching and session storage |
| **Systemd** | Process management |

---

## Prerequisites

- Ubuntu 20.04+ or Debian 11+
- Python 3.10+
- sudo access

---

## Step 1: Install System Dependencies

```bash
sudo apt-get update
sudo apt-get install -y \
    python3 python3-pip python3-venv \
    mysql-server mysql-client libmysqlclient-dev \
    redis-server \
    nginx \
    git
```

---

## Step 2: Install Pipenv (Package Manager)

```bash
pip install --user pipenv
```

Add to your PATH if needed:
```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc
```

---

## Step 3: Clone and Set Up Project

```bash
# Clone your project
git clone <your-repo-url> /home/<user>/projects/<project-name>
cd /home/<user>/projects/<project-name>

# Install Python dependencies
pipenv install
```

---

## Step 4: Configure Environment Variables

Create a `.env` file in your project root:

```bash
# Django settings
DEBUG=False
SECRET_KEY=<generate-a-secure-key>
ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com,<server-ip>

# Database settings (MySQL)
DB_ENGINE=django.db.backends.mysql
DB_NAME=<database_name>
DB_USER=<database_user>
DB_PASSWORD=<secure_password>
DB_HOST=localhost
DB_PORT=3306

# Redis settings
REDIS_URL=redis://127.0.0.1:6379/1
```

### Generate a Secret Key

```bash
pipenv run python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

### Update settings.py to use environment variables

```python
import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, []),
)
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY")
DEBUG = env("DEBUG")
ALLOWED_HOSTS = env("ALLOWED_HOSTS")

# Database configuration
DB_ENGINE = env("DB_ENGINE", default="django.db.backends.sqlite3")

if "sqlite" in DB_ENGINE:
    DATABASES = {
        "default": {
            "ENGINE": DB_ENGINE,
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": DB_ENGINE,
            "NAME": env("DB_NAME"),
            "USER": env("DB_USER"),
            "PASSWORD": env("DB_PASSWORD"),
            "HOST": env("DB_HOST", default="localhost"),
            "PORT": env("DB_PORT", default="3306"),
        }
    }

# Redis Cache
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": env("REDIS_URL", default="redis://127.0.0.1:6379/1"),
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
        }
    }
}

SESSION_ENGINE = "django.contrib.sessions.backends.cache"
SESSION_CACHE_ALIAS = "default"

# Static files
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
```

---

## Step 5: Set Up MySQL Database

```bash
# Connect to MySQL as root
sudo mysql

# Create database and user
CREATE DATABASE <db_name> CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER '<db_user>'@'localhost' IDENTIFIED BY '<secure_password>';
GRANT ALL PRIVILEGES ON <db_name>.* TO '<db_user>'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

---

## Step 6: Run Django Migrations

```bash
cd /home/<user>/projects/<project-name>
pipenv run python manage.py migrate
pipenv run python manage.py createsuperuser
pipenv run python manage.py collectstatic --noinput
```

---

## Step 7: Set Up Static Files Directory

```bash
# Create directory in standard web location
sudo mkdir -p /var/www/<project-name>/static

# Copy static files
sudo cp -r /home/<user>/projects/<project-name>/staticfiles/* /var/www/<project-name>/static/

# Set proper ownership
sudo chown -R www-data:www-data /var/www/<project-name>
```

---

## Step 8: Configure Gunicorn

Create `gunicorn.conf.py` in your project root:

```python
import multiprocessing

bind = "127.0.0.1:8000"
workers = multiprocessing.cpu_count() * 2 + 1
worker_class = "sync"
timeout = 30
accesslog = "-"
errorlog = "-"
loglevel = "info"
proc_name = "<project-name>"
reload = False
```

---

## Step 9: Create Systemd Service

Create `<project-name>.service`:

```ini
[Unit]
Description=<Project Name> Django Application
After=network.target mysql.service redis-server.service

[Service]
User=<username>
Group=www-data
WorkingDirectory=/home/<user>/projects/<project-name>
Environment="PATH=/home/<user>/.local/share/virtualenvs/<venv-name>/bin"
ExecStart=/home/<user>/.local/share/virtualenvs/<venv-name>/bin/gunicorn --config gunicorn.conf.py <project>.wsgi:application
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

Find your virtualenv path:
```bash
pipenv --venv
```

Install the service:
```bash
sudo cp <project-name>.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable <project-name>
sudo systemctl start <project-name>
```

---

## Step 10: Configure Nginx

Create `nginx-<project-name>.conf`:

```nginx
server {
    listen 80;
    server_name <your-domain-or-ip>;

    client_max_body_size 10M;

    location /static/ {
        alias /var/www/<project-name>/static/;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_connect_timeout 30;
        proxy_read_timeout 30;
    }
}
```

Install Nginx configuration:
```bash
sudo cp nginx-<project-name>.conf /etc/nginx/sites-available/<project-name>
sudo ln -sf /etc/nginx/sites-available/<project-name> /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl reload nginx
```

---

## Step 11: Verify Deployment

```bash
# Check all services
sudo systemctl status <project-name>
sudo systemctl status nginx
sudo systemctl status mysql
sudo systemctl status redis-server

# Test the API
curl http://localhost/
curl http://<your-ip>/
```

---

## Useful Commands

### Service Management

```bash
# Restart application after code changes
sudo systemctl restart <project-name>

# View application logs
sudo journalctl -u <project-name> -f

# Reload Nginx (after config changes)
sudo systemctl reload nginx
```

### Database Operations

```bash
# Connect to MySQL
mysql -u <db_user> -p <db_name>

# Backup database
mysqldump -u <db_user> -p <db_name> > backup.sql

# Restore database
mysql -u <db_user> -p <db_name> < backup.sql
```

### Django Management

```bash
# Always use pipenv run for Django commands
pipenv run python manage.py migrate
pipenv run python manage.py collectstatic --noinput
pipenv run python manage.py createsuperuser
pipenv run python manage.py shell
```

---

## Troubleshooting

### CSS/Static files not loading (403 Forbidden)
- Check permissions on `/var/www/<project-name>/`
- Run: `sudo chown -R www-data:www-data /var/www/<project-name>`

### 502 Bad Gateway
- Check if Gunicorn is running: `sudo systemctl status <project-name>`
- Check Gunicorn logs: `sudo journalctl -u <project-name> -f`

### Database connection errors
- Verify MySQL is running: `sudo systemctl status mysql`
- Check credentials in `.env`
- Verify user permissions in MySQL

### Application not starting
- Check logs: `sudo journalctl -u <project-name> -n 50`
- Verify virtualenv path in service file
- Test manually: `pipenv run gunicorn --config gunicorn.conf.py <project>.wsgi:application`

---

## Security Checklist

- [ ] `DEBUG=False` in production
- [ ] Strong `SECRET_KEY` (never commit to git)
- [ ] `.env` file in `.gitignore`
- [ ] Strong database passwords
- [ ] Firewall configured (only ports 80/443 open)
- [ ] Regular backups configured
- [ ] SSL/HTTPS enabled (use Let's Encrypt)

---

## Adding SSL with Let's Encrypt

```bash
sudo apt-get install certbot python3-certbot-nginx
sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com
```

Certbot will automatically configure Nginx for HTTPS.

---

## Quick Reference

| Task | Command |
|------|---------|
| Restart app | `sudo systemctl restart <project-name>` |
| View logs | `sudo journalctl -u <project-name> -f` |
| Reload nginx | `sudo systemctl reload nginx` |
| Run migrations | `pipenv run python manage.py migrate` |
| Collect static | `pipenv run python manage.py collectstatic --noinput` |
| Update static | `sudo cp -r staticfiles/* /var/www/<project-name>/static/` |

---

## Auto-Deployment with GitHub Webhooks

This section covers setting up automatic deployment when you push to the main branch.

### Architecture

```
GitHub Push → Webhook → Your Server (port 80/webhook) → Webhook Listener (port 9000) → Deploy Script
```

### Step 1: Create Deploy Script

Create `scripts/deploy.sh`:

```bash
#!/bin/bash
set -e

PROJECT_DIR="/home/<user>/projects/<project-name>"
STATIC_DIR="/var/www/<project-name>/static"
LOG_FILE="/var/log/<project-name>-deploy.log"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

cd "$PROJECT_DIR"
log "Starting deployment..."

# Pull latest changes
git fetch origin
git reset --hard origin/main

# Install dependencies
pipenv install

# Run migrations
pipenv run python manage.py migrate --noinput

# Collect static files
pipenv run python manage.py collectstatic --noinput

# Update static files
sudo cp -r "$PROJECT_DIR/staticfiles/"* "$STATIC_DIR/"
sudo chown -R www-data:www-data "$STATIC_DIR"

# Restart application
sudo systemctl restart <project-name>

log "Deployment completed!"
```

Make it executable:
```bash
chmod +x scripts/deploy.sh
```

### Step 2: Create Webhook Listener

Create `scripts/webhook_listener.py`:

```python
#!/usr/bin/env python3
import hashlib
import hmac
import os
import subprocess
import json
from http.server import HTTPServer, BaseHTTPRequestHandler

WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "your-secret")
DEPLOY_SCRIPT = "/home/<user>/projects/<project-name>/scripts/deploy.sh"
PORT = 9000

def verify_signature(payload, signature):
    expected = 'sha256=' + hmac.new(
        WEBHOOK_SECRET.encode(), payload, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature)

class WebhookHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != '/webhook':
            self.send_response(404)
            self.end_headers()
            return

        content_length = int(self.headers.get('Content-Length', 0))
        payload = self.rfile.read(content_length)
        signature = self.headers.get('X-Hub-Signature-256', '')

        if not verify_signature(payload, signature):
            self.send_response(401)
            self.end_headers()
            return

        data = json.loads(payload)
        if data.get('ref') == 'refs/heads/main':
            subprocess.run(['bash', DEPLOY_SCRIPT], timeout=300)

        self.send_response(200)
        self.end_headers()

if __name__ == '__main__':
    HTTPServer(('0.0.0.0', PORT), WebhookHandler).serve_forever()
```

### Step 3: Create Systemd Service

Create `scripts/webhook-listener.service`:

```ini
[Unit]
Description=GitHub Webhook Listener
After=network.target

[Service]
User=<username>
WorkingDirectory=/home/<user>/projects/<project-name>
Environment="WEBHOOK_SECRET=<your-webhook-secret>"
ExecStart=/usr/bin/python3 /home/<user>/projects/<project-name>/scripts/webhook_listener.py
Restart=always

[Install]
WantedBy=multi-user.target
```

### Step 4: Configure Sudoers

Create `scripts/sudoers-<project-name>`:

```
<username> ALL=(ALL) NOPASSWD: /usr/bin/cp -r /home/<user>/projects/<project-name>/staticfiles/* /var/www/<project-name>/static/
<username> ALL=(ALL) NOPASSWD: /usr/bin/chown -R www-data\:www-data /var/www/<project-name>
<username> ALL=(ALL) NOPASSWD: /usr/bin/systemctl restart <project-name>
```

Install:
```bash
sudo cp scripts/sudoers-<project-name> /etc/sudoers.d/<project-name>
sudo chmod 440 /etc/sudoers.d/<project-name>
```

### Step 5: Add Webhook Route to Nginx

Add to your Nginx config:

```nginx
location /webhook {
    proxy_pass http://127.0.0.1:9000/webhook;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Hub-Signature-256 $http_x_hub_signature_256;
    proxy_set_header X-GitHub-Event $http_x_github_event;
}
```

### Step 6: Install and Start Services

```bash
# Create log files
sudo touch /var/log/<project-name>-deploy.log /var/log/webhook-listener.log
sudo chown <username>:<username> /var/log/<project-name>-deploy.log

# Install webhook listener service
sudo cp scripts/webhook-listener.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable webhook-listener
sudo systemctl start webhook-listener

# Reload Nginx
sudo nginx -t && sudo systemctl reload nginx
```

### Step 7: Configure GitHub Webhook

1. Go to your repository → Settings → Webhooks → Add webhook
2. Configure:
   - **Payload URL:** `http://<your-public-ip>/webhook`
   - **Content type:** `application/json`
   - **Secret:** Same as WEBHOOK_SECRET in your service
   - **Events:** Just the push event

### Step 8: Configure Port Forwarding

If your server is behind NAT:
1. Log into your router
2. Add port forwarding: External port 80 → Internal IP:80

### Testing

1. Make a change in your local code
2. Push to main:
   ```bash
   git add .
   git commit -m "Test auto-deployment"
   git push origin main
   ```
3. Check deployment logs:
   ```bash
   sudo journalctl -u webhook-listener -f
   tail -f /var/log/<project-name>-deploy.log
   ```

### Troubleshooting Auto-Deployment

- **Webhook not received:** Check GitHub webhook delivery status
- **Signature verification failed:** Verify WEBHOOK_SECRET matches in both places
- **Deployment script failing:** Check `/var/log/<project-name>-deploy.log`
- **Permission denied:** Verify sudoers file is correctly configured
