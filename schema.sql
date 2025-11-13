-- Pharma Cold Chain Monitoring System Schema
-- Creates tables for temperature, humidity, and GPS data

-- Temperature data table
CREATE TABLE IF NOT EXISTS temperature_data (
    id SERIAL PRIMARY KEY,
    timestamp TIMESTAMP,
    temperature FLOAT
);

-- Humidity data table
CREATE TABLE IF NOT EXISTS humidity_data (
    id SERIAL PRIMARY KEY,
    timestamp TIMESTAMP,
    humidity FLOAT
);

-- GPS data table
CREATE TABLE IF NOT EXISTS gps_data (
    id SERIAL PRIMARY KEY,
    timestamp TIMESTAMP,
    latitude FLOAT,
    longitude FLOAT
);

-- Anomalies table for storing detected anomalies
CREATE TABLE IF NOT EXISTS anomalies (
    id SERIAL PRIMARY KEY,
    vehicle_id VARCHAR(50),
    timestamp TIMESTAMP,
    temperature FLOAT,
    humidity FLOAT,
    latitude FLOAT,
    longitude FLOAT,
    status TEXT
);

-- Create indexes for better query performance
CREATE INDEX IF NOT EXISTS idx_temperature_timestamp ON temperature_data(timestamp);
CREATE INDEX IF NOT EXISTS idx_humidity_timestamp ON humidity_data(timestamp);
CREATE INDEX IF NOT EXISTS idx_gps_timestamp ON gps_data(timestamp);
CREATE INDEX IF NOT EXISTS idx_anomalies_timestamp ON anomalies(timestamp);
CREATE INDEX IF NOT EXISTS idx_anomalies_status ON anomalies(status);