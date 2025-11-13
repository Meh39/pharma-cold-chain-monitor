# Pharma Cold Chain Monitoring System

This project demonstrates a hub-and-spoke ELT pipeline for pharma cold chain monitoring with real-time dashboarding and alerting. It uses a central Postgres hub, Airflow orchestration, and a Flask dashboard. Telemetry and inventory spokes feed the hub; detection tasks write alerts to an outbox consumed by the UI.

## Architecture

- Hub-and-Spoke + ELT
  - Hub: `Postgres` stores ingested telemetry and inventory data
  - Spokes: CSV sources in `staging/` (temperature, humidity, GPS, inventory)
  - Orchestration: `Airflow` schedules ingestion and detection
  - Outbox: Alerts written to `staging/outbox/` for decoupled consumption
- Components
  - `Postgres` (DB), `Adminer` (DB UI), `Airflow` (webserver/scheduler/worker), `Flask` dashboard

## Prerequisites

- Windows with PowerShell
- Docker Desktop installed and running
- Python 3.11+ (optional if running dashboard locally; containers cover services)

## Quick Start (Windows, VS Code Terminal)

1. Navigate to the project root:
   - `cd d:\assignment\SDE\majorProject\pharma cold chian moniotr\pharma cold chian moniotr`
2. Start everything (containers + dashboard + DB reset):
   - `.\u007bstart.ps1` or `powershell -ExecutionPolicy Bypass -File .\start.ps1`
3. Open services:
   - Dashboard: `http://localhost:5000/`
   - Airflow UI: `http://localhost:8081/`
   - Adminer: `http://localhost:8080/`
4. Trigger the pipeline:
   - In Airflow, trigger the `pharma_data_ingestion` DAG
5. Validate alerts:
   - Vehicle Alerts table updates from `/api/recent_alerts`
   - Stockout Alerts table reads `staging/outbox/stockout_alerts.json`

## Manual Launch (alternative)

- Start containers:
  - `docker-compose up -d`
- Reset DB tables (clean session):
  - `docker-compose exec postgres psql -U admin -d pharma_chain -c "TRUNCATE TABLE anomalies, temperature_data, humidity_data, gps_data;"`
- Run dashboard locally:
  - Activate venv (optional): `.\u007bsdeMajorProject\Scripts\activate`
  - Ensure deps: `pip install -r requirements.txt`
  - Start: `python dashboard\app.py`

## Data & Alerts

- Input CSVs (host): `staging/temperature_data.csv`, `staging/humidity_data.csv`, `staging/gps_data.csv`, `staging/inventory.csv`
- Airflow reads these via container paths: `/opt/airflow/staging/*.csv`
- Alerts (outbox):
  - `staging/outbox/stockout_alerts.json` (structured stockouts from DAG)
  - `staging/outbox/send_alerts.txt` (append-only lines from actions/detector)

## Repository Structure

```
pharma cold chian moniotr/
├── airflow/
│   ├── dags/
│   │   ├── pharma_data_ingestion.py
│   │   └── pharma_data_ingestion.py.bak.2025-11-13
│   └── logs/
├── anomaly_detection/
│   ├── threshold_detector.py
│   └── ml_detector.py
├── dashboard/
│   ├── app.py
│   ├── app_postgres.py
│   ├── templates/index.html
│   └── static/{js,css}
├── data_generators/
│   ├── temperature_generator.py
│   ├── humidity_generator.py
│   └── gps_generator.py
├── staging/
│   ├── temperature_data.csv
│   ├── humidity_data.csv
│   ├── gps_data.csv
│   ├── inventory.csv
│   └── outbox/{send_alerts.txt, stockout_alerts.json}
├── docker-compose.yml
├── docker-compose.override.yml
├── schema.sql
├── requirements.txt
├── requirements.noairflow.txt
└── start.ps1
```

## Airflow DAG Overview

- DAG: `pharma_data_ingestion`
- Ingestion tasks (CSV → Postgres): temperature, humidity, GPS
- Detection: threshold-based telemetry anomalies
- Inventory spoke: ingest inventory CSV and detect stockouts
- Idempotent operations: `CREATE TABLE IF NOT EXISTS`, `ON CONFLICT DO NOTHING`

## Configuration

- Dashboard env vars (optional):
  - `DASHBOARD_PORT` (default `5000`)
  - `SIMULATE=1` enables demo vehicle simulation
- Airflow Postgres connection id: `pharma_postgres`

## Common Tasks

- Stop everything:
  - `docker-compose down`
  - `Get-Process python -ErrorAction SilentlyContinue | Stop-Process -Force`
- Check service status:
  - `docker-compose ps`
  - Airflow health: `http://localhost:8081/health`

## Troubleshooting

- PowerShell execution policy blocks scripts:
  - `powershell -ExecutionPolicy Bypass -File .\start.ps1` or `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force`
- Dashboard fails with `No Python at ...Python311\python.exe`:
  - Activate venv: `.\u007bsdeMajorProject\Scripts\activate`, then re-run `.\u007bstart.ps1`
  - Or install deps: `pip install -r requirements.txt`
- Missing Flask or dependencies:
  - `pip install -r requirements.txt`
- Airflow connection errors:
  - Verify `pharma_postgres` in Airflow Connections points to `postgres:5432`, db `pharma_chain`, user `admin`, pass `admin123`
- View logs:
  - Airflow UI task logs, or `airflow/logs/`
  - Docker: `docker-compose logs SERVICE`

## Deploying to GitHub

- Include the full project directory (excluding large logs)
- Recommended `.gitignore` entries: `airflow/logs/`, `__pycache__/`, `*.pyc`, `staging/outbox/*.json`, `staging/outbox/*.txt`, `sdeMajorProject/`
- Document prerequisites and Quick Start in this README