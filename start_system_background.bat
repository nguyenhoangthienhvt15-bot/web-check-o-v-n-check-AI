@echo off
title Khoi dong he thong SYNAPES AUDIT chay cuc bo
echo Dang khoi dong Docker Containers cho SYNAPES AUDIT...

set "PATH=C:\Users\84364\AppData\Local\Programs\DockerDesktop\resources\bin;%PATH%"
cd /d "C:\Users\84364\.gemini\antigravity\scratch\academic-checker-system"

docker compose up -d
timeout /t 3 /nobreak >nul

echo.
echo =====================================================================
echo  HE THONG SYNAPES AUDIT DA DUOC KHOI CHAY TREN MAY CUC BO!
echo  Dia chi truy cap cuc bo: http://localhost:8000
echo =====================================================================
echo.
pause
