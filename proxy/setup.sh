#!/bin/bash
# Lattice Reverse Proxy — Nginx Setup Script
# Run on Ubuntu/Debian server with Nginx installed

set -e

echo "🔧 Lattice Proxy Setup"
echo "======================"

# Check Nginx
if ! command -v nginx &> /dev/null; then
    echo "Installing Nginx..."
    sudo apt update && sudo apt install -y nginx
fi

# Create directories
sudo mkdir -p /etc/nginx/sites-available
sudo mkdir -p /etc/nginx/sites-enabled
sudo mkdir -p /etc/nginx/ssl
sudo mkdir -p /var/log/nginx/lattice

# Copy config
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
sudo cp "$SCRIPT_DIR/nginx.conf" /etc/nginx/sites-available/lattice

# Enable site
sudo ln -sf /etc/nginx/sites-available/lattice /etc/nginx/sites-enabled/lattice

# Remove default site (optional)
sudo rm -f /etc/nginx/sites-enabled/default

# Generate self-signed cert (replace with real cert later)
if [ ! -f /etc/nginx/ssl/lattice.crt ]; then
    echo "Generating self-signed TLS certificate..."
    sudo openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
        -keyout /etc/nginx/ssl/lattice.key \
        -out /etc/nginx/ssl/lattice.crt \
        -subj "/CN=lattice.security/O=Lattice PQC/C=US"
fi

# Test config
sudo nginx -t

# Reload
sudo systemctl reload nginx
sudo systemctl enable nginx

echo ""
echo "✅ Lattice Proxy configured"
echo "   Config: /etc/nginx/sites-available/lattice"
echo "   SSL:    /etc/nginx/ssl/"
echo ""
echo "⚠️  Replace self-signed cert with Let's Encrypt:"
echo "   sudo apt install certbot python3-certbot-nginx"
echo "   sudo certbot --nginx -d lattice.security"
echo ""
echo "⚠️  Update upstream backend address in nginx.conf"
echo "   Current: 127.0.0.1:8000 (local dev)"
echo "   Production: set to your Railway/Render backend URL"
