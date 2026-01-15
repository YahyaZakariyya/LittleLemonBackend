#!/usr/bin/env python3
"""
GitHub Webhook Listener for Auto-Deployment

This script listens for GitHub push events and triggers deployment
when changes are pushed to the main branch.

Usage:
    python webhook_listener.py

Configuration:
    Set WEBHOOK_SECRET environment variable to match GitHub webhook secret
"""

import hashlib
import hmac
import os
import subprocess
import logging
from http.server import HTTPServer, BaseHTTPRequestHandler
import json

# Configuration
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "your-webhook-secret-here")
DEPLOY_SCRIPT = "/home/anonymous/mattab-projects/LittleLemonBackend/scripts/deploy.sh"
ALLOWED_BRANCH = "refs/heads/main"
PORT = 9000

# Logging setup
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/webhook-listener.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def verify_signature(payload: bytes, signature: str) -> bool:
    """Verify GitHub webhook signature"""
    if not signature:
        return False

    expected = 'sha256=' + hmac.new(
        WEBHOOK_SECRET.encode(),
        payload,
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(expected, signature)


class WebhookHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != '/webhook':
            self.send_response(404)
            self.end_headers()
            return

        # Read payload
        content_length = int(self.headers.get('Content-Length', 0))
        payload = self.rfile.read(content_length)

        # Verify signature
        signature = self.headers.get('X-Hub-Signature-256', '')
        if not verify_signature(payload, signature):
            logger.warning("Invalid webhook signature")
            self.send_response(401)
            self.end_headers()
            self.wfile.write(b'Invalid signature')
            return

        # Parse event
        event = self.headers.get('X-GitHub-Event', '')

        if event != 'push':
            logger.info(f"Ignoring event: {event}")
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'Event ignored')
            return

        # Parse payload
        try:
            data = json.loads(payload)
        except json.JSONDecodeError:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b'Invalid JSON')
            return

        # Check branch
        ref = data.get('ref', '')
        if ref != ALLOWED_BRANCH:
            logger.info(f"Ignoring push to branch: {ref}")
            self.send_response(200)
            self.end_headers()
            self.wfile.write(f'Ignored push to {ref}'.encode())
            return

        # Get commit info
        pusher = data.get('pusher', {}).get('name', 'unknown')
        commits = data.get('commits', [])
        commit_count = len(commits)

        logger.info(f"Received push from {pusher} with {commit_count} commit(s)")

        # Trigger deployment
        try:
            logger.info("Starting deployment...")
            result = subprocess.run(
                ['bash', DEPLOY_SCRIPT],
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )

            if result.returncode == 0:
                logger.info("Deployment successful!")
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'Deployment successful')
            else:
                logger.error(f"Deployment failed: {result.stderr}")
                self.send_response(500)
                self.end_headers()
                self.wfile.write(f'Deployment failed: {result.stderr}'.encode())

        except subprocess.TimeoutExpired:
            logger.error("Deployment timed out")
            self.send_response(500)
            self.end_headers()
            self.wfile.write(b'Deployment timed out')
        except Exception as e:
            logger.error(f"Deployment error: {e}")
            self.send_response(500)
            self.end_headers()
            self.wfile.write(f'Deployment error: {str(e)}'.encode())

    def log_message(self, format, *args):
        """Override to use our logger"""
        logger.info("%s - %s", self.address_string(), format % args)


def main():
    server = HTTPServer(('0.0.0.0', PORT), WebhookHandler)
    logger.info(f"Webhook listener started on port {PORT}")
    logger.info(f"Listening for pushes to {ALLOWED_BRANCH}")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        server.shutdown()


if __name__ == '__main__':
    main()
