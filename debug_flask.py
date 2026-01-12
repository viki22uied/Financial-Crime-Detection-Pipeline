#!/usr/bin/env python3
"""
Debug Flask app registration
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from flask import Flask

def test_flask_app():
    """Test basic Flask app creation"""
    app = Flask(__name__)
    
    @app.route('/test')
    def test_route():
        return {"message": "Hello World"}
    
    @app.route('/api/v1/health')
    def health():
        return {"status": "healthy"}
    
    print("✅ Flask app created successfully")
    print(f"   Routes: {[rule.rule for rule in app.url_map.iter_rules()]}")
    
    return app

if __name__ == "__main__":
    app = test_flask_app()
    print("🚀 Starting test server on http://127.0.0.1:5001")
    app.run(host='127.0.0.1', port=5001, debug=True)
