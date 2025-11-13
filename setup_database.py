#!/usr/bin/env python3
"""
Database setup script for Pharma Cold Chain Monitoring System
Creates database and tables if they don't exist
"""

import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import os

def create_database():
    """Create the pharma_chain database"""
    try:
        # Connect to default postgres database
        conn = psycopg2.connect(
            host="localhost",
            database="postgres",
            user="postgres",
            password="postgres",
            port="5432"
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        
        # Create pharma_chain database
        cursor.execute("CREATE DATABASE pharma_chain")
        print("✅ Database 'pharma_chain' created successfully")
        
        cursor.close()
        conn.close()
        
    except psycopg2.errors.DuplicateDatabase:
        print("ℹ️  Database 'pharma_chain' already exists")
    except Exception as e:
        print(f"❌ Database creation failed: {e}")
        print("💡 Trying with admin user instead...")
        return False
    
    return True

def create_tables(conn):
    """Create the required tables"""
    try:
        cursor = conn.cursor()
        
        # Create temperature_data table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS temperature_data (
                id SERIAL PRIMARY KEY,
                timestamp TIMESTAMP,
                temperature FLOAT
            )
        """)
        
        # Create humidity_data table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS humidity_data (
                id SERIAL PRIMARY KEY,
                timestamp TIMESTAMP,
                humidity FLOAT
            )
        """)
        
        # Create gps_data table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS gps_data (
                id SERIAL PRIMARY KEY,
                timestamp TIMESTAMP,
                latitude FLOAT,
                longitude FLOAT
            )
        """)
        
        # Create indexes for better performance
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_temperature_timestamp ON temperature_data(timestamp)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_humidity_timestamp ON humidity_data(timestamp)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_gps_timestamp ON gps_data(timestamp)")
        
        conn.commit()
        cursor.close()
        
        print("✅ All tables created successfully")
        return True
        
    except Exception as e:
        print(f"❌ Table creation failed: {e}")
        conn.rollback()
        return False

def setup_database_with_admin():
    """Try to setup database with admin credentials"""
    try:
        conn = psycopg2.connect(
            host="localhost",
            database="pharma_chain",
            user="admin",
            password="admin123",
            port="5432"
        )
        
        print("✅ Connected to pharma_chain database with admin user")
        create_tables(conn)
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Admin connection failed: {e}")
        return False

def main():
    """Main setup function"""
    print("🚀 Setting up Pharma Cold Chain Database")
    print("=" * 50)
    
    # Try to create database first
    if not create_database():
        # If database creation failed, try to connect directly
        setup_database_with_admin()
    else:
        # Database was created, now create tables
        setup_database_with_admin()
    
    print("\n📋 Setup Instructions:")
    print("1. Install PostgreSQL locally or use Docker")
    print("2. Create a user 'admin' with password 'admin123'")
    print("3. Grant privileges to the admin user")
    print("4. Run: python ingest_data_direct.py")
    print("\n🌐 Alternative: Use Docker with docker-compose up -d")

if __name__ == "__main__":
    main()