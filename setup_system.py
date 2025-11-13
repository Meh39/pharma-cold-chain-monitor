#!/usr/bin/env python3
"""
Setup script for Pharma Cold Chain Monitoring System
Handles PostgreSQL installation, database setup, and initial data ingestion
"""

import subprocess
import sys
import os
import platform
from pathlib import Path

def install_postgresql():
    """Install PostgreSQL based on the operating system"""
    system = platform.system()
    
    print(f"🔧 Detected OS: {system}")
    
    if system == "Windows":
        print("📥 Please download and install PostgreSQL from: https://www.postgresql.org/download/windows/")
        print("📝 During installation, remember to set the password for the 'postgres' user")
        print("🔄 After installation, run this script again")
        return False
    elif system == "Linux":
        try:
            subprocess.run(["sudo", "apt", "update"], check=True)
            subprocess.run(["sudo", "apt", "install", "-y", "postgresql", "postgresql-contrib"], check=True)
            print("✅ PostgreSQL installed successfully")
            return True
        except subprocess.CalledProcessError:
            print("❌ Failed to install PostgreSQL. Please install manually.")
            return False
    elif system == "Darwin":  # macOS
        try:
            subprocess.run(["brew", "install", "postgresql"], check=True)
            subprocess.run(["brew", "services", "start", "postgresql"], check=True)
            print("✅ PostgreSQL installed and started successfully")
            return True
        except subprocess.CalledProcessError:
            print("❌ Failed to install PostgreSQL. Please install manually.")
            return False
    
    return False

def install_python_dependencies():
    """Install required Python packages"""
    print("📦 Installing Python dependencies...")
    
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], check=True)
        print("✅ Python dependencies installed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install Python dependencies: {e}")
        return False

def check_postgresql_running():
    """Check if PostgreSQL is running"""
    try:
        import psycopg2
        
        # Try to connect to PostgreSQL
        conn = psycopg2.connect(
            host="localhost",
            database="postgres",
            user="postgres",
            password="postgres",
            port="5432"
        )
        conn.close()
        print("✅ PostgreSQL is running and accessible")
        return True
    except ImportError:
        print("❌ psycopg2 not installed. Installing...")
        subprocess.run([sys.executable, "-m", "pip", "install", "psycopg2-binary"], check=True)
        return check_postgresql_running()
    except Exception as e:
        print(f"❌ PostgreSQL connection failed: {e}")
        return False

def generate_sample_data():
    """Generate sample data using the existing generators"""
    print("📊 Generating sample data...")
    
    try:
        # Run the data generators
        subprocess.run([sys.executable, "data_generators/temperature_generator.py"], check=True)
        subprocess.run([sys.executable, "data_generators/humidity_generator.py"], check=True)
        subprocess.run([sys.executable, "data_generators/gps_generator.py"], check=True)
        
        print("✅ Sample data generated successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to generate sample data: {e}")
        return False

def setup_flask_dashboard():
    """Setup Flask dashboard to use PostgreSQL"""
    print("🌐 Setting up Flask dashboard...")
    
    try:
        # Copy the PostgreSQL version of app.py
        postgres_app = "dashboard/app_postgres.py"
        original_app = "dashboard/app.py"
        
        if os.path.exists(postgres_app):
            # Backup original
            os.rename(original_app, original_app + ".backup")
            # Copy PostgreSQL version
            with open(postgres_app, 'r') as src:
                with open(original_app, 'w') as dst:
                    dst.write(src.read())
            
            print("✅ Flask dashboard configured to use PostgreSQL")
            return True
    except Exception as e:
        print(f"❌ Failed to setup Flask dashboard: {e}")
        return False

def main():
    """Main setup function"""
    print("🚀 Pharma Cold Chain Monitoring System Setup")
    print("=" * 60)
    
    # Check Python version
    if sys.version_info < (3, 7):
        print("❌ Python 3.7 or higher is required")
        return
    
    print(f"✅ Python version: {sys.version}")
    
    # Step 1: Install Python dependencies
    if not install_python_dependencies():
        return
    
    # Step 2: Check PostgreSQL
    print("\n🔍 Checking PostgreSQL status...")
    if not check_postgresql_running():
        print("\n📥 PostgreSQL is not accessible.")
        print("💡 Options:")
        print("   1. Install PostgreSQL locally")
        print("   2. Use Docker (recommended)")
        print("   3. Use the CSV-based setup (current)")
        
        choice = input("\nEnter your choice (1-3) or 'q' to quit: ").strip()
        
        if choice == '1':
            if install_postgresql():
                check_postgresql_running()
            else:
                return
        elif choice == '2':
            print("🐳 Please install Docker and run: docker-compose up -d")
            print("📖 See README.md for detailed instructions")
            return
        elif choice == '3':
            print("📄 Continuing with CSV-based setup...")
        else:
            return
    
    # Step 3: Setup database
    print("\n🏗️  Setting up database...")
    try:
        subprocess.run([sys.executable, "setup_database.py"], check=True)
    except subprocess.CalledProcessError:
        print("❌ Database setup failed")
        return
    
    # Step 4: Generate sample data
    if generate_sample_data():
        # Step 5: Ingest data to database
        print("\n📥 Ingesting sample data to database...")
        try:
            subprocess.run([sys.executable, "ingest_data_direct.py"], check=True)
        except subprocess.CalledProcessError:
            print("❌ Data ingestion failed")
    
    # Step 6: Setup Flask dashboard
    setup_flask_dashboard()
    
    print("\n" + "=" * 60)
    print("🎉 Setup completed!")
    print("\n📋 Next steps:")
    print("1. Start Flask dashboard: cd dashboard && python app.py")
    print("2. Access dashboard: http://localhost:5000")
    print("3. Generate new data: python data_generators/[generator].py")
    print("4. Ingest to database: python ingest_data_direct.py")
    
    if check_postgresql_running():
        print("\n🗄️  Database access:")
        print("   - Database: pharma_chain")
        print("   - User: admin")
        print("   - Password: admin123")

if __name__ == "__main__":
    main()