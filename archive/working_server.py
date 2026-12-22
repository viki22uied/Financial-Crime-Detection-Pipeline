#!/usr/bin/env python3
"""
Working server with proper Flask app registration
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, jsonify, request
from datetime import datetime

# Import all components
from config import config
from security import SecurityManager
from auth_service import AuthenticationService
from fraud_detector import FraudDetectionModel
from graph_engine import GraphProcessingEngine
from tableau_manager import TableauDesktopManager
from salesforce_manager import MockSalesforceManager
from slack_manager import SlackAlertManager
from kafka_processor import MockKafkaProcessor
from pipeline_orchestrator import DataPipelineOrchestrator
from monitoring import MonitoringSetup, get_metrics_response

def create_working_app():
    """Create a working Flask app with all endpoints"""
    
    # Initialize components
    security_manager = SecurityManager(config)
    auth_service = AuthenticationService(security_manager)
    fraud_detector = FraudDetectionModel(config)
    graph_engine = GraphProcessingEngine(config)
    tableau_manager = TableauDesktopManager(config)
    salesforce_manager = MockSalesforceManager(config)
    slack_manager = SlackAlertManager(config)
    kafka_processor = MockKafkaProcessor(config)
    
    # Create pipeline orchestrator
    pipeline_orchestrator = DataPipelineOrchestrator(
        config, None, graph_engine, fraud_detector, tableau_manager, kafka_processor
    )
    
    # Create Flask app
    app = Flask(__name__)
    app.config.from_object(config)
    
    # Import and create API app
    from api import create_api_app
    api_app = create_api_app(
        config, security_manager, auth_service, fraud_detector,
        graph_engine, tableau_manager, salesforce_manager, slack_manager,
        pipeline_orchestrator
    )
    
    # Copy all routes from api_app to our app
    for rule in api_app.url_map.iter_rules():
        if rule.endpoint != 'static':
            app.add_url_rule(
                rule.rule,
                rule.endpoint,
                view_func=api_app.view_functions[rule.endpoint],
                methods=rule.methods
            )
    
    # Add metrics endpoint
    @app.route('/metrics')
    def metrics():
        return get_metrics_response(), 200, {'Content-Type': 'text/plain'}
    
    return app

if __name__ == "__main__":
    print("🚀 Starting working server...")
    
    app = create_working_app()
    
    print("✅ Registered routes:")
    for rule in app.url_map.iter_rules():
        if rule.endpoint != 'static':
            print(f"   {rule.rule} -> {rule.endpoint}")
    
    print("\n🌐 Server running on http://127.0.0.1:5002")
    print("📊 Test endpoints:")
    print("   GET  http://127.0.0.1:5002/api/v1/health")
    print("   POST http://127.0.0.1:5002/api/v1/auth/login")
    print("   POST http://127.0.0.1:5002/api/v1/data/process")
    
    app.run(host='127.0.0.1', port=5002, debug=True)
