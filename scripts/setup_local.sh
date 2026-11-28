#!/usr/bin/env bash
# Linux / macOS first-time setup.  Usage: ./scripts/setup_local.sh   (DB_ENGINE=sqlite in .env for a no-MySQL start)
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || { cp .env.example .env; echo "Created .env – edit DB settings if needed."; }
cd backend
python3 -m venv venv
. venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
python manage.py makemigrations
python manage.py migrate
python manage.py setup_gamewala
python manage.py seed_demo
python -m pytest tests_pure -q
python manage.py test core.tests
cd ../frontend
npm install
echo
echo "Done. Run:  (cd backend && . venv/bin/activate && python manage.py runserver)  and  (cd frontend && npm run dev)"
