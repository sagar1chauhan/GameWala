@echo off
REM Starts the Django API (port 8000) and the React dev server (port 5173) in two windows.
cd /d "%~dp0\.."
start "GameWala API" cmd /k "cd backend && venv\Scripts\activate.bat && python manage.py runserver 0.0.0.0:8000"
start "GameWala Web" cmd /k "cd frontend && npm run dev"
timeout /t 4 >nul
start http://localhost:5173
echo Store: http://localhost:5173   Admin: http://localhost:5173/staff/login   API docs: http://localhost:8000/api/docs/
