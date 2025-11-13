from flask import Flask, render_template, jsonify
import csv
import os
from datetime import datetime
import threading
import time
import random

app = Flask(__name__)

# Define the absolute path to the staging directory
STAGING_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'staging'))

# File paths for the CSV data
TEMP_CSV = os.path.join(STAGING_DIR, 'temperature_data.csv')
HUMIDITY_CSV = os.path.join(STAGING_DIR, 'humidity_data.csv')
GPS_CSV = os.path.join(STAGING_DIR, 'gps_data.csv')

# Database configuration
DB_CONFIG = {
    'host': 'localhost',
    'database': 'pharma_chain',
    'user': 'admin',
    'password': 'admin123',
    'port': 5432
}

# Runtime configuration via environment
PORT = int(os.environ.get('DASHBOARD_PORT', '5000'))
SIMULATE = os.environ.get('SIMULATE', '0') == '1'

# Simulation tuning
MAX_DISPLAY_VEHICLES = 20
MIN_CREATION_INTERVAL = int(os.environ.get('MIN_CREATION_INTERVAL', '60'))
MAX_CREATION_INTERVAL = int(os.environ.get('MAX_CREATION_INTERVAL', '120'))
ANOMALY_CHANCE = float(os.environ.get('ANOMALY_CHANCE', '0.35'))  # 35% chance

def get_db_connection():
    try:
        import psycopg2
    except Exception:
        return None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        return conn
    except Exception:
        return None

# Function to read the last row of a CSV file
def get_last_row(csv_file):
    """Reads the last row of a given CSV file."""
    try:
        with open(csv_file, 'r') as f:
            reader = csv.reader(f)
            # Skip header
            next(reader, None)
            # Get all rows and return the last one
            rows = list(reader)
            if rows:
                return rows[-1]
    except (IOError, StopIteration):
        return None
    return None

# In-memory simulation state
ACTIVE_VEHICLES = {}
REMOVED_VEHICLES = set()
STATE_LOCK = threading.Lock()

# Persistent alerts store (in-memory fallback)
ALERT_LOCK = threading.Lock()
PERSISTENT_ALERTS = {}  # key: f"{vehicle_id}|{timestamp}", value: alert dict
SUPPRESSED_ALERTS = set()

ACK_LOG_CSV = os.path.join(STAGING_DIR, 'ack_log.csv')
STOCKOUT_JSON = os.path.join(STAGING_DIR, 'outbox', 'stockout_alerts.json')

def _persist_alert(alert):
    """Add alert to persistent store if not already present."""
    key = f"{alert.get('vehicle_id')}|{alert.get('timestamp')}"
    with ALERT_LOCK:
        if key not in PERSISTENT_ALERTS:
            alert_copy = dict(alert)
            alert_copy['acknowledged'] = False
            alert_copy['acknowledged_at'] = None
            PERSISTENT_ALERTS[key] = alert_copy

def _append_ack_log(alert):
    """Append acknowledgment entry to CSV log."""
    file_exists = os.path.exists(ACK_LOG_CSV)
    with open(ACK_LOG_CSV, 'a', newline='') as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(['acknowledged_at', 'vehicle_id', 'timestamp', 'temperature', 'humidity', 'status'])
        writer.writerow([
            alert.get('acknowledged_at'),
            alert.get('vehicle_id'),
            alert.get('timestamp'),
            alert.get('temperature'),
            alert.get('humidity'),
            alert.get('status'),
        ])

def _group_latest_by_vehicle(rows, value_key):
    """Return dict of latest row per vehicle_id from given rows."""
    latest = {}
    for row in rows:
        vid = row.get('vehicle_id')
        if not vid:
            continue
        # overwrite will keep the last occurrence as rows are chronological
        latest[vid] = row
    return latest

def get_existing_vehicle_ids_from_csv():
    """Scan CSVs and return a set of vehicle_ids present."""
    vids = set()
    try:
        for csv_path in (TEMP_CSV, HUMIDITY_CSV, GPS_CSV):
            if not os.path.exists(csv_path):
                continue
            with open(csv_path, 'r') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    vid = row.get('vehicle_id')
                    if vid:
                        vids.add(vid)
    except Exception as e:
        print(f"Error scanning CSVs for vehicle IDs: {e}")
    return vids

