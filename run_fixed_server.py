#!/usr/bin/env python3
"""
Test the fixed server
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def test_fixed_server():
    """Test the server with the fix"""
    print("🔧 Testing fixed server...")
    
    # Import and run the main function with environment variable
    os.environ['FLASK_PORT'] = '5001'
    
    from main import main
    
    print("🚀 Starting server on port 5001...")
    print("📊 Test endpoints:")
    print("   GET  http://127.0.0.1:5001/api/v1/health")
    print("   POST http://127.0.0.1:5001/api/v1/auth/login")
    print("   POST http://127.0.0.1:5001/api/v1/data/process")
    
    # This will start the server
    main()

if __name__ == "__main__":
    test_fixed_server()
