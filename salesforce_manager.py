import logging
from typing import Dict, Optional

logger = logging.getLogger(__name__)


class MockSalesforceManager:
    """Mock Salesforce integration for demonstration"""
    
    def __init__(self, config):
        self.config = config
        logger.info("Mock Salesforce manager initialized (no real Salesforce integration)")
    
    def create_fraud_case(self, fraud_alert: Dict) -> Optional[str]:
        """
        Create a fraud case (mock implementation)
        
        Args:
            fraud_alert: Fraud alert data
        
        Returns:
            Mock case ID
        """
        try:
            # Generate mock case ID
            import uuid
            case_id = f"500{uuid.uuid4().hex[:12]}"
            
            logger.info(f" Mock fraud case created: {case_id}")
            logger.info(f"   Alert: {fraud_alert.get('message_id', 'unknown')}")
            logger.info(f"   Risk Score: {fraud_alert.get('risk_score', 0)}")
            
            # In real implementation, this would call Salesforce API
            # case = sf.Case.create({
            #     'Subject': f'Fraud Alert - {fraud_alert.get("message_id")}',
            #     'Description': f'High risk transaction detected with score {fraud_alert.get("risk_score")}',
            #     'Origin': 'Web',
            #     'Status': 'New',
            #     'Priority': 'High'
            # })
            
            return case_id
        
        except Exception as e:
            logger.error(f"Mock case creation failed: {str(e)}")
            return None
    
    def update_case_status(self, case_id: str, status: str) -> bool:
        """
        Update case status (mock implementation)
        
        Args:
            case_id: Case ID
            status: New status
        
        Returns:
            True if successful
        """
        try:
            logger.info(f"Mock case {case_id} updated to status: {status}")
            return True
        
        except Exception as e:
            logger.error(f"Mock case update failed: {str(e)}")
            return False
    
    def get_case_details(self, case_id: str) -> Optional[Dict]:
        """
        Get case details (mock implementation)
        
        Args:
            case_id: Case ID
        
        Returns:
            Mock case details
        """
        try:
            return {
                'case_id': case_id,
                'status': 'New',
                'priority': 'High',
                'created_date': '2024-01-01T00:00:00Z',
                'description': f'Mock fraud case {case_id}'
            }
        
        except Exception as e:
            logger.error(f"Mock case details failed: {str(e)}")
            return None