def get_latest_vehicle_data():
    """Reads the latest data for all vehicles from CSV files (grouped by vehicle_id)."""
    vehicles = {}

    try:
        # Read temperature data
        temp_rows = []
        if os.path.exists(TEMP_CSV):
            with open(TEMP_CSV, 'r') as f:
                reader = csv.DictReader(f)
                temp_rows = list(reader)

        # Read humidity data
        humidity_rows = []
        if os.path.exists(HUMIDITY_CSV):
            with open(HUMIDITY_CSV, 'r') as f:
                reader = csv.DictReader(f)
                humidity_rows = list(reader)

        # Read GPS data
        gps_rows = []
        if os.path.exists(GPS_CSV):
            with open(GPS_CSV, 'r') as f:
                reader = csv.DictReader(f)
                gps_rows = list(reader)

        # Latest entries per vehicle_id
        latest_temp = _group_latest_by_vehicle(temp_rows, 'temperature')
        latest_humidity = _group_latest_by_vehicle(humidity_rows, 'humidity')
        latest_gps = _group_latest_by_vehicle(gps_rows, 'latitude')

        # Union of vehicle IDs
        vehicle_ids = set(latest_temp.keys()) | set(latest_humidity.keys()) | set(latest_gps.keys())

        # Exclude auto-removed vehicles
        vehicle_ids = [vid for vid in vehicle_ids if vid not in REMOVED_VEHICLES]

        records = []
        for vid in vehicle_ids:
            trow = latest_temp.get(vid, {})
            hrow = latest_humidity.get(vid, {})
            grow = latest_gps.get(vid, {})

            temperature = float(trow.get('temperature', 5.0)) if trow.get('temperature') else 5.0
            humidity = float(hrow.get('humidity', 50.0)) if hrow.get('humidity') else 50.0
            lat = float(grow.get('latitude', 27.7172)) if grow.get('latitude') else 27.7172
            lon = float(grow.get('longitude', 85.3240)) if grow.get('longitude') else 85.3240
            ts = trow.get('timestamp') or hrow.get('timestamp') or grow.get('timestamp') or datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            status = 'OK'
            if temperature < 2 or temperature > 8:
                status = 'ALERT'

            # Override with simulation status if present
            with STATE_LOCK:
                sim = ACTIVE_VEHICLES.get(vid)
                if sim and sim.get('status') == 'ROUTE_COMPLETE':
                    status = 'ROUTE_COMPLETE'

            record = {
                'vehicle_id': vid,
                'temperature': temperature,
                'humidity': humidity,
                'lat': lat,
                'lon': lon,
                'timestamp': ts,
                'status': status,
            }
            # Keep sortable timestamp
            try:
                record['_ts'] = datetime.strptime(ts, '%Y-%m-%d %H:%M:%S')
            except Exception:
                record['_ts'] = datetime.now()
            records.append(record)

        # Sort by latest timestamp and cap to MAX_DISPLAY_VEHICLES
        records.sort(key=lambda r: r['_ts'], reverse=True)
        for rec in records[:MAX_DISPLAY_VEHICLES]:
            vid = rec['vehicle_id']
            rec.pop('_ts', None)
            vehicles[vid] = rec

    except Exception as e:
        print(f"Error reading vehicle data: {e}")
        # Return default single vehicle data if error
        vehicles['V001'] = {
            'vehicle_id': 'V001',
            'temperature': 5.0,
            'humidity': 50.0,
            'lat': 27.7172,
            'lon': 85.3240,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'status': 'OK',
        }

    return vehicles

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/latest_data')
def get_latest_data():
    """Fetches the latest data for all vehicles from CSV files."""
    
    vehicles = get_latest_vehicle_data()
    
    # Convert vehicles dict to list format
    vehicle_list = list(vehicles.values())
    
    print(f"✅ Multi-vehicle data fetched from CSV successfully - {len(vehicle_list)} vehicles")
    return jsonify(vehicle_list)

