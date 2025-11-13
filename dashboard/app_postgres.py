from flask import Flask, render_template, jsonify
import psycopg2
from datetime import datetime
import os

app = Flask(__name__)

# Database configuration
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'database': os.getenv('DB_NAME', 'pharma_chain'),
    'user': os.getenv('DB_USER', 'admin'),
    'password': os.getenv('DB_PASSWORD', 'admin123'),
    'port': os.getenv('DB_PORT', '5432')
}

def get_db_connection():
    """Create a database connection"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        return conn
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return None

def get_latest_temperature(conn):
    """Get the latest temperature reading"""
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT timestamp, temperature 
            FROM temperature_data 
            ORDER BY timestamp DESC 
            LIMIT 1
        """)
        result = cursor.fetchone()
        cursor.close()
        
        if result:
            return result[0], result[1]
        return None, 2.0  # Default value
    except Exception as e:
        print(f"❌ Error fetching temperature: {e}")
        return None, 2.0

def get_latest_humidity(conn):
    """Get the latest humidity reading"""
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT timestamp, humidity 
            FROM humidity_data 
            ORDER BY timestamp DESC 
            LIMIT 1
        """)
        result = cursor.fetchone()
        cursor.close()
        
        if result:
            return result[1]
        return 40.0  # Default value
    except Exception as e:
        print(f"❌ Error fetching humidity: {e}")
        return 40.0

def get_latest_gps(conn):
    """Get the latest GPS coordinates"""
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT latitude, longitude 
            FROM gps_data 
            ORDER BY timestamp DESC 
            LIMIT 1
        """)
        result = cursor.fetchone()
        cursor.close()
        
        if result:
            return result[0], result[1]
        return 27.7172, 85.3240  # Default coordinates (Kathmandu)
    except Exception as e:
        print(f"❌ Error fetching GPS: {e}")
        return 27.7172, 85.3240

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/latest_data')
def get_latest_data():
    """Fetches the latest data from PostgreSQL database."""
    
    conn = get_db_connection()
    if not conn:
        # Fallback to default values if database is not available
        data = {
            "temperature": 2.0,
            "humidity": 40.0,
            "gps": {"lat": 27.7172, "lon": 85.3240},
            "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        print("⚠️  Using default values - database connection failed")
        return jsonify(data)
    
    try:
        # Fetch latest data from database
        timestamp, temperature = get_latest_temperature(conn)
        humidity = get_latest_humidity(conn)
        lat, lon = get_latest_gps(conn)
        
        # Use current timestamp if no timestamp from database
        if not timestamp:
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        data = {
            "temperature": temperature,
            "humidity": humidity,
            "gps": {"lat": lat, "lon": lon},
            "timestamp": timestamp
        }
        
        print("✅ Data fetched from PostgreSQL successfully")
        return jsonify(data)
        
    except Exception as e:
        print(f"❌ Error fetching data from database: {e}")
        # Fallback to default values
        data = {
            "temperature": 2.0,
            "humidity": 40.0,
            "gps": {"lat": 27.7172, "lon": 85.3240},
            "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        return jsonify(data)
    finally:
        if conn:
            conn.close()

if __name__ == '__main__':
    app.run(debug=True, host='localhost', port=5000)