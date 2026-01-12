import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import random

def generate_sample_transactions(num_transactions=1000):
    """Generate sample transaction data for testing"""
    
    np.random.seed(42)
    random.seed(42)
    
    # Generate account IDs
    accounts = [f"ACC_{i:04d}" for i in range(1, 201)]  # 200 accounts
    
    # Create fraud rings (groups of accounts that transact with each other)
    fraud_rings = [
        accounts[10:15],  # Ring 1: 5 accounts
        accounts[50:55],  # Ring 2: 5 accounts
        accounts[100:108], # Ring 3: 8 accounts
        accounts[150:158], # Ring 4: 8 accounts
    ]
    
    transactions = []
    
    for i in range(num_transactions):
        # Generate timestamp over last 30 days
        timestamp = datetime.now() - timedelta(
            days=random.randint(0, 30),
            hours=random.randint(0, 23),
            minutes=random.randint(0, 59)
        )
        
        # Choose source and target accounts
        if random.random() < 0.3:  # 30% chance of fraud ring transaction
            # Transaction within fraud ring
            ring = random.choice(fraud_rings)
            source = random.choice(ring)
            target = random.choice([a for a in ring if a != source])
            base_risk_score = random.uniform(60, 95)
        else:  # Normal transaction
            source = random.choice(accounts)
            target = random.choice([a for a in accounts if a != source])
            base_risk_score = random.uniform(10, 40)
        
        # Generate transaction amount
        if base_risk_score > 70:  # High risk transactions tend to be larger
            amount = random.uniform(5000, 50000)
        else:
            amount = random.uniform(100, 10000)
        
        # Add some risk factors
        is_anomaly = random.random() < (base_risk_score / 100)
        sanctions_flag = random.random() < 0.05  # 5% chance
        
        # Calculate hops in chain (simplified)
        hops_in_chain = random.randint(1, 10)
        
        # Calculate velocity (transactions per hour for this account)
        velocity_1h = random.randint(1, 100)
        
        transaction = {
            'MessageId': f"MSG_{i:06d}",
            'UETR': f"UETR_{i:06d}",
            'Timestamp': timestamp.isoformat(),
            'SourceAccount': source,
            'TargetAccount': target,
            'Amount': round(amount, 2),
            'Currency': 'USD',
            'OrderingCountry': random.choice(['US', 'GB', 'DE', 'FR', 'CA']),
            'BeneficiaryCountry': random.choice(['US', 'GB', 'DE', 'FR', 'CA', 'XX']),
            'RiskScore': round(base_risk_score, 2),
            'IsAnomaly': is_anomaly,
            'SanctionsFlag': sanctions_flag,
            'HopsInChain': hops_in_chain,
            'Velocity1H': velocity_1h
        }
        
        transactions.append(transaction)
    
    return pd.DataFrame(transactions)

def generate_sample_accounts(transactions_df):
    """Generate sample account data based on transactions"""
    
    accounts = set()
    accounts.update(transactions_df['SourceAccount'].unique())
    accounts.update(transactions_df['TargetAccount'].unique())
    
    account_data = []
    
    for account in sorted(accounts):
        # Calculate transaction metrics for this account
        sent_txns = transactions_df[transactions_df['SourceAccount'] == account]
        received_txns = transactions_df[transactions_df['TargetAccount'] == account]
        
        # Calculate degrees
        in_degree = len(received_txns['SourceAccount'].unique())
        out_degree = len(sent_txns['TargetAccount'].unique())
        
        # Calculate total amounts
        total_sent = sent_txns['Amount'].sum()
        total_received = received_txns['Amount'].sum()
        
        # Calculate average risk score
        all_txns = pd.concat([sent_txns, received_txns])
        avg_risk = all_txns['RiskScore'].mean()
        
        # Determine risk category
        if avg_risk >= 80:
            risk_category = 'HIGH'
        elif avg_risk >= 60:
            risk_category = 'MEDIUM'
        elif avg_risk >= 30:
            risk_category = 'LOW'
        else:
            risk_category = 'MINIMAL'
        
        # Generate account details
        account_info = {
            'AccountId': account,
            'AccountName': f"Account {account.split('_')[1]}",
            'Bank': random.choice(['Chase', 'Bank of America', 'Wells Fargo', 'Citibank', 'HSBC']),
            'Country': random.choice(['US', 'GB', 'DE', 'FR', 'CA']),
            'AccountFlag': random.choice(['A1', 'A2', 'B1', 'B2', 'C1']),
            'SanctionsFlag': random.random() < 0.02,  # 2% chance
            'BetweennessCentrality': random.uniform(0, 0.5),
            'InDegree': in_degree,
            'OutDegree': out_degree,
            'RiskCategory': risk_category,
            'IsMuleAccount': avg_risk > 70 and (in_degree + out_degree) > 50,
            'IsCommandCenter': avg_risk > 60 and (in_degree + out_degree) < 20
        }
        
        account_data.append(account_info)
    
    return pd.DataFrame(account_data)

if __name__ == "__main__":
    # Generate sample data
    print("Generating sample transactions...")
    transactions_df = generate_sample_transactions(1000)
    
    print("Generating sample accounts...")
    accounts_df = generate_sample_accounts(transactions_df)
    
    # Save to CSV files
    print("Saving data files...")
    transactions_df.to_csv('./data/sample_transactions.csv', index=False)
    accounts_df.to_csv('./data/sample_accounts.csv', index=False)
    
    print(f"Generated {len(transactions_df)} transactions")
    print(f"Generated {len(accounts_df)} accounts")
    print("Files saved to ./data/")
    
    # Display some statistics
    print("\nTransaction Statistics:")
    print(f"High risk transactions (score > 70): {len(transactions_df[transactions_df['RiskScore'] > 70])}")
    print(f"Anomaly transactions: {len(transactions_df[transactions_df['IsAnomaly']])}")
    print(f"Sanctions flag transactions: {len(transactions_df[transactions_df['SanctionsFlag']])}")
    
    print("\nAccount Statistics:")
    print(f"High risk accounts: {len(accounts_df[accounts_df['RiskCategory'] == 'HIGH'])}")
    print(f"Mule accounts: {len(accounts_df[accounts_df['IsMuleAccount']])}")
    print(f"Command center accounts: {len(accounts_df[accounts_df['IsCommandCenter']])}")
