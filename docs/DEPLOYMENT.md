# VPS deployment (Ubuntu 22.04 / 24.04, 2 GB RAM+)

## 1. Packages
```bash
sudo apt update && sudo apt install -y python3-venv python3-dev nginx mysql-server redis-server git certbot python3-certbot-nginx fonts-dejavu-core
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash - && sudo apt install -y nodejs
```

## 2. Database (least-privilege user)
```sql
sudo mysql
CREATE DATABASE gamewala CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'gamewala'@'localhost' IDENTIFIED BY 'STRONG_PASSWORD';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES, DROP ON gamewala.* TO 'gamewala'@'localhost';
FLUSH PRIVILEGES;
```

## 3. Code + env
```bash
sudo adduser --system --group --home /opt/gamewala gamewala
sudo -u gamewala git clone <repo> /opt/gamewala/app      # or unzip gamewala-project.zip
cd /opt/gamewala/app && sudo -u gamewala cp .env.example .env && sudo -u gamewala nano .env
```
Production `.env` essentials:
```
DJANGO_DEBUG=0
DJANGO_SECRET_KEY=<50+ random chars>
FIELD_ENCRYPTION_KEY=<Fernet key>
DJANGO_ALLOWED_HOSTS=gamewala.in,www.gamewala.in
FRONTEND_URL=https://gamewala.in
BACKEND_URL=https://gamewala.in
CSRF_TRUSTED_ORIGINS=https://gamewala.in,https://www.gamewala.in
CORS_ALLOWED_ORIGINS=https://gamewala.in
DB_ENGINE=mysql  DB_USER=gamewala  DB_PASSWORD=...  XAMPP_MARIADB_COMPAT=0
CELERY_EAGER=0  REDIS_URL=redis://127.0.0.1:6379/0
MEDIA_ROOT=/opt/gamewala/media
```
`chmod 600 .env`.

## 4. Backend
```bash
cd backend && python3 -m venv venv && . venv/bin/activate && pip install -r requirements.txt
python manage.py migrate          # commit the generated migrations from your local first run
python manage.py setup_gamewala --owner-username owner --owner-password '<strong>' --owner-email you@mail.com
python manage.py collectstatic --noinput
python manage.py check --deploy
```

## 5. systemd services
`/etc/systemd/system/gamewala.service`
```ini
[Unit]
Description=GameWala API
After=network.target mysql.service redis-server.service
[Service]
User=gamewala
WorkingDirectory=/opt/gamewala/app/backend
EnvironmentFile=/opt/gamewala/app/.env
ExecStart=/opt/gamewala/app/backend/venv/bin/gunicorn config.wsgi:application -b 127.0.0.1:8000 -w 3 --timeout 60
Restart=always
[Install]
WantedBy=multi-user.target
```
`gamewala-celery.service` – same with `ExecStart=.../venv/bin/celery -A config worker -l info`
`gamewala-beat.service` – same with `ExecStart=.../venv/bin/celery -A config beat -l info`
```bash
sudo systemctl daemon-reload && sudo systemctl enable --now gamewala gamewala-celery gamewala-beat
```

## 6. Frontend + nginx
```bash
cd /opt/gamewala/app/frontend && npm ci || npm install && npm run build
sudo mkdir -p /var/www/gamewala && sudo cp -r dist/* /var/www/gamewala/
```
Use `docker/nginx.conf` as the template: change `root` to `/var/www/gamewala`, `proxy_pass http://127.0.0.1:8000`,
`alias /opt/gamewala/media/;`, `server_name gamewala.in www.gamewala.in;`, `location /static/ { alias /opt/gamewala/app/backend/staticfiles/; }`.
```bash
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d gamewala.in -d www.gamewala.in      # free SSL, auto-renews
```

## 7. Backups
```bash
sudo -u gamewala crontab -e
30 2 * * * BACKUP_DIR=/opt/gamewala/backups /opt/gamewala/app/scripts/backup.sh >> /opt/gamewala/backup.log 2>&1
```
Copy backups off the server weekly (e.g. rclone to Google Drive). Restore steps are at the top of `scripts/backup.sh`.

## 8. Updates
```bash
cd /opt/gamewala/app && git pull     # or upload the new zip
cd backend && . venv/bin/activate && pip install -r requirements.txt && python manage.py migrate && python manage.py collectstatic --noinput
cd ../frontend && npm install && npm run build && sudo cp -r dist/* /var/www/gamewala/
sudo systemctl restart gamewala gamewala-celery gamewala-beat
```
Avoid editing code directly on the server – build locally, then deploy, so local and live code stay identical.

## 9. Security checklist
HTTPS only (HSTS on), `DJANGO_DEBUG=0`, strong SECRET_KEY + FIELD_ENCRYPTION_KEY, firewall `ufw allow OpenSSH,'Nginx Full'`,
MySQL bound to localhost, `.env` 600, Super Admin 2FA on, change all demo passwords / run `remove_demo`, keep `pip`/`npm` packages updated.
