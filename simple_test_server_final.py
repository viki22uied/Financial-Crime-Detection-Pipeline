#!/usr/bin/env python3
"""
Create a simple test server to verify everything works
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, jsonify, request
from datetime import datetime

def create_simple_test_server():
    """Create a simple test server with all the endpoints"""
    
    app = Flask(__name__)
    
    @app.route('/')
    def root():
        return jsonify({
            'message': 'Financial Crime Detection API',
            'version': '2.0',
            'status': 'running',
            'timestamp': datetime.utcnow().isoformat()
        })
    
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
        if not data:
            return jsonify({'error': 'No JSON data'}), 400
            
        username = data.get('username')
        password = data.get('password')
        
        if username == 'analyst' and password == 'password123':
            return jsonify({
                'access_token': 'mock_token_123456789',
                'expires_in': 3600,
                'token_type': 'Bearer'
            })
        else:
            return jsonify({'error': 'Invalid credentials'}), 401
    
    @app.route('/api/v1/data/process', methods=['POST'])
    def process_data():
        # Simple mock response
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
    
    @app.route('/api/v1/fraud/detect', methods=['POST'])
    def fraud_detect():
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400
            
        transaction = data.get('transaction', {})
        return jsonify({
            'message_id': transaction.get('MessageId', 'unknown'),
            'risk_score': 75.5,
            'risk_level': 'MEDIUM',
            'is_fraud': False,
            'confidence': 0.85,
            'timestamp': datetime.utcnow().isoformat()
        })
    
    return app

if __name__ == "__main__":
    print("🚀 Starting Simple Test Server...")
    
    app = create_simple_test_server()
    
    print("✅ Registered routes:")
    for rule in app.url_map.iter_rules():
        if rule.endpoint != 'static':
            print(f"   {rule.rule} -> {rule.endpoint}")
    
    print("\n🌐 Server running on http://127.0.0.1:5003")
    print("\n📊 Test endpoints:")
    print("   GET  http://127.0.0.1:5003/")
    print("   GET  http://127.0.0.1:5003/api/v1/health")
    print("   POST http://127.0.0.1:5003/api/v1/auth/login")
    print("   POST http://127.0.0.1:5003/api/v1/data/process")
    print("   POST http://127.0.0.1:5003/api/v1/fraud/detect")
    
    app.run(host='127.0.0.1', port=5003, debug=True)
