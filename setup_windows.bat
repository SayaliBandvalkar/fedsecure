@echo off
echo ========================================
echo  FedSecure - Privacy-Preserving IDS
echo  Setup Script (Windows)
echo ========================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.10+ from https://python.org
    pause
    exit /b 1
)

echo [1/5] Creating virtual environment...
python -m venv venv
call venv\Scripts\activate.bat

echo [2/5] Installing dependencies...
pip install -r requirements.txt

:: PostgreSQL settings
if not exist .env (
    copy .env.example .env >nul
    echo.
    echo [ACTION NEEDED] Created .env from .env.example.
    echo Edit .env and set DATABASE_URL to your PostgreSQL user, password and database,
    echo create the database in pgAdmin or with: createdb -U postgres fedsecure
    echo then run this script again.
    pause
    exit /b 1
)

echo [3/5] Running database migrations...
python manage.py migrate
python manage.py collectstatic --noinput

echo [4/5] Seeding demo data...
python manage.py seed_data

echo [5/5] Starting server...
echo.
echo ========================================
echo  FedSecure is running!
echo  Open: http://127.0.0.1:8000/
echo  Admin: admin / admin123   (sign in at http://127.0.0.1:8000/admin/login/)
echo  Analyst: analyst / analyst123
echo ========================================
echo.
python manage.py runserver
pause
