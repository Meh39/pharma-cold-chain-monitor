import csv
import random
import time
from datetime import datetime
import os

# Configuration
DATA_POINTS = 50
SLEEP_INTERVAL = 1  # seconds
MIN_TEMP = 1.5
MAX_TEMP = 9.0
ANOMALY_PROB = 0.20  # ~20% chance to generate an out-of-range temp
VEHICLES = ['V001', 'V002', 'V003']  # Multiple vehicle IDs

# Staging directory and file path
STAGING_DIR = os.path.join(os.path.dirname(__file__), '..', 'staging')
CSV_FILE = os.path.join(STAGING_DIR, 'temperature_data.csv')

# Ensure staging directory exists
os.makedirs(STAGING_DIR, exist_ok=True)

# Generate data
def generate_temperature_data():
    """Generates simulated temperature data for multiple vehicles and saves it to a CSV file."""
    
    header = ['timestamp', 'vehicle_id', 'temperature']
    
    with open(CSV_FILE, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(header)
        
        for _ in range(DATA_POINTS):
            # Get current timestamp
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            # Generate data for each vehicle
            for vehicle_id in VEHICLES:
                # Generate random temperature with slight variation per vehicle
                base_temp = random.uniform(MIN_TEMP, MAX_TEMP)
                vehicle_variation = random.uniform(-0.5, 0.5)  # Small variation per vehicle
                temperature = base_temp + vehicle_variation

                # Occasionally inject anomalies outside safe range [2, 8]
                if random.random() < ANOMALY_PROB:
                    if random.random() < 0.5:
                        temperature = random.uniform(0.0, MIN_TEMP - 0.5)  # too low
                    else:
                        temperature = random.uniform(MAX_TEMP + 0.5, MAX_TEMP + 3.0)  # too high

                temperature = round(temperature, 2)
                
                # Write to CSV
                writer.writerow([timestamp, vehicle_id, temperature])
            
            # Wait for the next reading
            time.sleep(SLEEP_INTERVAL)
            
    print(f'✅ Temperature data generated successfully for {len(VEHICLES)} vehicles in {os.path.relpath(CSV_FILE)}')

if __name__ == "__main__":
    generate_temperature_data()