@app.route('/api/anomalies')
def get_anomalies():
    """Fetches the latest anomalies for all vehicles"""
    conn = None
    try:
        conn = get_db_connection()
        if not conn:
            # Simulate anomalies for testing when no database connection
            import random
            from datetime import datetime, timedelta
            
            # Get current vehicle data to check for anomalies
            vehicles = get_latest_vehicle_data()
            anomalies = []
            
            # Check each vehicle for anomalies
            for vehicle_id, vehicle_data in vehicles.items():
                temp = vehicle_data['temperature']
                hum = vehicle_data['humidity']
                
                # Create anomaly if temperature or humidity is outside safe ranges
                if (temp < 2 or temp > 8) or (hum is not None and (hum < 40 or hum > 70)):
                    alert = {
                        "vehicle_id": vehicle_id,
                        "temperature": temp,
                        "humidity": hum,
                        "status": "ALERT",
                        "timestamp": vehicle_data['timestamp']
                    }
                    anomalies.append(alert)
                    _persist_alert(alert)
            
            return jsonify(anomalies)
        
        cursor = conn.cursor()
        
        # Get latest 10 anomalies
        cursor.execute("""
            SELECT vehicle_id, temperature, humidity, status, timestamp
            FROM anomalies
            WHERE status IN ('ALERT', 'ML_ALERT')
            ORDER BY timestamp DESC
            LIMIT 10
        """)
        
        anomalies = []
        for row in cursor.fetchall():
            alert = {
                "vehicle_id": row[0],
                "temperature": row[1],
                "humidity": row[2],
                "status": row[3],
                "timestamp": row[4].strftime('%Y-%m-%d %H:%M:%S') if row[4] else None
            }
            anomalies.append(alert)
            _persist_alert(alert)
        
        # Fallback: if DB has no recent anomalies, compute from latest CSV values
        if len(anomalies) == 0:
            vehicles = get_latest_vehicle_data()
            for vehicle_id, vehicle_data in vehicles.items():
                temp = vehicle_data['temperature']
                hum = vehicle_data['humidity']
                if (temp < 2 or temp > 8) or (hum is not None and (hum < 40 or hum > 70)):
                    alert = {
                        "vehicle_id": vehicle_id,
                        "temperature": temp,
                        "humidity": hum,
                        "status": "ALERT",
                        "timestamp": vehicle_data['timestamp']
                    }
                    anomalies.append(alert)
                    _persist_alert(alert)

        cursor.close()
        return jsonify(anomalies)
        
    except Exception as e:
        print(f"Error fetching anomalies: {e}")
        return jsonify([])  # Return empty list on error
        
    finally:
        if conn:
            conn.close()

@app.route('/api/active_alerts')
def get_active_alerts():
    """Return unacknowledged persistent alerts."""
    with ALERT_LOCK:
        active = [a for a in PERSISTENT_ALERTS.values() if not a.get('acknowledged')]
    # Sort by timestamp desc
    try:
        active.sort(key=lambda a: datetime.strptime(a.get('timestamp'), '%Y-%m-%d %H:%M:%S'), reverse=True)
    except Exception:
        pass
    return jsonify(active)

@app.route('/api/recent_alerts')
def recent_alerts():
    vehicles = get_latest_vehicle_data()
    for vid, v in list(vehicles.items()):
        if v.get('status') == 'OK' and vid in SUPPRESSED_ALERTS:
            SUPPRESSED_ALERTS.discard(vid)
    alerts = []
    for v in vehicles.values():
        vid = v.get('vehicle_id')
        if v.get('status') == 'ALERT' and vid not in SUPPRESSED_ALERTS:
            alerts.append({
                'vehicle_id': vid,
                'temperature': v.get('temperature'),
                'humidity': v.get('humidity'),
                'status': 'ALERT',
                'timestamp': v.get('timestamp'),
            })
    return jsonify(alerts)

@app.route('/api/stockout_alerts')
def stockout_alerts():
    try:
        if not os.path.exists(STOCKOUT_JSON):
            return jsonify([])
        with open(STOCKOUT_JSON, 'r') as f:
            import json
            data = json.load(f)
            return jsonify(data if isinstance(data, list) else [])
    except Exception:
        return jsonify([])

