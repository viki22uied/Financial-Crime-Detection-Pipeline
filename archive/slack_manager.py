import logging
from typing import Dict, Optional

logger = logging.getLogger(__name__)


class SlackAlertManager:
    """Manage Slack notifications for fraud alerts"""
    
    def __init__(self, config):
        self.config = config
        self.webhook_url = config.SLACK_WEBHOOK_URL
        self.bot_token = config.SLACK_BOT_TOKEN
        self.client = None
        
        # Initialize Slack client if token is provided
        if self.bot_token:
            try:
                from slack_sdk import WebClient
                self.client = WebClient(token=self.bot_token)
                logger.info("Slack client initialized")
            except ImportError:
                logger.warning("slack-sdk not installed, Slack notifications disabled")
            except Exception as e:
                logger.error(f"Slack client initialization failed: {str(e)}")
    
    def send_critical_fraud_alert(self, fraud_alert: Dict) -> bool:
        """
        Send critical fraud alert to Slack
        
        Args:
            fraud_alert: Fraud alert data
        
        Returns:
            True if successful
        """
        try:
            if not self.webhook_url and not self.client:
                logger.warning("Slack not configured, skipping alert")
                return False
            
            message = self._format_fraud_alert(fraud_alert)
            
            if self.webhook_url:
                return self._send_webhook(message)
            elif self.client:
                return self._send_api_message(message)
            
            return False
        
        except Exception as e:
            logger.error(f"Slack alert failed: {str(e)}")
            return False
    
    def send_system_notification(self, 
                                 message: str, 
                                 channel: str = "#alerts",
                                 severity: str = "info") -> bool:
        """
        Send system notification to Slack
        
        Args:
            message: Message content
            channel: Slack channel
            severity: Message severity (info, warning, error)
        
        Returns:
            True if successful
        """
        try:
            if not self.client:
                logger.warning("Slack client not available")
                return False
            
            # Add emoji based on severity
            emoji_map = {
                'info': ':information_source:',
                'warning': ':warning:',
                'error': ':x:',
                'success': ':white_check_mark:'
            }
            
            emoji = emoji_map.get(severity, ':information_source:')
            formatted_message = f"{emoji} {message}"
            
            response = self.client.chat_postMessage(
                channel=channel,
                text=formatted_message
            )
            
            return response['ok']
        
        except Exception as e:
            logger.error(f"Slack notification failed: {str(e)}")
            return False
    
    def _format_fraud_alert(self, fraud_alert: Dict) -> str:
        """Format fraud alert for Slack"""
        risk_score = fraud_alert.get('risk_score', 0)
        message_id = fraud_alert.get('message_id', 'unknown')
        
        # Determine emoji based on risk score
        if risk_score >= 95:
            emoji = ':rotating_light:'
            color = 'danger'
        elif risk_score >= 80:
            emoji = ':warning:'
            color = 'warning'
        elif risk_score >= 60:
            emoji = ':exclamation:'
            color = 'warning'
        else:
            emoji = ':information_source:'
            color = 'good'
        
        message = f"""
{emoji} **Fraud Alert Detected**

**Message ID:** {message_id}
**Risk Score:** {risk_score}/100
**Source Account:** {fraud_alert.get('account_from', 'N/A')}
**Target Account:** {fraud_alert.get('account_to', 'N/A')}
**Amount:** ${fraud_alert.get('transaction_amount', 0):,.2f}
**Timestamp:** {fraud_alert.get('timestamp', 'N/A')}

*Please investigate immediately*
        """.strip()
        
        return message
    
    def _send_webhook(self, message: str) -> bool:
        """Send message via webhook"""
        try:
            import requests
            
            payload = {
                'text': message,
                'username': 'Fraud Detection Bot',
                'icon_emoji': ':robot_face:'
            }
            
            response = requests.post(self.webhook_url, json=payload, timeout=10)
            response.raise_for_status()
            
            logger.info("Slack webhook sent successfully")
            return True
        
        except Exception as e:
            logger.error(f"Slack webhook failed: {str(e)}")
            return False
    
    def _send_api_message(self, message: str) -> bool:
        """Send message via Slack API"""
        try:
            response = self.client.chat_postMessage(
                channel='#fraud-alerts',
                text=message,
                username='Fraud Detection Bot'
            )
            
            return response['ok']
        
        except Exception as e:
            logger.error(f"Slack API message failed: {str(e)}")
            return False
