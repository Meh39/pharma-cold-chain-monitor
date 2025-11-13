from datetime import datetime, timedelta
import pandas as pd
import psycopg2
import os
import json
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.hooks.postgres_hook import PostgresHook

default_args = {
    'owner': 'pharma_chain',
    'depends_on_past': False,
    'start_date': datetime(2025, 1, 1),
    'email_on_failure': False,
    'email_on_retry': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=5),
}

def ingest_temperature_data():
    """Ingest temperature data from CSV to PostgreSQL"""
    csv_path = '/opt/airflow/staging/temperature_data.csv'
    
    if not os.path.exists(csv_path):
        print(f"Temperature CSV file not found at {csv_path}")
        return
    
    try:
        # Read CSV data
        df = pd.read_csv(csv_path)
        
        # Connect to PostgreSQL
        pg_hook = PostgresHook(postgres_conn_id='pharma_postgres')
        conn = pg_hook.get_conn()
        cursor = conn.cursor()
        
        # Insert data
        for _, row in df.iterrows():
            cursor.execute("""
                INSERT INTO temperature_data (timestamp, temperature) 
                VALUES (%s, %s)
                ON CONFLICT DO NOTHING
            """, (row['timestamp'], row['temperature']))
        
        conn.commit()
        cursor.close()
        conn.close()
        
        print(f"✅ Successfully ingested {len(df)} temperature records")
        
    except Exception as e:
        print(f"❌ Error ingesting temperature data: {str(e)}")
        raise

def ingest_humidity_data():
    """Ingest humidity data from CSV to PostgreSQL"""
    csv_path = '/opt/airflow/staging/humidity_data.csv'
    
    if not os.path.exists(csv_path):
        print(f"Humidity CSV file not found at {csv_path}")
        return
    
    try:
        # Read CSV data
        df = pd.read_csv(csv_path)
        
        # Connect to PostgreSQL
        pg_hook = PostgresHook(postgres_conn_id='pharma_postgres')
        conn = pg_hook.get_conn()
        cursor = conn.cursor()
        
        # Insert data
        for _, row in df.iterrows():
            cursor.execute("""
                INSERT INTO humidity_data (timestamp, humidity) 
                VALUES (%s, %s)
                ON CONFLICT DO NOTHING
            """, (row['timestamp'], row['humidity']))
        
        conn.commit()
        cursor.close()
        conn.close()
        
        print(f"✅ Successfully ingested {len(df)} humidity records")
        
    except Exception as e:
        print(f"❌ Error ingesting humidity data: {str(e)}")
        raise

def ingest_gps_data():
    """Ingest GPS data from CSV to PostgreSQL"""
    csv_path = '/opt/airflow/staging/gps_data.csv'
    
    if not os.path.exists(csv_path):
        print(f"GPS CSV file not found at {csv_path}")
        return
    
    try:
        # Read CSV data
        df = pd.read_csv(csv_path)
        
        # Connect to PostgreSQL
        pg_hook = PostgresHook(postgres_conn_id='pharma_postgres')
        conn = pg_hook.get_conn()
        cursor = conn.cursor()
        
        # Insert data
        for _, row in df.iterrows():
            cursor.execute("""
                INSERT INTO gps_data (timestamp, latitude, longitude) 
                VALUES (%s, %s, %s)
                ON CONFLICT DO NOTHING
            """, (row['timestamp'], row['latitude'], row['longitude']))
        
        conn.commit()
        cursor.close()
        conn.close()
        
        print(f"✅ Successfully ingested {len(df)} GPS records")
        
    except Exception as e:
        print(f"❌ Error ingesting GPS data: {str(e)}")
        raise

# Define the DAG
dag = DAG(
    'pharma_data_ingestion',
    default_args=default_args,
    description='Ingest sensor data from CSV files to PostgreSQL',
    schedule_interval=timedelta(minutes=5),  # Run every 5 minutes
    catchup=False,
    tags=['pharma', 'data-ingestion'],
)

# Define tasks
ingest_temperature = PythonOperator(
    task_id='ingest_temperature_data',
    python_callable=ingest_temperature_data,
    dag=dag,
)

