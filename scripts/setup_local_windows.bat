@echo off
REM ============================================================
REM  GameWala - first time local setup on Windows + XAMPP
REM  1) Start Apache+MySQL in XAMPP Control Panel
REM  2) Create database "gamewala" in phpMyAdmin (utf8mb4_unicode_ci)
REM  3) Run this file from the project folder:  scripts\setup_local_windows.bat
REM ============================================================
setlocal
cd /d "%~dp0\.."

if not exist .env (
  copy .env.example .env >nul
  echo Created .env from .env.example - edit DB_PASSWORD if your XAMPP root has a password.
)

cd backend
if not exist venv (
  py -3 -m venv venv || python -m venv venv
)
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt || goto :error

python manage.py makemigrations || goto :error
python manage.py migrate || goto :error
python manage.py setup_gamewala || goto :error
python manage.py seed_demo
python -m pytest tests_pure -q
cd ..

cd frontend
call npm install || goto :error
cd ..

echo.
echo Setup complete. Now run scripts\run_local_windows.bat
echo Demo logins: superadmin / GameWala@2026  (see README for every role)
goto :eof

:error
echo.
echo Setup failed - read the error above. Common fixes are in README.md (Troubleshooting).
exit /b 1
