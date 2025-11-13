import csv
import random
import time
from datetime import datetime
import os

# Configuration
DATA_POINTS = 50
SLEEP_INTERVAL = 1  # seconds
MIN_HUMIDITY = 40.0
MAX_HUMIDITY = 70.0
ANOMALY_PROB = 0.15  # ~15% chance to generate out-of-range humidity
VEHICLES = ['V001', 'V002', 'V003']  # Multiple vehicle IDs

# Staging directory and file path
STAGING_DIR = os.path.join(os.path.dirname(__file__), '..', 'staging')
CSV_FILE = os.path.join(STAGING_DIR, 'humidity_data.csv')

# Ensure staging directory exists
os.makedirs(STAGING_DIR, exist_ok=True)

# Generate data
def generate_humidity_data():
    """Generates simulated humidity data for multiple vehicles and saves it to a CSV file."""
    
    header = ['timestamp', 'vehicle_id', 'humidity']
    
    with open(CSV_FILE, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(header)
        
        for _ in range(DATA_POINTS):
            # Get current timestamp
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            # Generate data for each vehicle
            for vehicle_id in VEHICLES:
                # Generate random humidity with slight variation per vehicle
                base_humidity = random.uniform(MIN_HUMIDITY, MAX_HUMIDITY)
                vehicle_variation = random.uniform(-2, 2)  # Small variation per vehicle
                humidity = base_humidity + vehicle_variation

                # Occasionally inject anomalies outside safe range [40, 70]
                if random.random() < ANOMALY_PROB:
                    if random.random() < 0.5:
                        humidity = random.uniform(20.0, MIN_HUMIDITY - 2.0)  # too low
                    else:
                        humidity = random.uniform(MAX_HUMIDITY + 2.0, 90.0)  # too high

                humidity = round(humidity, 1)
                
                # Write to CSV
                writer.writerow([timestamp, vehicle_id, humidity])
            
            # Wait for the next reading
            time.sleep(SLEEP_INTERVAL)
            
    print(f'✅ Humidity data generated successfully for {len(VEHICLES)} vehicles in {os.path.relpath(CSV_FILE)}')

if __name__ == "__main__":
    generate_humidity_data()