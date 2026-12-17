@echo off
chcp 65001 >nul
setlocal

echo [1/4] Install dependencies (if needed)...
python -m pip install -r requirements.txt
if errorlevel 1 goto :err

echo [2/4] Calculate metrics...
python scripts\calc_metrics.py
if errorlevel 1 goto :err

echo [3/4] Export charts...
python scripts\export_charts.py
if errorlevel 1 goto :err

echo [4/4] Build dashboard...
python scripts\build_dashboard.py
if errorlevel 1 goto :err

echo.
echo DONE. Open output\dashboard.html in your browser.
echo Metrics: output\metrics_summary.json
echo Report:  output\Kursovaya_Analiz_obyavleniy_Avito_BigData.docx
exit /b 0

:err
echo.
echo ERROR. See messages above.
exit /b 1