ingest_humidity = PythonOperator(
    task_id='ingest_humidity_data',
    python_callable=ingest_humidity_data,
    dag=dag,
)

ingest_gps = PythonOperator(
    task_id='ingest_gps_data',
    python_callable=ingest_gps_data,
    dag=dag,
)

def detect_anomalies():
    """Run threshold-based anomaly detection after data ingestion"""
    try:
        import sys
        sys.path.append('/opt/airflow/anomaly_detection')
        
        from threshold_detector import run_anomaly_detection
        
        print("🔍 Running anomaly detection...")
        result = run_anomaly_detection()
        
        if result == 'ALERT':
            print("⚠️ ANOMALIES DETECTED - Check logs for details")
        elif result == 'NORMAL':
            print("✅ No anomalies detected - all parameters normal")
        else:
            print("❌ Anomaly detection failed")
            
        print(f"Anomaly detection completed with status: {result}")
        
    except Exception as e:
        print(f"❌ Error during anomaly detection: {str(e)}")
        raise

# Define anomaly detection task
detect_anomalies_task = PythonOperator(
    task_id='detect_anomalies',
    python_callable=detect_anomalies,
    dag=dag,
)

# Set task dependencies (run all ingestion tasks in parallel, then anomaly detection)
ingest_temperature >> detect_anomalies_task
ingest_humidity >> detect_anomalies_task
ingest_gps >> detect_anomalies_task

def ingest_inventory():
    csv_path = '/opt/airflow/staging/inventory.csv'
    if not os.path.exists(csv_path):
        print(f'Inventory CSV file not found at {csv_path}')
        return
    df = pd.read_csv(csv_path)
    pg_hook = PostgresHook(postgres_conn_id='pharma_postgres')
    conn = pg_hook.get_conn()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS inventory (
            item_id TEXT,
            warehouse_id TEXT,
            timestamp TIMESTAMP,
            qty INT,
            on_order INT,
            PRIMARY KEY(item_id, warehouse_id, timestamp)
        )
    """)
    for _, row in df.iterrows():
        cursor.execute(
            """
            INSERT INTO inventory (item_id, warehouse_id, timestamp, qty, on_order)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT DO NOTHING
            """,
            (row['item_id'], row['warehouse_id'], row['timestamp'], int(row['qty']), int(row['on_order']))
        )
    conn.commit()
    cursor.close()
    conn.close()
    print(f'✅ Ingested {len(df)} inventory records')

def detect_stockouts():
    csv_path = '/opt/airflow/staging/inventory.csv'
    outbox_dir = '/opt/airflow/staging/outbox'
    json_path = os.path.join(outbox_dir, 'stockout_alerts.json')
    txt_path = os.path.join(outbox_dir, 'send_alerts.txt')
    os.makedirs(outbox_dir, exist_ok=True)
    if not os.path.exists(csv_path):
        print(f'Inventory CSV file not found at {csv_path}')
        with open(json_path, 'w') as f:
            json.dump([], f)
        return
    df = pd.read_csv(csv_path)
    alerts = []
    threshold = 1
    for _, r in df.iterrows():
        if int(r['qty']) <= threshold and int(r['on_order']) == 0:
            alerts.append({
                'item_id': r['item_id'],
                'warehouse_id': r['warehouse_id'],
                'timestamp': r['timestamp'],
                'qty': int(r['qty']),
                'on_order': int(r['on_order']),
                'status': 'STOCKOUT'
            })
    with open(json_path, 'w') as f:
        json.dump(alerts, f)
    if alerts:
        with open(txt_path, 'a') as f:
            now = datetime.utcnow().isoformat()
            for a in alerts:
                f.write(f"[{now}] STOCKOUT {a['item_id']} {a['warehouse_id']} qty={a['qty']}\n")
    print(f'✅ Stockout alerts: {len(alerts)}')

ingest_inventory_task = PythonOperator(
    task_id='ingest_inventory',
    python_callable=ingest_inventory,
    dag=dag,
)

detect_stockouts_task = PythonOperator(
    task_id='detect_stockouts',
    python_callable=detect_stockouts,
    dag=dag,
)

ingest_inventory_task >> detect_stockouts_task