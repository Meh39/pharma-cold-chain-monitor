#!/usr/bin/env python3
"""
Direct data ingestion script for testing without Docker
This script ingests CSV data directly into PostgreSQL
"""

import pandas as pd
import psycopg2
import os
from datetime import datetime

def create_connection():
    """Create connection to PostgreSQL database"""
    try:
        conn = psycopg2.connect(
            host="localhost",
            database="pharma_chain",
            user="admin",
            password="admin123",
            port="5432"
        )
        return conn
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return None

def ingest_temperature_data(conn):
    """Ingest temperature data from CSV"""
    csv_path = "staging/temperature_data.csv"
    
    if not os.path.exists(csv_path):
        print(f"Temperature CSV not found at {csv_path}")
        return
    
    try:
        df = pd.read_csv(csv_path)
        cursor = conn.cursor()
        
        for _, row in df.iterrows():
            cursor.execute("""
                INSERT INTO temperature_data (timestamp, temperature) 
                VALUES (%s, %s)
                ON CONFLICT DO NOTHING
            """, (row['timestamp'], row['temperature']))
        
        conn.commit()
        cursor.close()
        print(f"✅ Ingested {len(df)} temperature records")
        
    except Exception as e:
        print(f"❌ Temperature ingestion failed: {e}")
        conn.rollback()

def ingest_humidity_data(conn):
    """Ingest humidity data from CSV"""
    csv_path = "staging/humidity_data.csv"
    
    if not os.path.exists(csv_path):
        print(f"Humidity CSV not found at {csv_path}")
        return
    
    try:
        df = pd.read_csv(csv_path)
        cursor = conn.cursor()
        
        for _, row in df.iterrows():
            cursor.execute("""
                INSERT INTO humidity_data (timestamp, humidity) 
                VALUES (%s, %s)
                ON CONFLICT DO NOTHING
            """, (row['timestamp'], row['humidity']))
        
        conn.commit()
        cursor.close()
        print(f"✅ Ingested {len(df)} humidity records")
        
    except Exception as e:
        print(f"❌ Humidity ingestion failed: {e}")
        conn.rollback()

def ingest_gps_data(conn):
    """Ingest GPS data from CSV"""
    csv_path = "staging/gps_data.csv"
    
    if not os.path.exists(csv_path):
        print(f"GPS CSV not found at {csv_path}")
        return
    
    try:
        df = pd.read_csv(csv_path)
        cursor = conn.cursor()
        
        for _, row in df.iterrows():
            cursor.execute("""
                INSERT INTO gps_data (timestamp, latitude, longitude) 
                VALUES (%s, %s, %s)
                ON CONFLICT DO NOTHING
            """, (row['timestamp'], row['latitude'], row['longitude']))
        
        conn.commit()
        cursor.close()
        print(f"✅ Ingested {len(df)} GPS records")
        
    except Exception as e:
        print(f"❌ GPS ingestion failed: {e}")
        conn.rollback()

def verify_data(conn):
    """Verify data was ingested correctly"""
    try:
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM temperature_data")
        temp_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM humidity_data")
        humidity_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM gps_data")
        gps_count = cursor.fetchone()[0]
        
        cursor.close()
        
        print(f"📊 Database contents:")
        print(f"   Temperature records: {temp_count}")
        print(f"   Humidity records: {humidity_count}")
        print(f"   GPS records: {gps_count}")
        
        return temp_count, humidity_count, gps_count
        
    except Exception as e:
        print(f"❌ Data verification failed: {e}")
        return 0, 0, 0

def main():
    """Main function to run the data ingestion"""
    print("🚀 Starting Pharma Cold Chain Data Ingestion")
    print("=" * 50)
    
    # Create database connection
    conn = create_connection()
    if not conn:
        print("❌ Failed to connect to database. Please ensure PostgreSQL is running.")
        print("💡 You can install PostgreSQL locally or use Docker.")
        return
    
    try:
        # Ingest data from all CSV files
        print("📥 Ingesting temperature data...")
        ingest_temperature_data(conn)
        
        print("📥 Ingesting humidity data...")
        ingest_humidity_data(conn)
        
        print("📥 Ingesting GPS data...")
        ingest_gps_data(conn)
        
        # Verify the data
        print("🔍 Verifying ingested data...")
        verify_data(conn)
        
        print("\n✅ Data ingestion completed successfully!")
        print("🌐 You can now view the data in:")
        print("   - PostgreSQL database: pharma_chain")
        print("   - Adminer: http://localhost:8080")
        print("   - Flask Dashboard: http://localhost:5000")
        
    except Exception as e:
        print(f"❌ Data ingestion failed: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    main()