@app.route('/api/alerts/send', methods=['POST'])
def send_alert():
    try:
        from flask import request
        payload = request.get_json(force=True)
        vid = payload.get('vehicle_id')
        if vid:
            SUPPRESSED_ALERTS.add(vid)
        outbox_dir = os.path.join(STAGING_DIR, 'outbox')
        os.makedirs(outbox_dir, exist_ok=True)
        outbox_file = os.path.join(outbox_dir, 'send_alerts.txt')
        open(outbox_file, 'a').close()
        return jsonify({'ok': True})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500

@app.route('/api/alerts/acknowledge', methods=['POST'])
def acknowledge_alert():
    """Acknowledge an alert so it no longer appears as active."""
    try:
        from flask import request
        payload = request.get_json(force=True)
        vehicle_id = payload.get('vehicle_id')
        timestamp = payload.get('timestamp')
        key = f"{vehicle_id}|{timestamp}"
        with ALERT_LOCK:
            alert = PERSISTENT_ALERTS.get(key)
            if not alert:
                return jsonify({'ok': False, 'error': 'Alert not found'}), 404
            alert['acknowledged'] = True
            alert['acknowledged_at'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            _append_ack_log(alert)
        return jsonify({'ok': True})
    except Exception as e:
        print(f"Error acknowledging alert: {e}")
        return jsonify({'ok': False, 'error': str(e)}), 500

@app.route('/api/anomaly_count')
def get_anomaly_count():
    """Get the count of active anomalies for all vehicles"""
    conn = None
    try:
        conn = get_db_connection()
        if not conn:
            # Simulate anomaly count for testing when no database connection
            # Get current vehicle data to check for anomalies
            vehicles = get_latest_vehicle_data()
            anomaly_count = 0
            
            # Count anomalies across all vehicles
            for vehicle_id, vehicle_data in vehicles.items():
                temp = vehicle_data['temperature']
                # Count as anomaly if temperature is outside safe range
                if temp < 2 or temp > 8:
                    anomaly_count += 1
            
            return jsonify({"count": anomaly_count})
        
        cursor = conn.cursor()
        
        # Count active anomalies (last 24 hours)
        cursor.execute("""
            SELECT COUNT(*) 
            FROM anomalies
            WHERE status IN ('ALERT', 'ML_ALERT')
            AND timestamp >= NOW() - INTERVAL '24 hours'
        """)
        
        count = cursor.fetchone()[0]
        cursor.close()
        
        return jsonify({"count": count})
        
    except Exception as e:
        print(f"Error fetching anomaly count: {e}")
        return jsonify({"count": 0})
        
    finally:
        if conn:
            conn.close()

def _append_csv_row(csv_path, header, row_values):
    """Append a row to CSV ensuring file exists with header."""
    file_exists = os.path.exists(csv_path)
    with open(csv_path, 'a', newline='') as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(header)
        writer.writerow(row_values)

def _generate_route(start_lat, start_lon, points=20, step=0.003):
    """Create a simple polyline list of waypoints."""
    route = []
    cur_lat, cur_lon = start_lat, start_lon
    for _ in range(points):
        # small random walk forward
        cur_lat += random.uniform(-step, step)
        cur_lon += random.uniform(-step, step)
        route.append((round(cur_lat, 4), round(cur_lon, 4)))
    return route

def _next_vehicle_id():
    """Generate next vehicle id like V00X based on existing IDs and active ones."""
    existing = get_existing_vehicle_ids_from_csv()
    with STATE_LOCK:
        existing |= set(ACTIVE_VEHICLES.keys())
    max_num = 0
    for vid in existing:
        try:
            num = int(vid.strip().lstrip('V'))
            if num > max_num:
                max_num = num
        except Exception:
            continue
    return f"V{max_num+1:03d}"

def _create_vehicle():
    vid = _next_vehicle_id()
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    # random start near Kathmandu coords by default
    base_lat, base_lon = 27.7172, 85.3240
    start_lat = round(base_lat + random.uniform(-0.02, 0.02), 4)
    start_lon = round(base_lon + random.uniform(-0.02, 0.02), 4)

    # initial sensor data
    temperature = round(random.uniform(3.0, 7.0), 2)
    humidity = round(random.uniform(45.0, 65.0), 1)

    # write initial rows
    _append_csv_row(TEMP_CSV, ['timestamp', 'vehicle_id', 'temperature'], [timestamp, vid, temperature])
    _append_csv_row(HUMIDITY_CSV, ['timestamp', 'vehicle_id', 'humidity'], [timestamp, vid, humidity])
    _append_csv_row(GPS_CSV, ['timestamp', 'vehicle_id', 'latitude', 'longitude'], [timestamp, vid, start_lat, start_lon])

    # route
    route = _generate_route(start_lat, start_lon)

    with STATE_LOCK:
        ACTIVE_VEHICLES[vid] = {
            'vehicle_id': vid,
            'route': route,
            'idx': 0,
            'status': 'ACTIVE',
            'last_update': time.time(),
            'complete_at': None,
        }
    print(f"🚚 Created vehicle {vid} with {len(route)} waypoints")

def _update_routes_loop(update_interval=5, auto_remove_seconds=30):
    while True:
        time.sleep(update_interval)
        now_ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        to_remove = []
        with STATE_LOCK:
            for vid, state in list(ACTIVE_VEHICLES.items()):
                if state.get('status') == 'ROUTE_COMPLETE':
                    # schedule auto-remove
                    if state.get('complete_at') and (time.time() - state['complete_at']) >= auto_remove_seconds:
                        to_remove.append(vid)
                    continue

                route = state['route']
                idx = state['idx']
                if idx >= len(route):
                    state['status'] = 'ROUTE_COMPLETE'
                    state['complete_at'] = time.time()
                    print(f"✅ Vehicle {vid} route complete")
                    continue

                lat, lon = route[idx]

                # simulate slight sensor drift, with occasional anomaly
                if random.random() < ANOMALY_CHANCE:
                    # Force out-of-range value
                    temperature = round(random.choice([random.uniform(0.0, 1.5), random.uniform(8.5, 10.0)]), 2)
                else:
                    temperature = round(random.uniform(3.0, 7.0) + random.uniform(-0.3, 0.3), 2)
                humidity = round(random.uniform(45.0, 65.0) + random.uniform(-2.0, 2.0), 1)

                # append CSV updates
                _append_csv_row(TEMP_CSV, ['timestamp', 'vehicle_id', 'temperature'], [now_ts, vid, temperature])
                _append_csv_row(HUMIDITY_CSV, ['timestamp', 'vehicle_id', 'humidity'], [now_ts, vid, humidity])
                _append_csv_row(GPS_CSV, ['timestamp', 'vehicle_id', 'latitude', 'longitude'], [now_ts, vid, lat, lon])

                # advance
                state['idx'] += 1
                state['last_update'] = time.time()

            # remove vehicles that have completed and aged out
            for vid in to_remove:
                ACTIVE_VEHICLES.pop(vid, None)
                REMOVED_VEHICLES.add(vid)
                print(f"🧹 Auto-removed vehicle {vid} after route completion")

def _vehicle_creator_loop(min_interval=30, max_interval=60):
    # stagger initial creation a bit to avoid bursts
    while True:
        try:
            # Enforce maximum displayed vehicles cap
            # Base cap solely on currently active vehicles to avoid CSV history blocking creation
            with STATE_LOCK:
                current_count = len(set(ACTIVE_VEHICLES.keys()))
            if current_count < MAX_DISPLAY_VEHICLES:
                _create_vehicle()
            else:
                print(f"⏸️ Vehicle creation paused (cap {MAX_DISPLAY_VEHICLES} reached)")
        except Exception as e:
            print(f"Error creating vehicle: {e}")
        # Use configured intervals
        sleep_for = random.randint(MIN_CREATION_INTERVAL, MAX_CREATION_INTERVAL)
        time.sleep(sleep_for)

def start_simulation_threads():
    # Avoid duplicate threads when Flask reloader runs; allow threads in non-debug runs
    if os.environ.get('WERKZEUG_RUN_MAIN') != 'true' and app.debug:
        return
    t1 = threading.Thread(target=_vehicle_creator_loop, name='vehicle_creator', daemon=True)
    t2 = threading.Thread(target=_update_routes_loop, name='route_updater', daemon=True)
    t1.start()
    t2.start()
    print("🧵 Simulation threads started: vehicle_creator, route_updater")

if __name__ == '__main__':
    # Start simulation background threads if enabled
    if SIMULATE:
        start_simulation_threads()
    app.run(debug=True, host='localhost', port=PORT)