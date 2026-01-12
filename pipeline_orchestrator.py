import logging
from datetime import datetime, timedelta
import traceback

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

logger = logging.getLogger(__name__)


class DataPipelineOrchestrator:
    """Orchestrate data processing pipeline"""
    
    def __init__(self,
                 config,
                 hyper_manager,
                 graph_engine,
                 fraud_detector,
                 tableau_manager,
                 kafka_processor):
        self.config = config
        self.hyper_manager = hyper_manager
        self.graph_engine = graph_engine
        self.fraud_detector = fraud_detector
        self.tableau_manager = tableau_manager
        self.kafka_processor = kafka_processor
        
        self.scheduler = BackgroundScheduler()
    
    def start_scheduler(self):
        """Start background task scheduler"""
        try:
            # Daily batch processing at 2:00 AM UTC
            self.scheduler.add_job(
                self.run_daily_batch,
                trigger=CronTrigger(hour=2, minute=0),
                id='daily_batch_processing',
                name='Daily batch processing',
                misfire_grace_time=900  # 15 minutes
            )
            
            # Hourly incremental updates
            self.scheduler.add_job(
                self.run_hourly_update,
                trigger=CronTrigger(minute=0),
                id='hourly_incremental_update',
                name='Hourly incremental update',
                misfire_grace_time=300  # 5 minutes
            )
            
            # Real-time stream processing (continuous)
            self.scheduler.add_job(
                self.run_realtime_stream,
                id='realtime_stream_processing',
                name='Real-time stream processing',
                trigger='interval',
                seconds=30
            )
            
            self.scheduler.start()
            logger.info("Scheduler started")
        
        except Exception as e:
            logger.error(f"Scheduler startup failed: {str(e)}")
            raise
    
    def run_daily_batch(self):
        """Execute daily batch processing"""
        try:
            logger.info("Starting daily batch processing")
            start_time = datetime.utcnow()
            
            # 1. Extract data from source
            transactions_df = self._load_transactions_from_source()
            accounts_df = self._load_accounts_from_source()
            
            if transactions_df.empty:
                logger.warning("No transaction data available")
                return
            
            # 2. Feature engineering
            transactions_df = self._engineer_features(transactions_df)
            
            # 3. Build graph and calculate metrics
            self.graph_engine.build_graph_from_transactions(transactions_df)
            self.graph_engine.calculate_network_metrics()
            
            # 4. Score transactions
            scored_df = self.fraud_detector.batch_score_transactions(
                transactions_df,
                self.graph_engine.account_features,
                {}
            )
            
            # 5. Create Hyper extracts
            transactions_hyper = self.hyper_manager.create_transactions_hyper(scored_df)
            accounts_hyper = self.hyper_manager.create_accounts_hyper(accounts_df)
            
            # 6. Copy to Tableau Desktop directory
            self.tableau_manager.copy_hyper_to_tableau_data(
                transactions_hyper,
                'crime_rings_edges'
            )
            self.tableau_manager.copy_hyper_to_tableau_data(
                accounts_hyper,
                'crime_rings_nodes'
            )
            
            duration = (datetime.utcnow() - start_time).total_seconds()
            logger.info(f"Daily batch completed in {duration:.2f}s")
            logger.info(f"   - Transactions processed: {len(transactions_df)}")
            logger.info(f"   - Accounts processed: {len(accounts_df)}")
        
        except Exception as e:
            logger.error(f"Daily batch failed: {str(e)}")
            logger.error(traceback.format_exc())
    
    def run_hourly_update(self):
        """Execute hourly incremental update"""
        try:
            logger.info("Starting hourly incremental update")
            
            # Get last hour of transactions
            start_time = datetime.utcnow() - timedelta(hours=1)
            new_transactions = self._load_transactions_since(start_time)
            
            if len(new_transactions) == 0:
                logger.info("No new transactions to process")
                return
            
            # Update Hyper files
            transactions_hyper = './data/hyper_files/crime_rings_edges.hyper'
            
            self.hyper_manager.perform_incremental_update(
                transactions_hyper,
                new_transactions,
                'Transactions'
            )
            
            logger.info(f"Incremental update completed: {len(new_transactions)} transactions")
        
        except Exception as e:
            logger.error(f"Incremental update failed: {str(e)}")
    
    def run_realtime_stream(self):
        """Process real-time transaction stream"""
        try:
            def process_batch(batch):
                """Callback for processing transaction batch"""
                import pandas as pd
                df = pd.DataFrame(batch)
                
                # Score transactions
                scored = self.fraud_detector.batch_score_transactions(
                    df,
                    self.graph_engine.account_features,
                    {}
                )
                
                # Identify high-risk
                high_risk = scored[scored['RiskScore'] > 
                                  self.config.RISK_SCORE_THRESHOLD_CRITICAL]
                
                # Publish alerts
                for _, alert in high_risk.iterrows():
                    self.kafka_processor.publish_alert({
                        'message_id': alert['MessageId'],
                        'risk_score': alert['RiskScore'],
                        'timestamp': datetime.utcnow().isoformat()
                    })
            
            # This runs continuously
            self.kafka_processor.consume_transactions(process_batch)
        
        except Exception as e:
            logger.error(f"Real-time stream error: {str(e)}")
    
    def _load_transactions_from_source(self):
        """Load transactions from source system"""
        try:
            import pandas as pd
            
            # Try to load from real datasets
            datasets = [
                './data/Online Payments Fraud Detection Dataset.csv',
                './data/Synthetic_Financial_datasets_log.csv'
            ]
            
            df_list = []
            for dataset in datasets:
                try:
                    df = pd.read_csv(dataset)
                    logger.info(f"Loaded {len(df)} transactions from {dataset}")
                    df_list.append(df)
                except FileNotFoundError:
                    logger.warning(f"Dataset not found: {dataset}")
                except Exception as e:
                    logger.error(f"Error loading {dataset}: {str(e)}")
            
            if df_list:
                # Combine all datasets
                combined_df = pd.concat(df_list, ignore_index=True)
                
                # Standardize column names to match our expected format
                if 'nameOrig' in combined_df.columns and 'nameDest' in combined_df.columns:
                    # Online Payments dataset format
                    combined_df = combined_df.rename(columns={
                        'nameOrig': 'SourceAccount',
                        'nameDest': 'TargetAccount',
                        'amount': 'Amount',
                        'isFraud': 'IsFraud',
                        'step': 'Timestamp'
                    })
                    
                    # Create MessageId if not present
                    if 'MessageId' not in combined_df.columns:
                        combined_df['MessageId'] = [f"MSG_{i:06d}" for i in range(len(combined_df))]
                    
                    # Convert timestamp
                    if 'Timestamp' in combined_df.columns:
                        combined_df['Timestamp'] = pd.to_datetime(combined_df['Timestamp'], unit='h', origin='2024-01-01')
                    
                    # Add missing columns with defaults
                    for col in ['UETR', 'Currency', 'OrderingCountry', 'BeneficiaryCountry', 
                               'RiskScore', 'IsAnomaly', 'SanctionsFlag', 'HopsInChain', 'Velocity1H']:
                        if col not in combined_df.columns:
                            if col == 'RiskScore':
                                combined_df[col] = combined_df.get('IsFraud', 0) * 100  # High risk for fraud
                            elif col == 'IsAnomaly':
                                combined_df[col] = combined_df.get('IsFraud', False)
                            elif col == 'Currency':
                                combined_df[col] = 'USD'
                            elif col in ['OrderingCountry', 'BeneficiaryCountry']:
                                combined_df[col] = 'US'
                            else:
                                combined_df[col] = 0
                
                logger.info(f"Total combined transactions: {len(combined_df)}")
                return combined_df
            
            # Fallback to sample data
            logger.warning("No real datasets found, falling back to sample data")
            return pd.read_csv('./data/sample_transactions.csv')
            
        except Exception as e:
            logger.error(f"Error loading transactions: {str(e)}")
            return pd.DataFrame()
    
    def _load_accounts_from_source(self):
        """Load accounts from source system"""
        try:
            import pandas as pd
            
            # Generate accounts from transaction data
            transactions_df = self._load_transactions_from_source()
            
            if not transactions_df.empty:
                # Extract unique accounts from transactions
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
                    avg_risk = all_txns['RiskScore'].mean() if 'RiskScore' in all_txns.columns else 30
                    
                    # Determine risk category
                    if avg_risk >= 80:
                        risk_category = 'HIGH'
                    elif avg_risk >= 60:
                        risk_category = 'MEDIUM'
                    elif avg_risk >= 30:
                        risk_category = 'LOW'
                    else:
                        risk_category = 'MINIMAL'
                    
                    # Check for fraud involvement
                    fraud_txns = all_txns[all_txns.get('IsFraud', False)]
                    is_fraud_involved = len(fraud_txns) > 0
                    
                    # Generate account details
                    account_info = {
                        'AccountId': account,
                        'AccountName': f"Account {account.split('_')[1] if '_' in account else account[:4]}",
                        'Bank': 'Generic Bank',  # Default since not in source data
                        'Country': 'US',  # Default since not in source data
                        'AccountFlag': 'A1' if is_fraud_involved else 'A2',
                        'SanctionsFlag': False,  # Default since not in source data
                        'BetweennessCentrality': 0.1 if is_fraud_involved else 0.05,  # Simplified
                        'InDegree': in_degree,
                        'OutDegree': out_degree,
                        'RiskCategory': risk_category,
                        'IsMuleAccount': is_fraud_involved and (in_degree + out_degree) > 50,
                        'IsCommandCenter': is_fraud_involved and (in_degree + out_degree) < 20
                    }
                    
                    account_data.append(account_info)
                
                accounts_df = pd.DataFrame(account_data)
                logger.info(f"Generated {len(accounts_df)} accounts from transaction data")
                return accounts_df
            
            # Fallback to sample data
            logger.warning("No transaction data available, falling back to sample accounts")
            return pd.read_csv('./data/sample_accounts.csv')
            
        except Exception as e:
            logger.error(f"Error loading accounts: {str(e)}")
            return pd.DataFrame()
    
    def _load_transactions_since(self, since_time):
        """Load transactions since timestamp"""
        # For demonstration, return empty DataFrame
        # In production, this would query the database for recent transactions
        return pd.DataFrame()
    
    def _engineer_features(self, df):
        """Engineer features for transactions"""
        # Add feature engineering logic
        return df
    
    def stop_scheduler(self):
        """Stop scheduler"""
        try:
            self.scheduler.shutdown()
            logger.info("Scheduler stopped")
        except Exception as e:
            logger.error(f"Error stopping scheduler: {str(e)}")


import pandas as pd
