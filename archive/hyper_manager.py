import os
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional

import pandas as pd
from tableauhyperapi import (
    HyperProcess, Connection, CreateMode, Telemetry,
    TableDefinition, SqlType, NOT_NULLABLE, NULLABLE,
    Inserter, TableName
)

logger = logging.getLogger(__name__)


class HyperDataManager:
    """Manage Hyper API operations for data processing"""
    
    def __init__(self, hyper_directory: str):
        self.hyper_dir = hyper_directory
        os.makedirs(hyper_directory, exist_ok=True)
    
    def create_transactions_hyper(self, 
                                 transactions_df: pd.DataFrame,
                                 filename: str = 'crime_rings_edges.hyper') -> str:
        """
        Create Hyper file from transactions DataFrame
        
        Args:
            transactions_df: DataFrame with transaction data
            filename: Output filename
        
        Returns:
            Path to created Hyper file
        
        Raises:
            ValueError: If data validation fails
            IOError: If file creation fails
        """
        try:
            # Validate data
            required_columns = [
                'MessageId', 'SourceAccount', 'TargetAccount',
                'Amount', 'Timestamp', 'RiskScore', 'IsAnomaly',
                'SanctionsFlag', 'HopsInChain', 'Velocity1H'
            ]
            
            missing = set(required_columns) - set(transactions_df.columns)
            if missing:
                raise ValueError(f"Missing required columns: {missing}")
            
            hyper_file = os.path.join(self.hyper_dir, filename)
            
            logger.info(f"Creating Hyper file: {hyper_file}")
            logger.info(f"Processing {len(transactions_df)} transactions")
            
            with HyperProcess(Telemetry.SEND_USAGE_DATA_TO_TABLEAU) as hyper:
                connection = Connection(
                    endpoint=hyper.endpoint,
                    database=hyper_file,
                    create_mode=CreateMode.CREATE_AND_REPLACE
                )
                
                # Define table schema
                table_def = TableDefinition(
                    table_name='Transactions',
                    columns=[
                        ('MessageId', SqlType.varchar(50), NOT_NULLABLE),
                        ('UETR', SqlType.varchar(50), NULLABLE),
                        ('Timestamp', SqlType.timestamp(), NOT_NULLABLE),
                        ('SourceAccount', SqlType.varchar(20), NOT_NULLABLE),
                        ('TargetAccount', SqlType.varchar(20), NOT_NULLABLE),
                        ('Amount', SqlType.double(), NULLABLE),
                        ('Currency', SqlType.varchar(3), NULLABLE),
                        ('OrderingCountry', SqlType.varchar(2), NULLABLE),
                        ('BeneficiaryCountry', SqlType.varchar(2), NULLABLE),
                        ('RiskScore', SqlType.double(), NULLABLE),
                        ('IsAnomaly', SqlType.bool(), NULLABLE),
                        ('SanctionsFlag', SqlType.bool(), NULLABLE),
                        ('HopsInChain', SqlType.int(), NULLABLE),
                        ('Velocity1H', SqlType.int(), NULLABLE),
                        ('CreatedAt', SqlType.timestamp(), NOT_NULLABLE),
                    ]
                )
                
                # Insert data
                with Inserter(connection, table_def) as inserter:
                    for _, row in transactions_df.iterrows():
                        inserter.add_row([
                            row.get('MessageId'),
                            row.get('UETR'),
                            pd.to_datetime(row.get('Timestamp')),
                            row.get('SourceAccount'),
                            row.get('TargetAccount'),
                            float(row.get('Amount')) if pd.notna(row.get('Amount')) else None,
                            row.get('Currency'),
                            row.get('OrderingCountry'),
                            row.get('BeneficiaryCountry'),
                            float(row.get('RiskScore')) if pd.notna(row.get('RiskScore')) else None,
                            bool(row.get('IsAnomaly')) if pd.notna(row.get('IsAnomaly')) else None,
                            bool(row.get('SanctionsFlag')) if pd.notna(row.get('SanctionsFlag')) else None,
                            int(row.get('HopsInChain')) if pd.notna(row.get('HopsInChain')) else None,
                            int(row.get('Velocity1H')) if pd.notna(row.get('Velocity1H')) else None,
                            datetime.utcnow(),
                        ])
                    inserter.execute()
                
                # Create indexes for performance
                self._create_indexes(connection, 'Transactions')
            
            logger.info(f"Hyper file created successfully: {hyper_file}")
            return hyper_file
        
        except Exception as e:
            logger.error(f"Failed to create Hyper file: {str(e)}")
            raise
    
    def create_accounts_hyper(self,
                             accounts_df: pd.DataFrame,
                             filename: str = 'crime_rings_nodes.hyper') -> str:
        """
        Create Hyper file from accounts DataFrame
        
        Args:
            accounts_df: DataFrame with account/node data
            filename: Output filename
        
        Returns:
            Path to created Hyper file
        """
        try:
            required_columns = [
                'AccountId', 'AccountName', 'Bank', 'Country',
                'BetweennessCentrality', 'InDegree', 'OutDegree',
                'RiskCategory'
            ]
            
            missing = set(required_columns) - set(accounts_df.columns)
            if missing:
                raise ValueError(f"Missing required columns: {missing}")
            
            hyper_file = os.path.join(self.hyper_dir, filename)
            
            logger.info(f"Creating Hyper file: {hyper_file}")
            logger.info(f"Processing {len(accounts_df)} accounts")
            
            with HyperProcess(Telemetry.SEND_USAGE_DATA_TO_TABLEAU) as hyper:
                connection = Connection(
                    endpoint=hyper.endpoint,
                    database=hyper_file,
                    create_mode=CreateMode.CREATE_AND_REPLACE
                )
                
                table_def = TableDefinition(
                    table_name='Accounts',
                    columns=[
                        ('AccountId', SqlType.varchar(20), NOT_NULLABLE),
                        ('AccountName', SqlType.varchar(100), NULLABLE),
                        ('Bank', SqlType.varchar(20), NULLABLE),
                        ('Country', SqlType.varchar(2), NULLABLE),
                        ('AccountFlag', SqlType.varchar(2), NULLABLE),
                        ('SanctionsFlag', SqlType.bool(), NULLABLE),
                        ('BetweennessCentrality', SqlType.double(), NULLABLE),
                        ('InDegree', SqlType.int(), NULLABLE),
                        ('OutDegree', SqlType.int(), NULLABLE),
                        ('RiskCategory', SqlType.varchar(10), NULLABLE),
                        ('IsMuleAccount', SqlType.bool(), NULLABLE),
                        ('IsCommandCenter', SqlType.bool(), NULLABLE),
                        ('CreatedAt', SqlType.timestamp(), NOT_NULLABLE),
                    ]
                )
                
                with Inserter(connection, table_def) as inserter:
                    for _, row in accounts_df.iterrows():
                        inserter.add_row([
                            row.get('AccountId'),
                            row.get('AccountName'),
                            row.get('Bank'),
                            row.get('Country'),
                            row.get('AccountFlag'),
                            bool(row.get('SanctionsFlag')) if pd.notna(row.get('SanctionsFlag')) else None,
                            float(row.get('BetweennessCentrality')),
                            int(row.get('InDegree')) if pd.notna(row.get('InDegree')) else None,
                            int(row.get('OutDegree')) if pd.notna(row.get('OutDegree')) else None,
                            row.get('RiskCategory'),
                            bool(row.get('IsMuleAccount')) if pd.notna(row.get('IsMuleAccount')) else None,
                            bool(row.get('IsCommandCenter')) if pd.notna(row.get('IsCommandCenter')) else None,
                            datetime.utcnow(),
                        ])
                    inserter.execute()
                
                self._create_indexes(connection, 'Accounts')
            
            logger.info(f"Hyper file created successfully: {hyper_file}")
            return hyper_file
        
        except Exception as e:
            logger.error(f"Failed to create Hyper file: {str(e)}")
            raise
    
    def perform_incremental_update(self,
                                  hyper_file: str,
                                  new_data_df: pd.DataFrame,
                                  table_name: str) -> bool:
        """
        Perform incremental update on Hyper file
        
        Args:
            hyper_file: Path to Hyper file
            new_data_df: DataFrame with new data
            table_name: Table name to update
        
        Returns:
            True if successful
        """
        try:
            logger.info(f"Performing incremental update on {hyper_file}")
            
            with HyperProcess(Telemetry.SEND_USAGE_DATA_TO_TABLEAU) as hyper:
                connection = Connection(
                    endpoint=hyper.endpoint,
                    database=hyper_file,
                    create_mode=CreateMode.NONE
                )
                
                # Delete old data (last 1 hour)
                if table_name == 'Transactions':
                    connection.execute_command(f"""
                        DELETE FROM {table_name}
                        WHERE Timestamp >= CURRENT_TIMESTAMP - INTERVAL '1 hour'
                    """)
                
                # Re-insert updated records
                table_def = TableDefinition(table_name=table_name)
                with Inserter(connection, table_def) as inserter:
                    for _, row in new_data_df.iterrows():
                        inserter.add_row(row.values.tolist())
                    inserter.execute()
            
            logger.info(f"Incremental update completed for {table_name}")
            return True
        
        except Exception as e:
            logger.error(f"Incremental update failed: {str(e)}")
            return False
    
    @staticmethod
    def _create_indexes(connection: Connection, table_name: str):
        """Create performance indexes on table"""
        if table_name == 'Transactions':
            indexes = [
                f"CREATE INDEX idx_{table_name}_source ON {table_name}(SourceAccount)",
                f"CREATE INDEX idx_{table_name}_target ON {table_name}(TargetAccount)",
                f"CREATE INDEX idx_{table_name}_timestamp ON {table_name}(Timestamp)",
                f"CREATE INDEX idx_{table_name}_risk ON {table_name}(RiskScore)",
            ]
        elif table_name == 'Accounts':
            indexes = [
                f"CREATE INDEX idx_{table_name}_id ON {table_name}(AccountId)",
                f"CREATE INDEX idx_{table_name}_risk ON {table_name}(RiskCategory)",
            ]
        else:
            return
        
        for index_sql in indexes:
            try:
                connection.execute_command(index_sql)
                logger.info(f"Index created: {index_sql.split()[4]}")
            except Exception as e:
                logger.warning(f"Index creation failed: {str(e)}")
