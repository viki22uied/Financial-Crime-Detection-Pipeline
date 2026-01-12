#!/usr/bin/env python3
"""
Financial Crime Rings Graph Detection - Main Application Entry Point
Production-ready application launcher with full integration
"""

import os
import sys
import logging
from logging.config import dictConfig

from flask import Flask
from config import config
from security import SecurityManager, TokenBlacklist
from auth_service import AuthenticationService
from hyper_manager import HyperDataManager
from graph_engine import GraphProcessingEngine
from fraud_detector import FraudDetectionModel
from tableau_manager import TableauDesktopManager
from salesforce_manager import MockSalesforceManager
from slack_manager import SlackAlertManager
from kafka_processor import MockKafkaProcessor
from pipeline_orchestrator import DataPipelineOrchestrator
from monitoring import MonitoringSetup, get_metrics_response
from api import create_api_app


# ============ LOGGING CONFIGURATION ============

LOGGING_CONFIG = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'standard': {
            'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        },
        'detailed': {
            'format': '%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s'
        }
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'level': 'INFO',
            'formatter': 'standard',
            'stream': 'ext://sys.stdout'
        },
        'file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'level': 'DEBUG',
            'formatter': 'detailed',
            'filename': './logs/crime_detection.log',
            'maxBytes': 10485760,  # 10MB
            'backupCount': 10
        }
    },
    'root': {
        'level': 'INFO',
        'handlers': ['console', 'file']
    }
}


class CrimeDetectionApp:
    """Main application orchestrator"""
    
    def __init__(self):
        self.config = config
        self.logger = self._setup_logging()
        self.logger.info("=" * 80)
        self.logger.info("FINANCIAL CRIME RINGS GRAPH DETECTION - STARTUP")
        self.logger.info(f"Environment: {self.config.FLASK_ENV}")
        self.logger.info("=" * 80)
        
        # Initialize components
        self.security_manager = None
        self.auth_service = None
        self.hyper_manager = None
        self.graph_engine = None
        self.fraud_detector = None
        self.tableau_manager = None
        self.salesforce_manager = None
        self.slack_manager = None
        self.kafka_processor = None
        self.pipeline_orchestrator = None
        self.monitoring = None
        self.app = None
    
    def _setup_logging(self):
        """Configure application logging"""
        try:
            # Create logs directory if it doesn't exist
            os.makedirs('./logs', exist_ok=True)
            
            dictConfig(LOGGING_CONFIG)
            return logging.getLogger(__name__)
        except Exception as e:
            # Fallback to basic logging
            logging.basicConfig(
                level=logging.INFO,
                format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            return logging.getLogger(__name__)
    
    def initialize_components(self):
        """Initialize all application components"""
        try:
            self.logger.info("Initializing security manager...")
            self.security_manager = SecurityManager(self.config)
            
            self.logger.info("Initializing authentication service...")
            self.auth_service = AuthenticationService(self.security_manager)
            
            self.logger.info("Initializing Hyper data manager...")
            self.hyper_manager = HyperDataManager(self.config.HYPER_DIR)
            
            self.logger.info("Initializing graph processing engine...")
            self.graph_engine = GraphProcessingEngine(self.config)
            
            self.logger.info("Initializing fraud detection model...")
            self.fraud_detector = FraudDetectionModel(self.config)
            
            self.logger.info("Initializing Tableau Desktop manager...")
            self.tableau_manager = TableauDesktopManager(self.config)
            
            self.logger.info("Initializing mock Salesforce integration...")
            self.salesforce_manager = MockSalesforceManager(self.config)
            
            self.logger.info("Initializing Slack alert manager...")
            self.slack_manager = SlackAlertManager(self.config)
            
            self.logger.info("Initializing mock Kafka stream processor...")
            self.kafka_processor = MockKafkaProcessor(self.config)
            
            self.logger.info("Initializing data pipeline orchestrator...")
            self.pipeline_orchestrator = DataPipelineOrchestrator(
                self.config,
                self.hyper_manager,
                self.graph_engine,
                self.fraud_detector,
                self.tableau_manager,
                self.kafka_processor
            )
            
            self.logger.info("Initializing monitoring...")
            self.monitoring = MonitoringSetup(self.config)
            
            self.logger.info("All components initialized successfully")
            return True
        
        except Exception as e:
            self.logger.error(f"Component initialization failed: {str(e)}")
            return False
    
    def create_app(self):
        """Create and configure Flask application"""
        try:
            self.logger.info("Creating Flask application...")
            
            self.app = create_api_app(
                self.config,
                self.security_manager,
                self.auth_service,
                self.fraud_detector,
                self.graph_engine,
                self.tableau_manager,
                self.salesforce_manager,
                self.slack_manager,
                self.pipeline_orchestrator
            )
            
            # Register metrics endpoint on the API app
            @self.app.route('/metrics')
            def metrics():
                """Prometheus metrics endpoint"""
                return get_metrics_response(), 200, {'Content-Type': 'text/plain'}
            
            self.logger.info("Flask application created")
            return self.app
        
        except Exception as e:
            self.logger.error(f"Application creation failed: {str(e)}")
            return None
    
    def start_scheduler(self):
        """Start background task scheduler"""
        try:
            self.logger.info("Starting data pipeline scheduler...")
            self.pipeline_orchestrator.start_scheduler()
            self.logger.info("Scheduler started")
        except Exception as e:
            self.logger.error(f"Scheduler startup failed: {str(e)}")
    
    def run(self, host='0.0.0.0', port=5000, debug=False):
        """Run the application"""
        try:
            if not self.app:
                self.logger.error("Application not created. Call create_app() first.")
                return False
            
            self.logger.info(f"Starting server on {host}:{port}")
            self.logger.info(f"Debug mode: {debug}")
            
            self.app.run(host=host, port=port, debug=debug, threaded=True)
            return True
        
        except Exception as e:
            self.logger.error(f"Application startup failed: {str(e)}")
            return False
    
    def shutdown(self):
        """Gracefully shutdown application"""
        try:
            self.logger.info("Shutting down application...")
            
            if self.pipeline_orchestrator:
                self.pipeline_orchestrator.stop_scheduler()
            
            if self.kafka_processor:
                self.kafka_processor.close()
            
            self.logger.info("Application shutdown complete")
        except Exception as e:
            self.logger.error(f"Error during shutdown: {str(e)}")


def main():
    """Application entry point"""
    app_instance = CrimeDetectionApp()
    
    # Initialize components
    if not app_instance.initialize_components():
        sys.exit(1)
    
    # Create Flask app
    flask_app = app_instance.create_app()
    if not flask_app:
        sys.exit(1)
    
    # Start scheduler
    app_instance.start_scheduler()
    
    # Determine if running with Gunicorn
    if os.getenv('GUNICORN_CMD_ARGS'):
        # Gunicorn will manage the application
        return flask_app
    else:
        # Development mode - run Flask directly
        host = os.getenv('FLASK_HOST', '0.0.0.0')
        port = int(os.getenv('FLASK_PORT', 5000))
        debug = os.getenv('FLASK_DEBUG', 'False').lower() == 'true'
        
        # Use the created Flask app directly
        flask_app.run(host=host, port=port, debug=debug, threaded=True)


if __name__ == '__main__':
    main()
