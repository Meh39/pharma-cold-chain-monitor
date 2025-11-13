Param(
    [switch]$Simulate
)

Write-Host "Starting core services (Postgres, Adminer, Airflow)" -ForegroundColor Cyan
docker-compose up -d postgres adminer airflow_postgres airflow_redis airflow_webserver airflow_scheduler airflow_worker

Write-Host "Resetting pharma_chain database tables" -ForegroundColor Yellow
docker-compose exec postgres psql -U admin -d pharma_chain -c "TRUNCATE TABLE anomalies, temperature_data, humidity_data, gps_data;"

Write-Host "Launching dashboard on port 5000" -ForegroundColor Cyan
$env:DASHBOARD_PORT = "5000"
$env:SIMULATE = if ($Simulate) { "1" } else { "1" }
Start-Process -NoNewWindow -FilePath "python" -ArgumentList "dashboard\app.py"

Write-Host "Done. Open http://localhost:5000" -ForegroundColor Green