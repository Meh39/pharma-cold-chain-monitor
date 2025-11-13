import csv
import random
import time
from datetime import datetime
import os

# Configuration
DATA_POINTS = 50
SLEEP_INTERVAL = 1  # seconds
BASE_LAT = 27.7172
BASE_LON = 85.3240
DRIFT = 0.001
VEHICLES = ['V001', 'V002', 'V003']  # Multiple vehicle IDs
VEHICLE_OFFSETS = {
    'V001': {'lat_offset': 0.0000, 'lon_offset': 0.0000},  # Base location
    'V002': {'lat_offset': 0.0005, 'lon_offset': 0.0005},  # Slightly offset
    'V003': {'lat_offset': -0.0005, 'lon_offset': 0.0003}  # Different offset
}

# Staging directory and file path
STAGING_DIR = os.path.join(os.path.dirname(__file__), '..', 'staging')
CSV_FILE = os.path.join(STAGING_DIR, 'gps_data.csv')

# Ensure staging directory exists
os.makedirs(STAGING_DIR, exist_ok=True)

# Generate data
def generate_gps_data():
    """Generates simulated GPS data for multiple vehicles and saves it to a CSV file."""
    
    header = ['timestamp', 'vehicle_id', 'latitude', 'longitude']
    
    with open(CSV_FILE, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(header)
        
        for _ in range(DATA_POINTS):
            # Get current timestamp
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            # Generate data for each vehicle
            for vehicle_id in VEHICLES:
                # Get vehicle-specific offset
                offsets = VEHICLE_OFFSETS[vehicle_id]
                
                # Generate random GPS coordinates with drift and vehicle offset
                latitude = round(BASE_LAT + offsets['lat_offset'] + random.uniform(-DRIFT, DRIFT), 4)
                longitude = round(BASE_LON + offsets['lon_offset'] + random.uniform(-DRIFT, DRIFT), 4)
                
                # Write to CSV
                writer.writerow([timestamp, vehicle_id, latitude, longitude])
            
            # Wait for the next reading
            time.sleep(SLEEP_INTERVAL)
            
    print(f'✅ GPS data generated successfully for {len(VEHICLES)} vehicles in {os.path.relpath(CSV_FILE)}')

if __name__ == "__main__":
    generate_gps_data()