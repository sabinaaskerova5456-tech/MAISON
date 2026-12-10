@echo off
setlocal
cd /d "%~dp0"

python -c "import django,rest_framework,rest_framework_simplejwt,drf_spectacular,corsheaders,dj_database_url,decouple,psycopg,whitenoise,gunicorn"
if errorlevel 1 (
    python -m pip install -r requirements.txt
    if errorlevel 1 exit /b 1
)

python manage.py migrate --noinput
if errorlevel 1 exit /b 1
python manage.py seed_maison
if errorlevel 1 exit /b 1
python manage.py runserver
