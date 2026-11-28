@echo off
REM Local (XAMPP) backup: database + media into backups\YYYYMMDD. Schedule with Task Scheduler (daily).
cd /d "%~dp0\.."
for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmm"') do set STAMP=%%i
if not exist backups mkdir backups
set MYSQLDUMP=C:\xampp\mysql\bin\mysqldump.exe
"%MYSQLDUMP%" -u root gamewala > backups\db-%STAMP%.sql
powershell -NoProfile -Command "Compress-Archive -Path backend\media -DestinationPath backups\media-%STAMP%.zip -Force"
echo Backup written to backups\ (restore: C:\xampp\mysql\bin\mysql.exe -u root gamewala ^< backups\db-...sql)
