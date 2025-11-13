#!/usr/bin/env python3
"""
Threshold-based Anomaly Detection for Pharma Cold Chain Monitoring
Detects temperature and humidity anomalies based on predefined thresholds
"""

import psycopg2
import logging
from datetime import datetime
import os
from typing import List, Dict, Any

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Database connection parameters
DB_CONFIG = {
    'host': 'localhost',
    'database': 'pharma_chain',
    'user': 'admin',
    'password': 'admin123',
    'port': 5432
}

# Anomaly thresholds
TEMP_MIN = 2.0  # °C
TEMP_MAX = 8.0  # °C
HUMIDITY_MIN = 40.0  # %
HUMIDITY_MAX = 70.0  # %

def get_db_connection():
    """Create a database connection"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        return conn
    except Exception as e:
        logger.error(f"Error connecting to database: {e}")
        raise

def get_latest_sensor_data(conn) -> Dict[str, Any]:
    """Get the latest sensor data from all tables"""
    try:
        cursor = conn.cursor()
        
        # Get latest temperature data
        cursor.execute("""
            SELECT timestamp, temperature 
            FROM temperature_data 
            ORDER BY timestamp DESC 
            LIMIT 1
        """)
        temp_data = cursor.fetchone()
        
        # Get latest humidity data
        cursor.execute("""
            SELECT timestamp, humidity 
            FROM humidity_data 
            ORDER BY timestamp DESC 
            LIMIT 1
        """)
        humidity_data = cursor.fetchone()
        
        # Get latest GPS data
        cursor.execute("""
            SELECT timestamp, latitude, longitude 
            FROM gps_data 
            ORDER BY timestamp DESC 
            LIMIT 1
        """)
        gps_data = cursor.fetchone()
        
        cursor.close()
        
        return {
            'temperature': {
                'timestamp': temp_data[0] if temp_data else None,
                'value': temp_data[1] if temp_data else None
            },
            'humidity': {
                'timestamp': humidity_data[0] if humidity_data else None,
                'value': humidity_data[1] if humidity_data else None
            },
            'gps': {
                'timestamp': gps_data[0] if gps_data else None,
                'latitude': gps_data[1] if gps_data else None,
                'longitude': gps_data[2] if gps_data else None
            }
        }
        
    except Exception as e:
        logger.error(f"Error fetching sensor data: {e}")
        raise

def detect_anomalies(sensor_data: Dict[str, Any]) -> Dict[str, Any]:
    """Detect anomalies based on thresholds"""
    anomalies = {
        'temperature_anomaly': False,
        'humidity_anomaly': False,
        'status': 'NORMAL',
        'alerts': []
    }
    
    # Check temperature anomaly
    temp_value = sensor_data['temperature']['value']
    if temp_value is not None:
        if temp_value < TEMP_MIN or temp_value > TEMP_MAX:
            anomalies['temperature_anomaly'] = True
            anomalies['status'] = 'ALERT'
            if temp_value < TEMP_MIN:
                anomalies['alerts'].append(f"Temperature too low: {temp_value}°C (min: {TEMP_MIN}°C)")
            else:
                anomalies['alerts'].append(f"Temperature too high: {temp_value}°C (max: {TEMP_MAX}°C)")
    
    # Check humidity anomaly
    humidity_value = sensor_data['humidity']['value']
    if humidity_value is not None:
        if humidity_value < HUMIDITY_MIN or humidity_value > HUMIDITY_MAX:
            anomalies['humidity_anomaly'] = True
            anomalies['status'] = 'ALERT'
            if humidity_value < HUMIDITY_MIN:
                anomalies['alerts'].append(f"Humidity too low: {humidity_value}% (min: {HUMIDITY_MIN}%)")
            else:
                anomalies['alerts'].append(f"Humidity too high: {humidity_value}% (max: {HUMIDITY_MAX}%)")
    
    return anomalies

def save_anomaly_to_db(conn, sensor_data: Dict[str, Any], anomalies: Dict[str, Any]) -> bool:
    """Save detected anomaly to database"""
    try:
        cursor = conn.cursor()
        
        # Use the most recent timestamp from available data
        timestamp = None
        if sensor_data['temperature']['timestamp']:
            timestamp = sensor_data['temperature']['timestamp']
        elif sensor_data['humidity']['timestamp']:
            timestamp = sensor_data['humidity']['timestamp']
        elif sensor_data['gps']['timestamp']:
            timestamp = sensor_data['gps']['timestamp']
        
        if not timestamp:
            logger.warning("No timestamp available for anomaly record")
            return False
        
        # Insert anomaly record
        cursor.execute("""
            INSERT INTO anomalies (vehicle_id, timestamp, temperature, humidity, latitude, longitude, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT DO NOTHING
        """, (
            'V001',  # Default vehicle ID
            timestamp,
            sensor_data['temperature']['value'],
            sensor_data['humidity']['value'],
            sensor_data['gps']['latitude'],
            sensor_data['gps']['longitude'],
            anomalies['status']
        ))
        
        conn.commit()
        cursor.close()
        
        logger.info(f"Anomaly record saved with status: {anomalies['status']}")
        return True
        
    except Exception as e:
        logger.error(f"Error saving anomaly to database: {e}")
        conn.rollback()
        return False

def run_anomaly_detection():
    """Main function to run anomaly detection"""
    logger.info("Starting threshold-based anomaly detection...")
    
    conn = None
    try:
        # Connect to database
        conn = get_db_connection()
        logger.info("Connected to database successfully")
        
        # Get latest sensor data
        sensor_data = get_latest_sensor_data(conn)
        logger.info(f"Retrieved sensor data: {sensor_data}")
        
        # Detect anomalies
        anomalies = detect_anomalies(sensor_data)
        
        if anomalies['status'] == 'ALERT':
            logger.warning(f"ANOMALY DETECTED: {'; '.join(anomalies['alerts'])}")
            
            # Save to database
            save_anomaly_to_db(conn, sensor_data, anomalies)
            
            # Log detailed anomaly information
            logger.info(f"Temperature: {sensor_data['temperature']['value']}°C")
            logger.info(f"Humidity: {sensor_data['humidity']['value']}%")
            logger.info(f"Location: {sensor_data['gps']['latitude']}, {sensor_data['gps']['longitude']}")
            
        else:
            logger.info("No anomalies detected - all parameters within normal range")
            
            # Still save normal status for tracking
            save_anomaly_to_db(conn, sensor_data, anomalies)
        
        return anomalies['status']
        
    except Exception as e:
        logger.error(f"Error during anomaly detection: {e}")
        return None
        
    finally:
        if conn:
            conn.close()
            logger.info("Database connection closed")

if __name__ == "__main__":
    result = run_anomaly_detection()
    if result:
        print(f"Anomaly detection completed. Status: {result}")
    else:
        print("Anomaly detection failed")