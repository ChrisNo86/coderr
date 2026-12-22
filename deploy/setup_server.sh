#!/usr/bin/env bash
# One-time (and repeatable) setup of the Coderr demo on an Ubuntu/Debian VM:
# Nginx serves the frontend and proxies /api/ and /admin/ to Gunicorn,
# Supervisor keeps Gunicorn running, Let's Encrypt provides HTTPS.
#
# Usage on the server (as root):
#   bash setup_server.sh <domain> <letsencrypt-email>
# The frontend files must be uploaded to /var/www/coderr/frontend first.
set -euo pipefail

DOMAIN="${1:?Domain missing, e.g. christian-noack.developerakademie.org}"
EMAIL="${2:?E-mail for Letsencrypt e-mail missing}"
APP_DIR=/var/www/coderr
BACKEND="$APP_DIR/backend"
VENV="$APP_DIR/venv"
ENV_FILE=/etc/coderr.env
REPO=https://github.com/ChrisNo86/coderr.git

install_packages() {
    apt-get update
    apt-get install -y python3-venv python3-pip nginx supervisor git \
        certbot python3-certbot-nginx
}

fetch_code() {
    mkdir -p "$APP_DIR/frontend"
    if [ -d "$BACKEND/.git" ]; then
        # The folder belongs to www-data after the first run.
        git config --global --add safe.directory "$BACKEND"
        git -C "$BACKEND" pull --ff-only
    else
        git clone "$REPO" "$BACKEND"
    fi
    python3 -m venv "$VENV"
    "$VENV/bin/pip" install --upgrade pip
    "$VENV/bin/pip" install -r "$BACKEND/requirements.txt"
}

write_env_file() {
    if [ ! -f "$ENV_FILE" ]; then
        local secret
        secret="$("$VENV/bin/python" -c 'import secrets; print(secrets.token_urlsafe(50))')"
        cat > "$ENV_FILE" <<ENV
DJANGO_SECRET_KEY=$secret
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=$DOMAIN
CORS_ALLOWED_ORIGINS=https://$DOMAIN
ENV
    fi
    # The demo VM has very little CPU time: fewer hash rounds keep logins fast.
    grep -q '^DJANGO_PBKDF2_ITERATIONS=' "$ENV_FILE" \
        || echo "DJANGO_PBKDF2_ITERATIONS=30000" >> "$ENV_FILE"
    # Gunicorn runs as www-data and must be able to read the settings.
    chown root:www-data "$ENV_FILE"
    chmod 640 "$ENV_FILE"
    cat > "$APP_DIR/manage.sh" <<SCRIPT
#!/usr/bin/env bash
# Runs manage.py with the production environment.
set -a; . $ENV_FILE; set +a
cd $BACKEND && exec $VENV/bin/python manage.py "\$@"
SCRIPT
    chmod 700 "$APP_DIR/manage.sh"
}

prepare_django() {
    "$APP_DIR/manage.sh" migrate --noinput
    "$APP_DIR/manage.sh" create_guest_users
    "$APP_DIR/manage.sh" seed_demo_data
    "$APP_DIR/manage.sh" collectstatic --noinput
    mkdir -p "$BACKEND/media"
    chown -R www-data:www-data "$BACKEND/db.sqlite3" "$BACKEND/media"
    chown www-data:www-data "$BACKEND"
}

configure_supervisor() {
    cat > /etc/supervisor/conf.d/coderr.conf <<CONF
[program:coderr]
command=/bin/bash -c 'set -a; . $ENV_FILE; set +a; exec $VENV/bin/gunicorn core.wsgi:application --bind 127.0.0.1:8000 --workers 3'
directory=$BACKEND
user=www-data
autostart=true
autorestart=true
stdout_logfile=/var/log/coderr.log
redirect_stderr=true
CONF
    # The supervisor daemon is not always started right after installation.
    systemctl enable --now supervisor 2>/dev/null || service supervisor start || true
    sleep 2
    supervisorctl reread
    supervisorctl update
    supervisorctl restart coderr
}

configure_nginx() {
    local cert_dir="/etc/letsencrypt/live/$DOMAIN"
    cat > /etc/nginx/sites-available/coderr <<NGINX
# Plain HTTP: certificate renewal and redirect to HTTPS
server {
    listen 80;
    server_name $DOMAIN;

    location /.well-known/acme-challenge/ {
        root /var/www/html;
    }

    location / {
        return 301 https://\$host\$request_uri;
    }
}

# HTTPS: frontend, API, admin, static and media files
server {
    listen 443 ssl http2;
    server_name $DOMAIN;
    client_max_body_size 10M;

    ssl_certificate $cert_dir/fullchain.pem;
    ssl_certificate_key $cert_dir/privkey.pem;

    root $APP_DIR/frontend;
    index index.html;

    # Never serve hidden files such as .git
    location ~ /\. {
        deny all;
    }

    location / {
        try_files \$uri \$uri/ =404;
    }

    location ~ ^/(api|admin)/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host \$host;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
    }

    location /static/ {
        alias $BACKEND/staticfiles/;
    }

    location /media/ {
        alias $BACKEND/media/;
    }
}
NGINX
    # Nginx (www-data) must be able to read the uploaded frontend files.
    chmod -R u=rwX,go=rX "$APP_DIR/frontend"
    ln -sf /etc/nginx/sites-available/coderr /etc/nginx/sites-enabled/coderr
    rm -f /etc/nginx/sites-enabled/default
    nginx -t
    # Some VMs run without systemd, so reload Nginx directly.
    nginx -s reload 2>/dev/null || service nginx reload || nginx
}

enable_https() {
    # The Developer Akademie VM already comes with a certificate.
    if [ -d "/etc/letsencrypt/live/$DOMAIN" ]; then
        echo "Using existing certificate for $DOMAIN"
        return
    fi
    certbot certonly --webroot -w /var/www/html -d "$DOMAIN" \
        --non-interactive --agree-tos -m "$EMAIL"
    nginx -s reload 2>/dev/null || service nginx reload
}

install_packages
fetch_code
write_env_file
prepare_django
configure_supervisor
enable_https
configure_nginx
echo "Done: https://$DOMAIN"
