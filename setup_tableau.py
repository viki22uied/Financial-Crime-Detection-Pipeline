#!/usr/bin/env python3
"""
Setup Tableau Desktop Integration
"""

import os
import sys
import shutil
from pathlib import Path

def setup_tableau_integration():
    """Setup Tableau Desktop integration"""
    
    print("🔧 Setting up Tableau Desktop Integration...")
    print("=" * 50)
    
    # Get user profile path
    username = os.getenv('USERNAME')
    if not username:
        print("❌ Could not determine username")
        return False
    
    # Common Tableau repository paths
    tableau_paths = [
        f"C:\\Users\\{username}\\Documents\\My Tableau Repository",
        f"C:\\Users\\{username}\\Documents\\Tableau"
    ]
    
    tableau_repo = None
    for path in tableau_paths:
        if os.path.exists(path):
            tableau_repo = path
            print(f"✅ Found Tableau Repository: {path}")
            break
    
    if not tableau_repo:
        print("⚠️  Tableau Repository not found. Creating default path...")
        tableau_repo = f"C:\\Users\\{username}\\Documents\\My Tableau Repository"
        os.makedirs(tableau_repo, exist_ok=True)
        print(f"✅ Created: {tableau_repo}")
    
    # Create necessary directories
    datasources_dir = os.path.join(tableau_repo, "Datasources")
    workbooks_dir = os.path.join(tableau_repo, "Workbooks")
    extracts_dir = os.path.join(tableau_repo, "Datasources")
    
    for directory in [datasources_dir, workbooks_dir, extracts_dir]:
        os.makedirs(directory, exist_ok=True)
        print(f"✅ Directory: {directory}")
    
    # Update .env file with Tableau configuration
    env_file = "d:\\Tableau-17\\.env"
    env_lines = []
    
    if os.path.exists(env_file):
        with open(env_file, 'r') as f:
            env_lines = f.readlines()
    
    # Add or update Tableau configuration
    tableau_config = [
        "\n# Tableau Desktop Configuration\n",
        f"TABLEAU_DESKTOP=True\n",
        f"TABLEAU_DATA_DIR={datasources_dir}\n",
        f"TABLEAU_WORKBOOKS_DIR={workbooks_dir}\n",
        f"TABLEAU_EXTRACTS_DIR={extracts_dir}\n"
    ]
    
    # Remove existing Tableau config if present
    env_lines = [line for line in env_lines if not line.startswith('TABLEAU_')]
    
    # Add new Tableau config
    env_lines.extend(tableau_config)
    
    with open(env_file, 'w') as f:
        f.writelines(env_lines)
    
    print(f"✅ Updated .env file with Tableau configuration")
    
    # Create sample Hyper files for testing
    create_sample_hyper_files(datasources_dir)
    
    print("\n🎯 Tableau Desktop Integration Setup Complete!")
    print(f"📁 Data sources will be copied to: {datasources_dir}")
    print(f"📊 Hyper files will be available in Tableau Desktop")
    
    return True

def create_sample_hyper_files(datasources_dir):
    """Create sample Hyper files for testing"""
    
    print("\n📊 Creating sample data files...")
    
    # Create sample CSV files that can be imported into Tableau
    import pandas as pd
    from datetime import datetime, timedelta
    
    # Sample transactions data
    transactions_data = {
        'TransactionID': [f'TXN_{i:06d}' for i in range(1, 1001)],
        'SourceAccount': [f'ACC_{i:04d}' for i in range(1, 1001)],
        'TargetAccount': [f'ACC_{i+500:04d}' for i in range(1, 1001)],
        'Amount': [round(1000 + (i * 137.7), 2) for i in range(1000)],
        'Currency': ['USD'] * 1000,
        'Timestamp': [datetime.now() - timedelta(hours=i) for i in range(1000)],
        'RiskScore': [round(20 + (i % 80), 2) for i in range(1000)],
        'IsFraud': [i % 20 == 0 for i in range(1000)],
        'RiskLevel': ['LOW' if i % 3 == 0 else 'MEDIUM' if i % 3 == 1 else 'HIGH' for i in range(1000)]
    }
    
    df_transactions = pd.DataFrame(transactions_data)
    transactions_csv = os.path.join(datasources_dir, 'fraud_transactions.csv')
    df_transactions.to_csv(transactions_csv, index=False)
    print(f"✅ Created: {transactions_csv}")
    
    # Sample accounts data
    accounts_data = {
        'AccountID': [f'ACC_{i:04d}' for i in range(1, 501)],
        'AccountType': ['Personal'] * 250 + ['Business'] * 250,
        'Balance': [round(10000 + (i * 523.4), 2) for i in range(500)],
        'TransactionCount': [10 + (i % 100) for i in range(500)],
        'RiskScore': [round(15 + (i % 85), 2) for i in range(500)],
        'IsMuleAccount': [i % 50 == 0 for i in range(500)],
        'IsCommandCenter': [i % 100 == 0 for i in range(500)],
        'RiskCategory': ['LOW' if i % 3 == 0 else 'MEDIUM' if i % 3 == 1 else 'HIGH' for i in range(500)]
    }
    
    df_accounts = pd.DataFrame(accounts_data)
    accounts_csv = os.path.join(datasources_dir, 'fraud_accounts.csv')
    df_accounts.to_csv(accounts_csv, index=False)
    print(f"✅ Created: {accounts_csv}")
    
    # Create a README file for Tableau users
    readme_content = """# Financial Crime Detection Data for Tableau Desktop

## Available Data Sources

### 1. Fraud Transactions (fraud_transactions.csv)
- TransactionID: Unique transaction identifier
- SourceAccount: Originating account
- TargetAccount: Destination account  
- Amount: Transaction amount
- Currency: Currency code
- Timestamp: Transaction timestamp
- RiskScore: Fraud risk score (0-100)
- IsFraud: Fraud flag (True/False)
- RiskLevel: Risk category (LOW/MEDIUM/HIGH)

### 2. Fraud Accounts (fraud_accounts.csv)
- AccountID: Unique account identifier
- AccountType: Account type (Personal/Business)
- Balance: Account balance
- TransactionCount: Number of transactions
- RiskScore: Account risk score (0-100)
- IsMuleAccount: Money mule account flag
- IsCommandCenter: Command center account flag
- RiskCategory: Risk category (LOW/MEDIUM/HIGH)

## How to Use in Tableau Desktop

1. Open Tableau Desktop
2. Click "Connect" -> "To a File" -> "Text file"
3. Navigate to this folder and select the CSV files
4. Create visualizations for fraud detection patterns

## Recommended Visualizations

- Transaction amount distribution by risk level
- Fraud transaction timeline
- Account risk score heatmap
- Network graph of high-risk accounts
- Geographic patterns (if location data available)

## Data Updates

The data files are automatically updated when you run the fraud detection API:
- Run the data processing endpoint
- New CSV files will be generated in this folder
- Refresh data sources in Tableau Desktop to see updates
"""
    
    readme_path = os.path.join(datasources_dir, 'README.md')
    with open(readme_path, 'w') as f:
        f.write(readme_content)
    print(f"✅ Created: {readme_path}")

if __name__ == "__main__":
    success = setup_tableau_integration()
    if success:
        print("\n🎉 Setup completed successfully!")
        print("\n📋 Next Steps:")
        print("1. Open Tableau Desktop")
        print("2. Connect to the CSV files in the Datasources folder")
        print("3. Create fraud detection visualizations")
        print("4. Run your API to update data automatically")
    else:
        print("\n❌ Setup failed!")
