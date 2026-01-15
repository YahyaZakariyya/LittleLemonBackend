#!/bin/bash
# Deployment script for LittleLemon
# This script is triggered by GitHub webhooks when code is pushed to main

set -e

PROJECT_DIR="/home/anonymous/mattab-projects/LittleLemonBackend"
STATIC_DIR="/var/www/littlelemon/static"
LOG_FILE="/var/log/littlelemon-deploy.log"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

cd "$PROJECT_DIR"

log "Starting deployment..."

# Pull latest changes
log "Pulling latest code from main..."
git fetch origin
git reset --hard origin/main

# Install dependencies
log "Installing dependencies..."
/home/anonymous/.local/bin/pipenv install

# Run migrations
log "Running migrations..."
/home/anonymous/.local/bin/pipenv run python manage.py migrate --noinput

# Collect static files
log "Collecting static files..."
/home/anonymous/.local/bin/pipenv run python manage.py collectstatic --noinput

# Update static files in /var/www
log "Updating static files in $STATIC_DIR..."
sudo cp -r "$PROJECT_DIR/staticfiles/"* "$STATIC_DIR/"
sudo chown -R www-data:www-data "$STATIC_DIR"

# Restart Gunicorn
log "Restarting application..."
sudo systemctl restart littlelemon

log "Deployment completed successfully!"
