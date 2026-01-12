import logging
import json
from datetime import datetime
from typing import Dict, List, Callable, Optional

logger = logging.getLogger(__name__)


class MockKafkaProcessor:
    """Mock Kafka processor for demonstration (real implementation would use kafka-python)"""
    
    def __init__(self, config):
        self.config = config
        self.consumers = []
        self.producers = []
        logger.info("Mock Kafka processor initialized")
    
    def publish_transaction(self, transaction: Dict) -> bool:
        """
        Publish transaction to Kafka topic (mock)
        
        Args:
            transaction: Transaction data
        
        Returns:
            True if successful
        """
        try:
            logger.info(f"Mock publishing transaction: {transaction.get('MessageId')}")
            # In real implementation:
            # self.producer.send(self.config.KAFKA_TOPIC_TRANSACTIONS, transaction)
            return True
        
        except Exception as e:
            logger.error(f"Mock publish failed: {str(e)}")
            return False
    
    def publish_alert(self, alert: Dict) -> bool:
        """
        Publish fraud alert to Kafka topic (mock)
        
        Args:
            alert: Alert data
        
        Returns:
            True if successful
        """
        try:
            logger.info(f"Mock publishing alert: {alert.get('message_id')}")
            # In real implementation:
            # self.producer.send(self.config.KAFKA_TOPIC_ALERTS, alert)
            return True
        
        except Exception as e:
            logger.error(f"Mock alert publish failed: {str(e)}")
            return False
    
    def consume_transactions(self, callback: Callable) -> None:
        """
        Consume transactions from Kafka (mock)
        
        Args:
            callback: Function to process consumed messages
        """
        try:
            logger.info("Mock consuming transactions...")
            # In real implementation, this would be a continuous loop
            # consuming from Kafka and calling the callback
            
            # For demonstration, generate some mock data
            mock_transactions = self._generate_mock_transactions()
            for batch in mock_transactions:
                callback(batch)
        
        except Exception as e:
            logger.error(f"Mock consume failed: {str(e)}")
    
    def _generate_mock_transactions(self) -> List[List[Dict]]:
        """Generate mock transaction batches for testing"""
        batches = []
        
        # Generate a few batches of mock transactions
        for batch_num in range(3):
            batch = []
            for i in range(10):
                transaction = {
                    'MessageId': f'MSG_{batch_num}_{i}',
                    'SourceAccount': f'ACC_{batch_num}_{i}',
                    'TargetAccount': f'ACC_{batch_num}_{i+1}',
                    'Amount': 1000 + (i * 100),
                    'Timestamp': datetime.now().isoformat(),
                    'RiskScore': 50 + (i * 5),
                    'IsAnomaly': i % 3 == 0,
                    'SanctionsFlag': i % 10 == 0,
                    'HopsInChain': i + 1,
                    'Velocity1H': 5 + i
                }
                batch.append(transaction)
            batches.append(batch)
        
        return batches
    
    def close(self):
        """Close Kafka connections (mock)"""
        try:
            logger.info("🔌 Mock Kafka connections closed")
        except Exception as e:
            logger.error(f"Error closing connections: {str(e)}")
