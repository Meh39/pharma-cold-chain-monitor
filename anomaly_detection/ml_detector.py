#!/usr/bin/env python3
"""
Machine Learning-based Anomaly Detection for Pharma Cold Chain Monitoring
Uses IsolationForest for unsupervised anomaly detection
"""

import psycopg2
import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
from sklearn.ensemble import IsolationForest
from typing import List, Dict, Any, Optional
import os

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

# ML Model parameters
CONTAMINATION = 0.1  # Expected proportion of anomalies
N_ESTIMATORS = 100
RANDOM_STATE = 42
LOOKBACK_HOURS = 24  # Use last 24 hours of data for training

def get_db_connection():
    """Create a database connection"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        return conn
    except Exception as e:
        logger.error(f"Error connecting to database: {e}")
        raise

def get_historical_data(conn, hours: int = LOOKBACK_HOURS) -> pd.DataFrame:
    """Get historical sensor data for training the model"""
    try:
        cursor = conn.cursor()
        
        # Calculate time range
        end_time = datetime.now()
        start_time = end_time - timedelta(hours=hours)
        
        # Get sensor data from the last N hours
        query = """
            SELECT 
                t.timestamp,
                t.temperature,
                h.humidity,
                g.latitude,
                g.longitude
            FROM temperature_data t
            JOIN humidity_data h ON t.timestamp = h.timestamp
            JOIN gps_data g ON t.timestamp = g.timestamp
            WHERE t.timestamp >= %s AND t.timestamp <= %s
            ORDER BY t.timestamp DESC
        """
        
        df = pd.read_sql_query(query, conn, params=(start_time, end_time))
        
        if df.empty:
            logger.warning(f"No historical data found for the last {hours} hours")
            return pd.DataFrame()
        
        logger.info(f"Retrieved {len(df)} historical records for ML training")
        return df
        
    except Exception as e:
        logger.error(f"Error fetching historical data: {e}")
        raise

def train_isolation_forest(data: pd.DataFrame) -> IsolationForest:
    """Train IsolationForest model on historical data"""
    try:
        # Select features for anomaly detection
        feature_columns = ['temperature', 'humidity']
        
        # Check if we have enough data
        if len(data) < 10:
            logger.warning("Insufficient data for ML training. Need at least 10 samples.")
            return None
        
        # Prepare feature matrix
        X = data[feature_columns].values
        
        # Handle missing values
        X = np.nan_to_num(X)
        
        # Train IsolationForest
        model = IsolationForest(
            contamination=CONTAMINATION,
            n_estimators=N_ESTIMATORS,
            random_state=RANDOM_STATE,
            n_jobs=-1
        )
        
        model.fit(X)
        
        logger.info(f"IsolationForest model trained on {len(X)} samples")
        return model
        
    except Exception as e:
        logger.error(f"Error training IsolationForest model: {e}")
        return None

def detect_ml_anomalies(model: IsolationForest, data: pd.DataFrame) -> pd.DataFrame:
    """Use trained model to detect anomalies in current data"""
    try:
        if model is None:
            logger.warning("No model available for anomaly detection")
            return data
        
        # Select features for prediction
        feature_columns = ['temperature', 'humidity']
        X = data[feature_columns].values
        
        # Handle missing values
        X = np.nan_to_num(X)
        
        # Predict anomalies (-1 for anomaly, 1 for normal)
        predictions = model.predict(X)
        anomaly_scores = model.score_samples(X)
        
        # Add predictions to dataframe
        data['ml_anomaly'] = predictions == -1
        data['anomaly_score'] = anomaly_scores
        
        # Calculate anomaly severity (lower scores = more anomalous)
        data['severity'] = np.where(
            data['ml_anomaly'],
            'ML_ALERT',
            'NORMAL'
        )
        
        logger.info(f"ML anomaly detection completed. Found {sum(data['ml_anomaly'])} anomalies")
        return data
        
    except Exception as e:
        logger.error(f"Error detecting ML anomalies: {e}")
        return data

def get_latest_sensor_data(conn) -> pd.DataFrame:
    """Get the latest sensor data for anomaly detection"""
    try:
        cursor = conn.cursor()
        
        # Get latest data from all sensors
        query = """
            SELECT 
                t.timestamp,
                t.temperature,
                h.humidity,
                g.latitude,
                g.longitude
            FROM temperature_data t
            JOIN humidity_data h ON t.timestamp = h.timestamp
            JOIN gps_data g ON t.timestamp = g.timestamp
            WHERE t.timestamp = (
                SELECT MAX(timestamp) FROM temperature_data
            )
        """
        
        df = pd.read_sql_query(query, conn)
        
        if df.empty:
            logger.warning("No latest sensor data found")
            return pd.DataFrame()
        
        return df
        
    except Exception as e:
        logger.error(f"Error fetching latest sensor data: {e}")
        return pd.DataFrame()

def save_ml_anomalies(conn, anomalies_df: pd.DataFrame) -> int:
    """Save ML-detected anomalies to database"""
    try:
        cursor = conn.cursor()
        
        # Filter only ML anomalies
        ml_anomalies = anomalies_df[anomalies_df['ml_anomaly'] == True]
        
        if ml_anomalies.empty:
            logger.info("No ML anomalies to save")
            return 0
        
        saved_count = 0
        
        for _, row in ml_anomalies.iterrows():
            try:
                cursor.execute("""
                    INSERT INTO anomalies (vehicle_id, timestamp, temperature, humidity, latitude, longitude, status)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT DO NOTHING
                """, (
                    'V001',  # Default vehicle ID
                    row['timestamp'],
                    row['temperature'],
                    row['humidity'],
                    row['latitude'],
                    row['longitude'],
                    row['severity']
                ))
                
                saved_count += 1
                
            except Exception as e:
                logger.error(f"Error saving individual ML anomaly: {e}")
                continue
        
        conn.commit()
        cursor.close()
        
        logger.info(f"Saved {saved_count} ML anomalies to database")
        return saved_count
        
    except Exception as e:
        logger.error(f"Error saving ML anomalies: {e}")
        conn.rollback()
        return 0

def run_ml_anomaly_detection():
    """Main function to run ML-based anomaly detection"""
    logger.info("Starting ML-based anomaly detection...")
    
    conn = None
    try:
        # Connect to database
        conn = get_db_connection()
        logger.info("Connected to database successfully")
        
        # Get historical data for training
        historical_data = get_historical_data(conn)
        
        if historical_data.empty:
            logger.warning("No historical data available for ML training")
            return 0
        
        # Train IsolationForest model
        model = train_isolation_forest(historical_data)
        
        if model is None:
            logger.warning("Failed to train ML model")
            return 0
        
        # Get latest sensor data
        latest_data = get_latest_sensor_data(conn)
        
        if latest_data.empty:
            logger.warning("No latest sensor data available for detection")
            return 0
        
        # Detect ML anomalies
        anomalies_df = detect_ml_anomalies(model, latest_data)
        
        # Save ML anomalies to database
        saved_count = save_ml_anomalies(conn, anomalies_df)
        
        # Log results
        ml_anomalies = anomalies_df[anomalies_df['ml_anomaly'] == True]
        if not ml_anomalies.empty:
            for _, anomaly in ml_anomalies.iterrows():
                logger.warning(f"ML ANOMALY DETECTED: Temp={anomaly['temperature']}°C, Humidity={anomaly['humidity']}%, Score={anomaly['anomaly_score']:.3f}")
        else:
            logger.info("No ML anomalies detected in latest data")
        
        return saved_count
        
    except Exception as e:
        logger.error(f"Error during ML anomaly detection: {e}")
        return 0
        
    finally:
        if conn:
            conn.close()
            logger.info("Database connection closed")

if __name__ == "__main__":
    result = run_ml_anomaly_detection()
    print(f"ML anomaly detection completed. Saved {result} anomalies to database")