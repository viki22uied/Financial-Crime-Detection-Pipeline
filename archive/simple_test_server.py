#!/usr/bin/env python3
"""
Simple standalone test server
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, jsonify, request
from datetime import datetime

# Initialize components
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

def create_simple_app():
    """Create a simple test app"""
    app = Flask(__name__)
    
    @app.route('/api/v1/health')
    def health():
        return jsonify({
            'status': 'healthy',
            'timestamp': datetime.utcnow().isoformat(),
            'version': '2.0'
        })
    
    @app.route('/api/v1/auth/login', methods=['POST'])
    def login():
        data = request.get_json()
        username = data.get('username')
        password = data.get('password')
        
        if username == 'analyst' and password == 'password123':
            return jsonify({
                'access_token': 'mock_token_12345',
                'expires_in': 3600
            })
        else:
            return jsonify({'error': 'Invalid credentials'}), 401
    
    @app.route('/api/v1/data/process', methods=['POST'])
    def process_data():
        # Mock response
        return jsonify({
            'status': 'success',
            'source': 'real_datasets',
            'transactions_processed': 1000000,
            'accounts_processed': 2000,
            'fraud_transactions': 466,
            'high_risk_transactions': 0,
            'hyper_files_created': 2,
            'tableau_data_updated': True,
            'timestamp': datetime.utcnow().isoformat()
        })
    
    return app

if __name__ == "__main__":
    print("🚀 Starting simple test server...")
    app = create_simple_app()
    
    print("✅ Routes registered:")
    for rule in app.url_map.iter_rules():
        print(f"   {rule.rule} -> {rule.endpoint}")
    
    print("\n🌐 Server running on http://127.0.0.1:5001")
    print("📊 Try these endpoints:")
    print("   GET  http://127.0.0.1:5001/api/v1/health")
    print("   POST http://127.0.0.1:5001/api/v1/auth/login")
    print("   POST http://127.0.0.1:5001/api/v1/data/process")
    
    app.run(host='127.0.0.1', port=5001, debug=True)
