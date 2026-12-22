#!/usr/bin/env python3
"""
Debug the actual running server
"""

import requests
import json

def debug_server():
    """Debug the server endpoints"""
    base_url = "http://127.0.0.1:5000"
    
    print("🔍 Debugging server endpoints...")
    
    # Test root endpoint
    try:
        response = requests.get(f"{base_url}/", timeout=5)
        print(f"Root endpoint: {response.status_code}")
        if response.status_code != 404:
            print(f"   Response: {response.text[:200]}")
    except Exception as e:
        print(f"Root endpoint error: {str(e)}")
    
    # Test health endpoint
    try:
        response = requests.get(f"{base_url}/api/v1/health", timeout=5)
        print(f"Health endpoint: {response.status_code}")
        print(f"   Response text: {response.text}")
        if response.status_code == 404:
            print("   This suggests the Flask routes are not registered properly")
    except Exception as e:
        print(f"Health endpoint error: {str(e)}")
    
    # Test metrics endpoint
    try:
        response = requests.get(f"{base_url}/metrics", timeout=5)
        print(f"Metrics endpoint: {response.status_code}")
        if response.status_code == 200:
            print("   Metrics endpoint works - this is registered in main.py")
        else:
            print(f"   Response: {response.text}")
    except Exception as e:
        print(f"Metrics endpoint error: {str(e)}")
    
    # Test a non-existent endpoint
    try:
        response = requests.get(f"{base_url}/nonexistent", timeout=5)
        print(f"Non-existent endpoint: {response.status_code}")
    except Exception as e:
        print(f"Non-existent endpoint error: {str(e)}")

if __name__ == "__main__":
    debug_server()
