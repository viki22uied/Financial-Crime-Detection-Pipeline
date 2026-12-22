#!/usr/bin/env python3
"""
Quick Setup Script for Financial Crime Detection Pipeline
"""

import os
import sys
from pathlib import Path

def setup_directories():
    """Create required directories"""
    print("📁 Creating directories...")
    
    directories = [
        './data/raw',
        './data/output', 
        './data/hyper_files',
        './logs'
    ]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
        print(f"✅ Created: {directory}")

def install_dependencies():
    """Install required packages"""
    print("📦 Installing dependencies...")
    
    try:
        import subprocess
        result = subprocess.run([sys.executable, '-m', 'pip', 'install', '-r', 'requirements_v4.txt'], 
                              capture_output=True, text=True)
        
        if result.returncode == 0:
            print("✅ Dependencies installed successfully")
        else:
            print(f"⚠️  Warning: {result.stderr}")
            
    except Exception as e:
        print(f"❌ Failed to install dependencies: {str(e)}")

def create_sample_data():
    """Create sample CSV files for testing"""
    print("📊 Creating sample data files...")
    
    import pandas as pd
    import numpy as np
    from datetime import datetime, timedelta
    
    # Sample online payments data
    np.random.seed(42)
    n_transactions = 1000
    
    online_data = {
        'step': np.random.randint(1, 744, n_transactions),
        'type': np.random.choice(['TRANSFER', 'CASH_OUT', 'PAYMENT'], n_transactions),
        'amount': np.random.uniform(100, 100000, n_transactions),
        'nameOrig': [f'CUST_{i:06d}' for i in range(n_transactions)],
        'nameDest': [f'CUST_{i+1000:06d}' for i in range(n_transactions)],
        'isFraud': np.random.choice([0, 0, 0, 1], n_transactions)  # 25% fraud rate
    }
    
    df_online = pd.DataFrame(online_data)
    df_online.to_csv('./data/raw/online_payments.csv', index=False)
    print("✅ Created: ./data/raw/online_payments.csv")
    
    # Sample credit card data
    credit_data = {
        'LIMIT_BAL': np.random.uniform(10000, 100000, 500),
        'SEX': np.random.choice([1, 2], 500),
        'EDUCATION': np.random.choice([1, 2, 3, 4], 500),
        'default.payment': np.random.choice([0, 0, 1], 500)  # 33% default rate
    }
    
    df_credit = pd.DataFrame(credit_data)
    df_credit.to_csv('./data/raw/credit_card.csv', index=False)
    print("✅ Created: ./data/raw/credit_card.csv")
    
    # Sample mobile money data
    mobile_data = {
        'step': np.random.randint(1, 744, 800),
        'type': np.random.choice(['TRANSFER', 'CASH_IN'], 800),
        'amount': np.random.uniform(50, 50000, 800),
        'nameOrig': [f'MOB_{i:06d}' for i in range(800)],
        'nameDest': [f'MOB_{i+800:06d}' for i in range(800)],
        'isFraud': np.random.choice([0, 0, 0, 0, 1], 800)  # 20% fraud rate
    }
    
    df_mobile = pd.DataFrame(mobile_data)
    df_mobile.to_csv('./data/raw/mobile_money.csv', index=False)
    print("✅ Created: ./data/raw/mobile_money.csv")
    
    # Sample FinCEN data
    fincen_data = {
        'date': [datetime.now() - timedelta(days=i) for i in range(200)],
        'state': np.random.choice(['NY', 'CA', 'TX', 'FL', 'IL'], 200),
        'amount': np.random.uniform(10000, 1000000, 200),
        'entity': [f'ENTITY_{i:04d}' for i in range(200)]
    }
    
    df_fincen = pd.DataFrame(fincen_data)
    df_fincen.to_csv('./data/raw/fincen_mortgage.csv', index=False)
    print("✅ Created: ./data/raw/fincen_mortgage.csv")

def run_pipeline():
    """Run the main pipeline"""
    print("🚀 Running the pipeline...")
    
    try:
        import subprocess
        result = subprocess.run([sys.executable, 'process_v4.py'], 
                              capture_output=True, text=True)
        
        if result.returncode == 0:
            print("✅ Pipeline completed successfully!")
            print("\n📊 Output files created:")
            
            # Check if output files exist
            output_files = [
                './data/output/transactions_scored.csv',
                './data/output/account_metrics.csv'
            ]
            
            for file_path in output_files:
                if os.path.exists(file_path):
                    size = os.path.getsize(file_path)
                    print(f"✅ {file_path} ({size:,} bytes)")
                else:
                    print(f"❌ {file_path} (missing)")
                    
        else:
            print(f"❌ Pipeline failed: {result.stderr}")
            
    except Exception as e:
        print(f"❌ Failed to run pipeline: {str(e)}")

def main():
    """Main setup function"""
    print("🎯 Financial Crime Detection Pipeline - Quick Setup")
    print("=" * 60)
    
    # Step 1: Create directories
    setup_directories()
    
    # Step 2: Install dependencies
    install_dependencies()
    
    # Step 3: Create sample data (if no data exists)
    raw_files = list(Path('./data/raw').glob('*.csv'))
    if not raw_files:
        create_sample_data()
    else:
        print(f"📁 Found {len(raw_files)} existing data files in ./data/raw/")
    
    # Step 4: Run pipeline
    run_pipeline()
    
    print("\n🎉 Setup completed!")
    print("\n📋 Next Steps:")
    print("1. Open Tableau Desktop")
    print("2. Connect to ./data/output/transactions_scored.csv")
    print("3. Create fraud detection visualizations")
    print("4. WIN THE HACKATHON! 🏆")

if __name__ == "__main__":
    main()
